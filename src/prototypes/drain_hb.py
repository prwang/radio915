"""Harmonic balance of the EPC2038 class F final into a given network, in JAX: the one implementation of the stage's operating point.

Device: the static I-V surface of epc2038_iv.py (the datasheet's typical curves; its tables, fitted once there, interpolated here with jnp.interp),
the 25 C and 125 C surfaces interpolated linearly in the junction temperature, the process corners CORNERS; gate charge, gate resistance and
thermal resistance from the datasheet.
Network: at f0 ... 7f0 the complex impedance Z_k at the intrinsic drain (C_OUT and the die inductance included) and the power at the 50 ohm
load per ampere squared of drain current at that harmonic, PL_k. Nothing about the network is assumed: loss, detuning, the 2f short and the
3f open act through Z_k and PL_k.
  v_GS(t) = V_B + A cos(wt)                                V_B from the quiescent current I_DQ at 25 C, RF off (bias)
  v_DS(t) = V_PA - sum_k Re(Z_k I_k exp(jkwt)),            I_k the harmonics of i_D(v_GS, v_DS, T_J), k = 1 ... 7, 720 time samples
  T_J     = T_BOARD + R_thJB (P_DC - sum_k |I_k|^2 Re Z_k / 2)
  |I_1|^2 PL_1 = P_LOAD                                     the gate swing A is the one that gives this power at the load,
                                                           or A is given (params(amp=...)) and the power at the load is a result
Sixteen unknowns (the real and imaginary parts of I_1 ... I_7, T_J, A) solved together by Newton's method inside JAX. The derivative of
the solution with respect to the network, the supply and the target power follows from the implicit function theorem (jax.lax.custom_root):
exact and cheap, no differentiation through the iterations, no finite differences.
Drive (what the driver delivers): P_RG = (w Q1)^2 R_G / 2, P_LS = w L_S |I_1| w Q1 / 2, P_BIAS = A^2 / (2 R_BIAS),
times the input match loss; Q1 the fundamental of the gate charge.
Power from the cell: P_DC / eta_VRM (3.7 V cell) plus the driver at its quiescent current, the LO stage at the LO level and the rest of the
transmitter (efficiency_budget.overhead_mw).
Used by final_stage_drive.py (idealised network), output_network_printed.py (design objective), stage05_end_to_end.py (field-solved network) and
src/em/stage05/ngsolve/lengths.py (field step). Test: timeout 45 python3 test_drain_hb.py
"""
import json
import os
import numpy as np
import jax
import jax.numpy as jnp
from scipy.optimize import brentq
import epc2038_iv as iv
from epc2038_sizing import P_ANT_MIN, V_PA_NOM, RON_TYP, RON_MAX
from efficiency_budget import ETA_VRM_READ, I_DRV_MA, LO_DBM, overhead_mw

jax.config.update("jax_enable_x64", True)
# Gate, drive and heat: datasheet values (EPC2038, rev. July 2023), the source inductance from the field solution, and the assumptions that are NOT
# datasheet data (match loss, bias feed, quiescent current, the process corners).
F0 = 915e6
R_G = 4.8                     # ohm, datasheet typical
C_ISS_SCALE_MAX = 8.4 / 7.0   # datasheet C_ISS maximum over typical
# H, the common source inductance of the gate and drain loops: the die's part (bumps, die metal; network.L_S_DIE) plus the board's part (source lands, tabs,
# pads, vias, ground plane) as the field solution of both stages measures it (Z(G, P1) with every other port shorted), read from the result file of
# src/em/stage05/ngsolve/input_diagnosis.py
_DIAG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../em/stage05/ngsolve/results/input_diagnosis.json")
if not os.path.isfile(_DIAG):
    raise SystemExit(f"{_DIAG} is missing: run input_diagnosis.py on the stored field result first")
L_S = json.load(open(_DIAG))["l_s_nh"] * 1e-9
R_BIAS = 470.0                # ohm, gate bias feed (PRD 05 section 4.1)
IN_MATCH_LOSS_DB = 0.3
R_TH_JB = 91.0                # K/W, datasheet
V_GS_LIMIT = 6.0              # V, datasheet absolute maximum
I_DQ = 0.010                  # A, quiescent drain current set by the per-unit bias calibration; chosen in efficiency_budget.py
_q = np.array(iv.D["fig6_gate_charge_vds50V_id0A05"]["qg_pC"]) * 1e-12
_v = np.array(iv.D["fig6_gate_charge_vds50V_id0A05"]["vgs_V"])
C_LO = (_q[5] - _q[1]) / (_v[5] - _v[1])          # F, gate capacitance below the plateau (Figure 6 slope)
C_HI = (_q[-1] - _q[8]) / (_v[-1] - _v[8])        # F, above it
V_PLATEAU = 2.6
_vd = np.array(iv.D["fig5a_capacitance"]["vds_V"])
_crss = np.array(iv.D["fig5a_capacitance"]["crss_pF"]) * 1e-12
_qgd = np.concatenate(([0.0], np.cumsum(0.5 * (_crss[1:] + _crss[:-1]) * np.diff(_vd)))) + _crss[0] * _vd[0]       # charge on C_GD (Figure 5a)
# Process corners. The datasheet states limits for RDS(on), C_ISS and V_GS(th) only; the threshold is removed by the per-unit bias calibration. It gives
# NO limit for the transfer curve, so how a 3.3 ohm part differs from a typical one above the threshold is not known. Two readings bracket it:
#   "R only":  the extra resistance is in the access regions; saturation current unchanged (voltage axis stretched)
#   "R and I": the channel carries less current at every gate voltage as well; V/I = RDS(on) max at low voltage (V stretched and I shrunk by sqrt(K))
K = RON_MAX / RON_TYP
CORNERS = {
    "typical part":                        (dict(), 1.0),
    "RDS(on) max, same current (R only)":  (dict(ron_scale=K), C_ISS_SCALE_MAX),
    "RDS(on) max, less current (R and I)": (dict(ron_scale=K ** 0.5, gm_scale=K ** -0.5), C_ISS_SCALE_MAX),
}
KS = np.arange(1, 8)
N_T = 240                                                          # time samples of a period: against 720, the efficiency moves by 0.003 point and a harmonic by 0.03 dB (measured on the field-solved network), at half the time
TH = 2 * np.pi * np.arange(N_T) / N_T
E = jnp.asarray(np.exp(1j * np.outer(KS, TH)))                      # (7, N_T): exp(j k w t) on the time samples
COS1 = jnp.asarray(np.cos(TH))
VG = jnp.asarray(iv.VG)
T25, T125 = tuple(jnp.asarray(q) for q in iv._T25), tuple(jnp.asarray(q) for q in iv._T125)
VD, QGD = jnp.asarray(_vd), jnp.asarray(_qgd)
ETA_VRM = ETA_VRM_READ[3.7]                                        # TPS63070 at the nominal 3.7 V cell, as the efficiency budget reads it
T_BOARD = 25.0                                                     # design point: board 25 C, V_PA_NOM, typical part, I_DQ
TOL_A = 1e-9                                                       # A: largest harmonic-balance residual accepted
N_NEWTON = 40
_BIAS = {}


def _h(x):
    return x / (1.0 + x ** iv.N_KNEE) ** (1.0 / iv.N_KNEE)


def _surface(tab, vgs, vds):
    s, k = jnp.interp(vgs, VG, tab[0], left=0.0), jnp.interp(vgs, VG, tab[1], left=0.2)
    return s * _h(jnp.maximum(vds, 0.0) / k)


def i_d(vgs, vds, tj, ron_scale=1.0, gm_scale=1.0):
    """Drain current [A] of epc2038_iv.i_d in JAX: reverse conduction mirrored with the gate-drain voltage as the control."""
    vds = vds / ron_scale
    w = jnp.clip((tj - 25.0) / 100.0, -0.25, 1.25)
    fwd = lambda a, b: (1 - w) * _surface(T25, a, b) + w * _surface(T125, a, b)
    return gm_scale * jnp.where(vds >= 0, fwd(vgs, vds), -fwd(vgs - vds * ron_scale, -vds))


def gate_charge(vgs, vds, c_scale):
    """Charge the driver must move: gate-source charge (two slopes, Figure 6) less the charge on C_GD pulled by the drain (Figure 5a)."""
    qgs = jnp.where(vgs < V_PLATEAU, C_LO * vgs, C_LO * V_PLATEAU + C_HI * (vgs - V_PLATEAU))
    return c_scale * (qgs - jnp.interp(jnp.clip(vds, 0.0, VD[-1]), VD, QGD))


def bias(ron_scale=1.0, gm_scale=1.0, idq=I_DQ):
    """Gate bias V_B for the quiescent current idq at 25 C with RF off, V_PA nominal (the per-unit calibration; a constant of the part, computed once)."""
    key = (float(ron_scale), float(gm_scale), float(idq))
    if key not in _BIAS:
        _BIAS[key] = brentq(lambda v: float(i_d(v, V_PA_NOM, 25.0, key[0], key[1])) - key[2], 1.6, 3.2)
    return _BIAS[key]


def _waves(u, zr, zi, p):
    """Gate and drain voltage, drain current for the unknowns u = [Re I_1..7, Im I_1..7, T_J, A]."""
    c = (u[:7] + 1j * u[7:14])
    vgs = p["vb"] + u[15] * COS1
    vds = p["v_pa"] - jnp.real(((zr + 1j * zi) * c) @ E)
    return c, vgs, vds, i_d(vgs, vds, u[14], p["ron"], p["gm"])


def _residual(u, zr, zi, pl, p):
    c, vgs, vds, i = _waves(u, zr, zi, p)
    cc = 2 * jnp.conj(E) @ i / N_T
    p_dc, p_out = p["v_pa"] * jnp.mean(i), 0.5 * jnp.sum(jnp.abs(c) ** 2 * zr)
    return jnp.concatenate([cc.real - u[:7], cc.imag - u[7:14],
                            jnp.stack([(p["t_board"] + R_TH_JB * (p_dc - p_out) - u[14]) * 1e-3,   # 1 mK -> 1 uA: comparable sizes for Newton
                                       jnp.where(p["amp_fix"] > 0, u[15] - p["amp_fix"], (jnp.abs(c[0]) ** 2 * pl[0] - p["p_load"]) / p["p_load"] * 0.1)])])


STEP_MAX = jnp.asarray([0.05] * 14 + [20.0, 0.3])                  # largest Newton step: 50 mA per harmonic part, 20 K, 0.3 V of gate swing


def _newton(f, u0):
    """Newton's method, each step shortened as a whole so that no unknown moves by more than STEP_MAX: far from the solution the
    piecewise-linear tables would otherwise send it into the region where the transistor is off."""
    def body(state):
        i, u, _ = state
        d = jnp.linalg.solve(jax.jacfwd(f)(u), f(u))
        return i + 1, u - d / jnp.maximum(1.0, jnp.max(jnp.abs(d) / STEP_MAX)), jnp.max(jnp.abs(d))
    return jax.lax.while_loop(lambda st: (st[0] < N_NEWTON) & (st[2] > 1e-12), body, (0, u0, jnp.asarray(1.0)))[1]


def _solve(zr, zi, pl, p, u0):
    f = lambda u: _residual(u, zr, zi, pl, p)
    return jax.lax.custom_root(f, u0, _newton, lambda g, y: jnp.linalg.solve(jax.jacfwd(g)(y), y))


def _point(z, pl, p, u0):
    """Operating point for Z (7 complex), PL (7), parameters p; u0 the start of Newton's method (no derivative flows through it)."""
    zr, zi = jnp.real(z), jnp.imag(z)
    u0 = jnp.where(jnp.arange(16) == 15, jnp.where(p["amp_fix"] > 0, p["amp_fix"], u0[15]), u0)
    u = _solve(zr, zi, pl, p, jax.lax.stop_gradient(u0))
    c, vgs, vds, i = _waves(u, zr, zi, p)
    w = 2 * jnp.pi * p["f0"]
    q1 = jnp.abs(2 * jnp.mean(gate_charge(vgs, vds, p["c_scale"]) * jnp.conj(E[0])))
    p_rg, p_ls, p_bias = 0.5 * (w * q1) ** 2 * R_G, 0.5 * w * p["l_s"] * jnp.abs(c[0]) * w * q1, u[15] ** 2 / (2 * p["r_bias"])
    drive = (p_rg + p_ls + p_bias) * 10 ** (IN_MATCH_LOSS_DB / 10)
    p_dc, pk = p["v_pa"] * jnp.mean(i), jnp.abs(c) ** 2 * pl
    return dict(amp=u[15], tj=u[14], p_dc=p_dc, i_dc=jnp.mean(i), p_drain=0.5 * jnp.abs(c[0]) ** 2 * zr[0], eta_d=0.5 * jnp.abs(c[0]) ** 2 * zr[0] / p_dc,
                p_load=pk[0], eta_load=pk[0] / p_dc, drive=drive, hd=10 * jnp.log10(pk[1:] / pk[0]), ratio=jnp.abs(c) / jnp.abs(c[0]),
                vds_pk=vds.max(), vds_min=vds.min(), i_pk=i.max(), vgs_pk=vgs.max(), u=u, vb=p["vb"], p_rg=p_rg, p_ls=p_ls, p_bias=p_bias, q1=q1,
                v3_over_v1=jnp.abs((zr[2] + 1j * zi[2]) * c[2]) / jnp.abs((zr[0] + 1j * zi[0]) * c[0]),
                residual=jnp.abs(_residual(u, zr, zi, pl, p)[:14]).max(), cell_mw=p_dc * 1e3 / ETA_VRM + overhead_mw(p["i_drv"], p["lo"]))


def params(f0=F0, v_pa=V_PA_NOM, t_board=T_BOARD, dev=None, c_scale=1.0, p_load=P_ANT_MIN, vgs_peak=None, idq=I_DQ, l_s=L_S, r_bias=R_BIAS, i_drv=I_DRV_MA, lo=LO_DBM):
    """Parameters of one operating point: channel frequency, supply, board temperature, process corner (CORNERS), quiescent current, source inductance,
    bias feed, the driver's quiescent current [mA] and the LO level at the mixer [dBm] (their DC power is in the power from the cell), and either the power at the load (the gate swing is
    solved for it) or the peak gate voltage (the gate swing is fixed, the power at the
    load is a result)."""
    dev = dev or {}
    ron, gm = dev.get("ron_scale", 1.0), dev.get("gm_scale", 1.0)
    vb = bias(ron, gm, idq)
    return {k: jnp.asarray(float(v)) for k, v in dict(f0=f0, v_pa=v_pa, t_board=t_board, ron=ron, gm=gm, c_scale=c_scale, p_load=p_load, vb=vb, l_s=l_s, r_bias=r_bias, i_drv=i_drv, lo=lo,
                                                       amp_fix=0.0 if vgs_peak is None else vgs_peak - vb).items()}


U0 = jnp.asarray(np.r_[0.17, np.zeros(13), 45.0, 1.45])            # start of Newton's method: about the design point (I_1 0.17 A, T_J 45 C, A 1.45 V)
point = jax.jit(_point)


def check(r, what):
    """Stop the run if the harmonic balance has not converged (no silent fallback)."""
    res = float(np.max(np.asarray(r["residual"])))
    if not res < TOL_A or not np.all(np.isfinite(np.asarray(r["cell_mw"]))):
        raise SystemExit(f"harmonic balance not converged for {what}: residual {res:.2e} A")
    return r


def operate(z, pl, what="", **kw):
    """Operating point as floats and lists, for reports. z, pl: 7 values each, f0 ... 7f0."""
    r = check(point(jnp.asarray(z, complex), jnp.asarray(pl, float), params(**kw), U0), what)
    return {k: (np.asarray(v).tolist() if np.ndim(v) else float(v)) for k, v in r.items() if k != "u"}
