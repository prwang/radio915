"""Gate drive, gain and efficiency of the EPC2038 class F final, from the datasheet's typical curves.

Method (a two-tone-free harmonic balance with a static device):
  gate    v_GS(t) = V_B + A cos(wt)                      V_B set so that the quiescent current is I_DQ
  drain   v_DS(t) = V_PA - V1 cos(wt) + V3 cos(3wt)      2nd, 4th, 5th ... harmonics are shorted by the network
  device  i_D(t)  = I_D(v_GS, v_DS, T_J)                 epc2038_iv.py (datasheet Figures 1, 2, 4)
  load    V1 = R_L * I1  and  V3 = -Z3 * I3              R_L from epc2038_sizing.py; |Z3| is the output network's
                                                         impedance at the die at 3 f0, read from results/output_network_printed.json
  heat    T_J = T_BOARD + R_thJB * (P_DC - P_RF)         datasheet R_thJB = 91 K/W
Gate drive power (what the driver has to deliver):
  P_RG   = 1/2 (w Q1)^2 R_G          Q1 = fundamental of the gate charge (Figure 6 slopes, Figure 5a C_RSS)
  P_LS   = 1/2 w L_S I1 (w Q1)       the drain current returns through the source inductance
  P_BIAS = A^2 / (2 R_BIAS)          RF voltage across the bias feed resistor
  times the input match loss.
Assumptions that are NOT datasheet data: source inductance L_S (0.25 nH from the via geometry, +/-0.1 nH),
input match loss 0.3 dB, the drain capacitance being tuned out by the network at every harmonic, and the
two process corners (see CORNERS).
"""
import json
import os
import sys
import numpy as np
from scipy.optimize import brentq, least_squares
from epc2038_iv import D, i_d
from epc2038_sizing import R_L, V_PA_NOM, V_PA_MIN, RON_TYP, RON_MAX, LOSS_DB, P_ANT_MIN

F0 = 915e6
W = 2 * np.pi * F0
Z3 = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "output_network_printed.json")))["z3_ohm"]   # ohm, |Z| at the die at 3 f0
R_G = 4.8                     # ohm, datasheet typical
C_ISS_SCALE_MAX = 8.4 / 7.0   # datasheet C_ISS maximum over typical
L_S = 0.25e-9                 # H, source bumps, pads and four vias through 0.762 mm (estimate, +/-0.1 nH)
R_BIAS = 470.0                # ohm, gate bias feed (PRD 05 section 4.1)
IN_MATCH_LOSS_DB = 0.3
R_TH_JB = 91.0                # K/W, datasheet
V_GS_LIMIT = 6.0              # V, datasheet absolute maximum
I_DQ = 0.010                  # A, quiescent drain current set by the per-unit bias calibration; chosen in efficiency_budget.py
N = 720
TH = 2 * np.pi * np.arange(N) / N
COS1, COS3 = np.cos(TH), np.cos(3 * TH)

_q = np.array(D["fig6_gate_charge_vds50V_id0A05"]["qg_pC"]) * 1e-12
_v = np.array(D["fig6_gate_charge_vds50V_id0A05"]["vgs_V"])
C_LO = (_q[5] - _q[1]) / (_v[5] - _v[1])          # F, gate capacitance below the plateau
C_HI = (_q[-1] - _q[8]) / (_v[-1] - _v[8])        # F, above it
V_PLATEAU = 2.6
_vd = np.array(D["fig5a_capacitance"]["vds_V"])
_crss = np.array(D["fig5a_capacitance"]["crss_pF"]) * 1e-12
_qgd = np.concatenate(([0.0], np.cumsum(0.5 * (_crss[1:] + _crss[:-1]) * np.diff(_vd)))) + _crss[0] * _vd[0]


def gate_charge(vgs, vds, c_scale=1.0):
    """Charge the driver must move: gate-source charge (two slopes) minus the charge on C_GD pulled by the drain."""
    qgs = np.where(vgs < V_PLATEAU, C_LO * vgs, C_LO * V_PLATEAU + C_HI * (vgs - V_PLATEAU))
    return c_scale * (qgs - np.interp(np.clip(vds, 0, _vd[-1]), _vd, _qgd))


def bias_for(idq, tj, dev):
    return brentq(lambda v: float(i_d(v, V_PA_NOM, tj, **dev)) - idq, 1.6, 3.2)


def solve(v_pa, amp, idq, t_board, dev, c_scale=1.0, l_s=L_S, r_bias=R_BIAS):
    """Steady state for one drive amplitude. Returns a dict, or None if the gate would exceed its rating."""
    tj = t_board + 20.0
    x = np.array([0.95 * v_pa, 0.15 * v_pa])
    for _ in range(12):                                   # thermal loop
        vb = bias_for(idq, 25.0, dev)                     # bias is calibrated once, at room temperature, RF off
        vgs = vb + amp * COS1
        def res(p):
            vds = v_pa - p[0] * COS1 + p[1] * COS3
            i = i_d(vgs, vds, tj, **dev)
            return [p[0] - R_L * 2 * np.mean(i * COS1), p[1] + Z3 * 2 * np.mean(i * COS3)]
        x = least_squares(res, x, xtol=1e-10, ftol=1e-10).x
        vds = v_pa - x[0] * COS1 + x[1] * COS3
        i = i_d(vgs, vds, tj, **dev)
        p_dc, p_rf = v_pa * np.mean(i), x[0] ** 2 / (2 * R_L)
        tj_new = t_board + R_TH_JB * (p_dc - p_rf)
        if abs(tj_new - tj) < 0.2:
            break
        tj = 0.5 * (tj + tj_new)
    q1 = 2 * np.mean(gate_charge(vgs, vds, c_scale) * COS1)
    i1 = x[0] / R_L
    p_rg, p_ls, p_bias = 0.5 * (W * q1) ** 2 * R_G, 0.5 * W * l_s * i1 * W * q1, amp ** 2 / (2 * r_bias)
    p_drive = (p_rg + p_ls + p_bias) * 10 ** (IN_MATCH_LOSS_DB / 10)
    return dict(amp=amp, vb=vb, vgs_pk=vb + amp, p_drain=p_rf, p_ant=p_rf * 10 ** (-LOSS_DB / 10), i_dc=float(np.mean(i)),
                eta_d=p_rf / p_dc, tj=tj, i_pk=float(i.max()), vds_min=float(vds.min()), vds_pk=float(vds.max()),
                v3_over_v1=x[1] / x[0], p_rg=p_rg, p_ls=p_ls, p_bias=p_bias, p_drive=p_drive,
                gain_db=10 * np.log10(p_rf / p_drive), c_in=q1 / amp)


# Process corners. The datasheet states limits for RDS(on), C_ISS and V_GS(th) only; the threshold is removed by
# the per-unit bias calibration. It gives NO limit for the transfer curve, so how a 3.3 ohm part differs from a
# typical one above the threshold is not known. Two readings bracket it:
#   "R only":  the extra resistance is in the access regions; saturation current unchanged (voltage axis stretched)
#   "R and I": the channel carries less current at every gate voltage as well (current scaled down by the same ratio)
K = RON_MAX / RON_TYP
CORNERS = {
    "typical part":                        (dict(), 1.0),
    "RDS(on) max, same current (R only)":  (dict(ron_scale=K), C_ISS_SCALE_MAX),
    "RDS(on) max, less current (R and I)": (dict(ron_scale=K ** 0.5, gm_scale=K ** -0.5), C_ISS_SCALE_MAX),
}
# The third reading keeps V/I = RDS(on) max at low voltage: stretching V by sqrt(K) and shrinking I by sqrt(K).


def amp_for_power(p_ant, v_pa, idq, t_board, dev, c_scale):
    f = lambda a: solve(v_pa, a, idq, t_board, dev, c_scale)["p_ant"] - p_ant
    hi = 3.4
    if f(hi) < 0:
        return None
    return brentq(f, 0.6, hi, xtol=1e-3)


def line(r):
    return (f"   +/-{r['amp']:.2f} V  {r['vgs_pk']:.2f} V   {10*np.log10(r['p_ant']*1e3):5.2f} dBm  {r['eta_d']*100:4.1f} %  "
            f"{r['i_dc']*1e3:5.1f} mA  {r['i_pk']*1e3:3.0f} mA  {r['vds_min']:4.2f} V  {r['tj']:3.0f} C   "
            f"{r['p_rg']*1e3:4.1f} + {r['p_ls']*1e3:4.1f} + {r['p_bias']*1e3:3.1f} mW -> {r['p_drive']*1e3:5.1f} mW  "
            f"{10*np.log10(r['p_drive']*1e3):5.2f} dBm  {r['gain_db']:4.1f} dB")


HEAD = ("   gate swing  peak V_GS  antenna    drain eff  I_DC     I_pk    V_DS min  T_J     R_G + L_S + bias feed, with match loss"
        "   at driver  gain")

if __name__ == "__main__":
    IDQ = I_DQ
    print(f"EPC2038 class F final at 915 MHz: R_L = {R_L:.1f} ohm, |Z(3f)| = {Z3:.0f} ohm, network loss {LOSS_DB:.2f} dB")
    print(f"Gate: R_G {R_G} ohm, C {C_LO*1e12:.2f} / {C_HI*1e12:.2f} pF below / above {V_PLATEAU} V, L_S {L_S*1e9:.2f} nH, "
          f"bias feed {R_BIAS:.0f} ohm, input match loss {IN_MATCH_LOSS_DB} dB; quiescent current {IDQ*1e3:.0f} mA")
    print(f"\n1. Typical part, V_PA = {V_PA_NOM:.2f} V, board at 25 C: output against gate swing")
    print(HEAD)
    for a in (0.8, 1.0, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2, 2.4, 2.6, 2.8):
        print(line(solve(V_PA_NOM, a, IDQ, 25.0, {})))
    print("\n2. Gate swing needed for a fixed antenna power (+28.0 dBm is the requirement, +28.7 dBm the sizing's typical figure)")
    print("   case                                              " + HEAD.strip())
    rows = []
    for name, (dev, cs) in CORNERS.items():
        for v_pa, tb, p_dbm in ((V_PA_NOM, 25.0, 28.0), (V_PA_NOM, 25.0, 28.7), (V_PA_NOM, 60.0, 28.0), (V_PA_MIN, 60.0, 28.0), (V_PA_NOM, -20.0, 28.0)):
            p = 10 ** (p_dbm / 10) / 1e3
            a = amp_for_power(p, v_pa, IDQ, tb, dev, cs)
            tag = f"{name[:36]:36s} {v_pa:.2f} V {tb:3.0f} C {p_dbm:.1f} dBm"
            if a is None:
                r = solve(v_pa, 3.4, IDQ, tb, dev, cs)
                print(f"   {tag}: not reached; at +/-3.4 V the antenna power is {10*np.log10(r['p_ant']*1e3):.2f} dBm")
                rows.append((name, v_pa, tb, p_dbm, None))
                continue
            r = solve(v_pa, a, IDQ, tb, dev, cs)
            flag = "  > 6 V gate rating" if r["vgs_pk"] > V_GS_LIMIT else ""
            print(f"   {tag}" + line(r) + flag)
            rows.append((name, v_pa, tb, p_dbm, r))
    print("\n3. What moves the gain (typical part, 8.28 V, board 25 C, +28.0 dBm at the antenna)")
    base_a = amp_for_power(0.631, V_PA_NOM, IDQ, 25.0, {}, 1.0)
    base = solve(V_PA_NOM, base_a, IDQ, 25.0, {})
    print(f"   reference                                   {base['p_drive']*1e3:5.1f} mW  {base['gain_db']:4.1f} dB")
    for label, kw in (("source inductance 0.15 nH", dict(l_s=0.15e-9)), ("source inductance 0.35 nH", dict(l_s=0.35e-9)),
                      ("bias feed 2.2 kohm instead of 470 ohm", dict(r_bias=2200.0)), ("gate capacitance at its maximum (x1.2)", dict(c_scale=C_ISS_SCALE_MAX))):
        f = lambda a: solve(V_PA_NOM, a, IDQ, 25.0, {}, **kw)["p_ant"] - 0.631
        r = solve(V_PA_NOM, brentq(f, 0.6, 3.4, xtol=1e-3), IDQ, 25.0, {}, **kw)
        print(f"   {label:43s} {r['p_drive']*1e3:5.1f} mW  {r['gain_db']:4.1f} dB")
    for idq in (0.002, 0.005, 0.020, 0.030):
        f = lambda a: solve(V_PA_NOM, a, idq, 25.0, {})["p_ant"] - 0.631
        r = solve(V_PA_NOM, brentq(f, 0.4, 3.4, xtol=1e-3), idq, 25.0, {})
        print(f"   quiescent current {idq*1e3:2.0f} mA (bias {r['vb']:.2f} V)        {r['p_drive']*1e3:5.1f} mW  {r['gain_db']:4.1f} dB   "
              f"drain eff {r['eta_d']*100:.1f} % (reference {base['eta_d']*100:.1f} %), gate swing +/-{r['amp']:.2f} V")
    json.dump({"reference": {k: float(v) for k, v in base.items()},
               "cases": [dict(case=n, v_pa=v, t_board=t, p_ant_dbm=p, **({k: float(x) for k, x in r.items()} if r else {"reached": False}))
                         for n, v, t, p, r in rows]},
              open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "final_stage_drive.json"), "w"), indent=1)
