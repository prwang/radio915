"""Input stage of the EPC2038 final: the GRF2013 driver (stage 04) feeding the gate (stage 05), bias of both, one footprint.

Study in branch only (INPUT_STAGE.md). Structures compared (a topology choice: the one list scan rule 2 allows besides capacitors):

  A  "50 ohm interface" (PRD 05 section 4.1 as written): GRF2013 RF_OUT -> printed bias choke to +3.3 V RF (Guerrilla RF's 33 nH,
     drawn as a printed serpentine) -> 100 pF DC block (driver) -> 50 ohm line -> 100 pF DC block (stage 05) -> shunt C_SH ->
     printed series trace -> gate node (470 ohm from VG_FINAL) -> gate bump.
  B  "merged" (direct interstage match): GRF2013 RF_OUT -> node D. At node D a printed shunt loop L_D runs to the +3.3 V RF island,
     which is bypassed to ground by C_BYP: L_D is at once the driver's bias feed and the shunt arm of a high-pass L-section.
     Node D -> series DC block C_BLK -> short gate trace -> gate node (470 ohm from VG_FINAL) -> gate bump. The series arm of the
     L-section is the gate's own capacitance: no shunt capacitor, no series inductor, no 50 ohm line.
  A0 A with the maker's 0402 multilayer 33 nH chip choke in place of the printed one (PRD 04 as written), for the comparison only.
All present 50 ohm to the GRF2013 output: Guerrilla RF's gain, OP1dB and stability data are all measured into 50 ohm.

Gate load (from results/final_stage_drive.json, the design point of final_stage_drive.py): fundamental gate charge q1 = c_in x swing,
gate current w q1, R_eq = 2 (P_RG + P_LS) / (w q1)^2 (R_G plus the part reflected by the common source inductance drain_hb.L_S), in series with c_in,
plus the drain current's further share through the drain-to-gate transfer of the field solution (K_X: a resistance and a reactance in series).
The 470 ohm bias feed is part of the network here, so its loss is counted once, inside the network loss.

Model (JAX, double precision; gradients and Jacobians by automatic differentiation, no finite differences):
  traces    Hammerstad-Jensen L', C' (laminate 0.762 mm, Dk 2.65, tan d 0.003), conductor loss from Pucel's formula (meander_inductor.py)
            x 1.2 roughness, rising as sqrt(f); a lossy TEM line.
  loops     L_D (and the choke of A) as a uniform lossy line of length L / (kL L'(w)); kL, kR, kC calibrated on the field solution of the
            loop as drawn (meander_inductor.py), repeated until the inductance stops moving.
  parts     0402 C0G: ESL 0.45 nH, ESR 0.12 ohm at 1 GHz rising as sqrt(f); ground via pair 0.28 nH (the estimates of
            output_network_printed.py, not vendor data). 0402 resistor: ideal.
Optimiser: SLSQP from the start point below, narrow bounds, minimise the network loss averaged over 902/915/928 MHz with the reflection
at the GRF2013 output <= GAMMA_MAX at the three frequencies (nominal values, src/CLAUDE.md rule 4; GAMMA_MAX because the GRF2013's data are into 50 ohm
only, with no load pull). Conditions of the result: |Gamma|, the GRF2013's stability with B as its load, clearances, the outline and the drive margin
against OP1dB at the design point and hot; the match loss is reported against the 0.3 dB that drain_hb.py's drive figure assumes, not judged. Capacitors continuous first, then
fixed to E24 one at a time, nearest first, everything else re-optimised. In B the placement is part of the same optimisation: the position
of the GRF2013, the two bars of L_D (its height follows from its length), the offsets of C_IN and R_EN are continuous variables; the gaps
between the parts that can approach each other are conditions, and so is the outline of both stages together (input stage and the
stage-05 network as drawn by output_network_printed.py) <= 14.9 x 14.9 mm (15 x 15 mm, the owner's, 19 December 2026). The objective
adds 0.002 dB per mm of outline width + height, so that the free placement packs.

Start point B (derived 18 December 2026 in INPUT_STAGE.md section 3): closed-form L-section from 50 ohm to R_eq = 8.06 ohm with the gate's
-j19.8 ohm as the series arm: shunt X = 50/Q = 21.8 ohm (3.8 nH), series reactance -R_eq Q + 19.8 = +1.4 ohm, taken by a 0.55 mm gate trace
and a 68 pF block with its ESL; bypass 39 pF (series-resonant with ESL + vias at 915 MHz). Placement start (set by hand on 19 December 2026 for
the arrangement of the layout section): RF_OUT land at x -1.70, L_D bars 1.0 and 1.2 mm, C_IN 0.10 mm left of RF_IN and 0.25 mm below it,
R_EN under VENABLE 0.25 mm below it.
Start point A: PRD 05 section 4.1 (8.2 pF, 6.7 nH printed as an 11 mm, 0.3 mm trace).

Reports: loss, bandwidth, sensitivity to C_ISS (x1.2, datasheet maximum) and to R_G (+-30 %, assumed: no datasheet spread), stability of the
GRF2013 (its measured 3.3 V S-parameters, data/grf2013_spars_3v3.json) with each network as its load 10 MHz-10 GHz, harmonic transfer to the
gate, the layout of B with the stage-05 network: both stages in one picture with their outline and the 15 x 15 mm box (clearance 6 mil over
both, picture results/input_stage_layout.png), the port sheets of a field model (ports_b), drive and driver DC power. The layout is drawn
with the field trim of the 3D field solution of both stages (drawn_b, data/input_stage_field_trim.json: L_D height and gate-trace length), as
output_network_printed.drawn draws stage 05 with its own; src/geometry/final_stage.py builds the field model from the same drawing.
Ends with RESULT: PASS or RESULT: FAIL (exit code 2).

Run: timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python input_stage.py
"""
import json
import math
import os
import sys
import time
import numpy as np
import jax
import jax.numpy as jnp
from scipy.optimize import minimize
from shapely.geometry import Polygon, box, LineString
from shapely.ops import unary_union

T_START = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
jax.config.update("jax_enable_x64", True)
jax.config.update("jax_compilation_cache_dir", "results/.jax_cache")
import meander_inductor as mi           # noqa: E402
import microstrip as ms                 # noqa: E402
from epc2038_sizing import V_PA_NOM     # noqa: E402
import efficiency_budget as eb          # noqa: E402

F0 = 915e6
BAND = jnp.array([902e6, 915e6, 928e6])
ER, H, TAND, C0 = ms.ER, ms.H, ms.TAND, ms.C0
ESL, ESR_1G, L_VIAS = 0.45e-9, 0.12, 0.28e-9
ROUGH = 1.2
R_BIAS = 470.0
Z_REF = 50.0
GAMMA_MAX = 0.10                 # reflection at the GRF2013 output against 50 ohm (return loss 20 dB). A condition kept for missing data: the GRF2013's
#                                  gain, OP1dB and stability are measured into 50 ohm only and there is no load-pull data, so its load stays near 50 ohm
LOSS_LIMIT_DB = 0.3              # IN_MATCH_LOSS_DB of drain_hb.py, the match loss its drive figure assumes: the match loss is reported against it (information);
#                                  the driver is judged by its drive margin against OP1dB
LIMIT_S = 30.0                   # optimiser budget of the whole run (the field solutions and the drawing take the rest of the 45 s)
BUDGET = {"left": LIMIT_S, "calls": 0}
E24 = [10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91, 100]
E24_SMALL = [6.2, 6.8, 7.5, 8.2, 9.1, 10.0]
CACHE = "results/.jax_cache/input_stage_field.json"           # field solutions by geometry (ignored by git): later runs start fast

# ---------------------------------------------------------------- gate load, from the drive program's result file
DRV = json.load(open("results/final_stage_drive.json"))


def gate_of(r):
    """Gate model of one solved operating point: R_G part, source-inductance part [ohm], c_in [F], swing [V]."""
    ig = 2 * math.pi * F0 * r["c_in"] * r["amp"]
    return dict(r_g=2 * r["p_rg"] / ig ** 2, r_ls=2 * r["p_ls"] / ig ** 2, c_in=r["c_in"], amp=r["amp"])


GATE = gate_of(DRV["reference"])
# The drain current's further share of the gate's load, beyond the common source inductance that r_ls counts (drain_hb.L_S): the drain-to-gate
# transfer zgd that the field solution of both stages gives with the parts attached (RF_OUT and G open; src/em/stage05/ngsolve/input_diagnosis.py,
# 915 MHz), less the common source path j w l_c it contains. The drain current I_D = beta I_G (beta = |I_1| / (j w q1)) adds beta (zgd - j w l_c) to the
# gate's series impedance; as r_ls = |beta| w L_S, that is r_ls K_X with K_X = ((Im zgd - w l_c) - j Re zgd) / (w L_S), the same for every drive case.
_DG = json.load(open(os.path.join(HERE, "../em/stage05/ngsolve/results/input_diagnosis.json")))
_D0 = _DG["channels"][f"{F0 / 1e6:.0f}"]
K_X = complex((_D0["zgd_ohm"][1] - 2 * math.pi * F0 * _D0["l_c_nh"] * 1e-9) - 1j * _D0["zgd_ohm"][0]) / (2 * math.pi * F0 * DRV["l_s_nh"] * 1e-9)
if abs(DRV["l_s_nh"] - _DG["l_s_nh"]) > 1e-9:
    raise SystemExit("results/final_stage_drive.json was computed with another source inductance than input_diagnosis.json gives: run final_stage_drive.py")


# ---------------------------------------------------------------- drive cases and the driver's compression point
# The GRF2013 runs on the +3.3 V RF rail, where Guerrilla RF's data are measured: its OP1dB (efficiency_budget.op1_dbm, interpolated in dBm against
# the quiescent current between the measured 14.1 dBm at 20 mA and 17.9 dBm at 56 mA) at the design current that output_network_printed.py chose,
# and at 40 mA hot with V_PA low (the firmware's temperature term raises the current).
I_DRV_MA = (eb.I_DRV_MA, 40.0)     # GRF2013 quiescent current [mA] of the margin: design point, and hot with V_PA low (the last case of drive_cases)
op1 = eb.op1_dbm


def i_for(p_dbm):
    """Quiescent current [mA] at which the interpolated OP1dB reaches p_dbm."""
    (i0, p0), (i1, p1) = eb.OP1_POINTS
    return i0 + (p_dbm - p0) * (i1 - i0) / (p1 - p0)


def drive_cases():
    """Operating points of the final (typical part, +28.0 dBm at the antenna) that the drive is judged at: the design point (V_PA_NOM, 25 C)
    and the hot cases (board 60 C) of results/final_stage_drive.json. The margin takes the first at I_DRV_MA[0] and the last at I_DRV_MA[1]."""
    cases = [(f"design point {V_PA_NOM:.2f} V, 25 C", DRV["reference"])]
    for c in DRV["cases"]:
        if c.get("case") == "typical part" and c.get("p_ant_dbm") == 28.0 and c.get("t_board") == 60.0:
            cases.append((f"board 60 C, V_PA {c['v_pa']:.2f} V", c))
    return cases

# ---------------------------------------------------------------- per-length line data (JAX)
_WG = np.linspace(0.15e-3, 2.3e-3, 60)
_RP = np.array([mi.pucel_r(w, F0) for w in _WG])                  # ohm/m at 915 MHz, smooth copper


def hj(w):
    u = w / H
    a = 1 + jnp.log((u ** 4 + (u / 52) ** 2) / (u ** 4 + 0.432)) / 49 + jnp.log(1 + (u / 18.1) ** 3) / 18.7
    b = 0.564 * ((ER - 0.9) / (ER + 3)) ** 0.053
    ee = (ER + 1) / 2 + (ER - 1) / 2 * (1 + 10 / u) ** (-a * b)
    fu = 6 + (2 * jnp.pi - 6) * jnp.exp(-((30.666 / u) ** 0.7528))
    return 60 * jnp.log(fu / u + jnp.sqrt(1 + (2 / u) ** 2)) / jnp.sqrt(ee), ee


def per_length(w):
    """L' [H/m], C' [F/m], R' at 915 MHz [ohm/m, rough], dielectric filling factor of a strip of width w [m]."""
    z0, ee = hj(w)
    return z0 * jnp.sqrt(ee) / C0, jnp.sqrt(ee) / (C0 * z0), ROUGH * jnp.interp(w, _WG, _RP), ER * (ee - 1) / (ee * (ER - 1))


def line(lp, cp, rp, q, length, f):
    """ABCD of a lossy TEM line with per-length L', C', R'(915 MHz), filling factor q."""
    w = 2 * jnp.pi * f
    zs = rp * jnp.sqrt(f / F0) + 1j * w * lp
    yp = w * cp * TAND * q + 1j * w * cp
    g, zc = jnp.sqrt(zs * yp), jnp.sqrt(zs / yp)
    ch, sh = jnp.cosh(g * length), jnp.sinh(g * length)
    return jnp.array([[ch, zc * sh], [sh / zc, ch]])


def trace(w, length, f):
    lp, cp, rp, q = per_length(w)
    return line(lp, cp, rp, q, length, f)


def loop(l_nh, w, cal, f):
    """Printed loop of inductance l_nh at 915 MHz and trace width w as a uniform line; cal = (kL, kR, kC) from its field solution."""
    lp, cp, rp, q = per_length(w)
    length = l_nh * 1e-9 / (cal[0] * lp)
    return line(cal[0] * lp, cal[2] * cp, cal[1] * rp, q, length, f)


def z_cap(c_pf, f, extra_l=0.0):
    w = 2 * jnp.pi * f
    return ESR_1G * jnp.sqrt(f / 1e9) + 1j * w * (ESL + extra_l) + 1 / (1j * w * c_pf * 1e-12)


def ser(z):
    return jnp.array([[1.0 + 0j, z], [0j, 1.0 + 0j]])


def shu(y):
    return jnp.array([[1.0 + 0j, 0j], [y, 1.0 + 0j]])


def shunt_line_to(m, z_end):
    """Admittance into a two-port m (a loop) terminated in z_end."""
    return (m[1, 0] * z_end + m[1, 1]) / (m[0, 0] * z_end + m[0, 1])


def solve_net(m, f, g):
    """Network m from the GRF2013 output to the gate node, loaded by the 470 ohm feed and the gate. g = (R_G part, R_LS part, c_in).
    Returns reflection against 50 ohm, input impedance, power into the gate resistance over power into the network, and over the
    power into gate + feed, and the gate voltage per volt at the input."""
    w = 2 * jnp.pi * f
    zg = g[0] + g[1] * (1 + K_X) + 1 / (1j * w * g[2])
    yl = 1 / zg + 1 / R_BIAS
    vin = m[0, 0] + m[0, 1] * yl                # for 1 V at the gate node
    iin = m[1, 0] + m[1, 1] * yl
    zin = vin / iin
    p_in = 0.5 * jnp.real(vin * jnp.conj(iin))
    p_g = 0.5 * jnp.abs(1 / zg) ** 2 * jnp.real(zg)
    p_b = 0.5 / R_BIAS
    return (zin - Z_REF) / (zin + Z_REF), zin, p_g / p_in, (p_g + p_b) / p_in, 1 / vin


# ---------------------------------------------------------------- the two networks
# B variables. Match: L_D [nH], w_D [mm], l_o [mm] (RF_OUT land -> node D), l_g [mm] (DC block -> gate bump), w_g [mm], C_BLK [pF], C_BYP [pF].
# Placement [mm] (layout below; the arrangement is the structure choice, these are its continuous dimensions): x_o, x of the GRF2013 RF_OUT land
# (the GRF2013 turned by 90 degrees below the RF axis, RF_OUT up into node D); a_D, the bottom bar of L_D along the axis; e_D, its top bar;
# C_IN and R_EN: x offset from their GRF2013 pin and the length of the trace from the pin.
NB = ["LD_nH", "wD_mm", "lo_mm", "lg_mm", "wg_mm", "Cblk_pF", "Cbyp_pF", "xo_mm", "aD_mm", "eD_mm", "cin_dx_mm", "cin_gap_mm", "en_dx_mm", "en_gap_mm"]
XB0 = [3.8, 0.30, 0.40, 0.55, 0.25, 68.0, 39.0, -1.70, 1.00, 1.20, -0.10, 0.25, 0.0, 0.25]
LOB = [2.5, 0.20, 0.30, 0.549, 0.20, 22.0, 33.0, -1.90, 0.40, 0.80, -0.20, 0.16, -0.20, 0.16]   # l_g >= 0.549 mm: DC block and 470 ohm clear of the die and the source pad
HIB = [5.5, 0.40, 1.00, 1.50, 0.40, 100.0, 68.0, -1.55, 2.50, 2.50, 0.20, 0.60, 0.20, 0.60]
W_O = 0.20e-3                                          # RF_OUT trace = width of the GRF2013 land (0.20 mm)
C_DEC_PF = 100e3                                       # 100 nF decoupling on the +3.3 V RF island, beside C_BYP
LEAD_C = 0.45                                          # [mm] cold lead of L_D from its top bar up into the +3.3 V RF island
OPEN_MIN = 0.70                                        # [mm] least clear opening between the two bars of L_D (as for the stage-05 loops)
OUTLINE, OUTLINE_DESIGN = 15.0, 14.9                   # both stages together inside 15 x 15 mm (owner, 19 December 2026); the optimiser holds 14.9
EPS_OUTLINE = 0.002                                    # [dB per mm] weight of the outline (width + height) in the objective: packs the free placement


def ld_tap(w_mm):
    """Copper [mm] from the C_BLK land (node D) to the start of the L_D bar: L_D leaves 6 mil before the land, clear of the C_BLK body.
    It carries the current of L_D, so the solved conductor includes it."""
    return MIN + w_mm / 2


def ld_height(l_nh, w_mm, a_mm, e_mm, cal):
    """Height of L_D [mm] (axis to the centre line of its top bar) for inductance l_nh, width w_mm and bars a_mm, e_mm: the solved path
    (ld_path from the C_BLK land) is tap + a + p + e + LEAD_C long."""
    lp = per_length(w_mm * 1e-3)[0]
    return l_nh * 1e-9 / (cal[0] * lp) * 1e3 - ld_tap(w_mm) - a_mm - e_mm - LEAD_C


def cold_end(c_pf, f):
    """+3.3 V RF island: C_BYP and the 100 nF in parallel, each with its ESL and ground vias."""
    return 1 / (1 / z_cap(c_pf, f, L_VIAS) + 1 / z_cap(C_DEC_PF, f, L_VIAS))


def net_b(x, cal, f):
    x = jnp.asarray(x)
    cold = cold_end(x[6], f)
    y_ld = shunt_line_to(loop(x[0], x[1] * 1e-3, cal, f), cold)
    return trace(W_O, x[2] * 1e-3, f) @ shu(y_ld) @ ser(z_cap(x[5], f)) @ trace(x[4] * 1e-3, x[3] * 1e-3, f)


# A variables: l_s [mm] series trace, w_s [mm], l_50 [mm] the 50 ohm plane, C_SH [pF]; the choke is fixed at Guerrilla RF's 33 nH (its value
# is not a match element; only what a printed one costs is asked)
NA = ["ls_mm", "ws_mm", "l50_mm", "Csh_pF"]
XA0 = [11.0, 0.30, 1.0, 8.2]
LOA = [6.0, 0.20, 1.0, 6.0]
HIA = [14.0, 0.60, 3.0, 10.0]
W50 = float(ms.width_for_z0(50.0))
L_CHOKE_NH = 33.0
# A0: structure A with the maker's 0402 multilayer 33 nH chip choke instead of a printed one (PRD 04 as written; against the stage-05
# printed-inductor rule). Lumped 33 nH, Q 25 at 915 MHz rising as sqrt(f), self-resonance 2.0 GHz: typical 0402 multilayer figures, not
# data of a chosen part.
CHIP_Q, CHIP_SRF = 25.0, 2.0e9


def net_a0(x, cal_ch, f):
    x = jnp.asarray(x)
    w = 2 * jnp.pi * f
    l = L_CHOKE_NH * 1e-9
    z_l = 2 * jnp.pi * F0 * l / CHIP_Q * jnp.sqrt(f / F0) + 1j * w * l
    c_par = 1 / ((2 * jnp.pi * CHIP_SRF) ** 2 * l)
    y_ch = 1 / (z_l + cold_end(100.0, f)) + 1j * w * c_par
    return (trace(W_O, 0.4e-3, f) @ shu(y_ch) @ ser(z_cap(100.0, f)) @ trace(W50, x[2] * 1e-3, f) @ ser(z_cap(100.0, f))
            @ shu(1 / z_cap(x[3], f, L_VIAS)) @ trace(x[1] * 1e-3, x[0] * 1e-3, f))


def net_a(x, cal_ch, f):
    x = jnp.asarray(x)
    y_ch = shunt_line_to(loop(L_CHOKE_NH, 0.2e-3, cal_ch, f), cold_end(100.0, f))
    m = (trace(W_O, 0.4e-3, f) @ shu(y_ch) @ ser(z_cap(100.0, f)) @ trace(W50, x[2] * 1e-3, f) @ ser(z_cap(100.0, f))
         @ shu(1 / z_cap(x[3], f, L_VIAS)) @ trace(x[1] * 1e-3, x[0] * 1e-3, f))
    return m


G0 = jnp.array([GATE["r_g"], GATE["r_ls"], GATE["c_in"]])


def band(netf, x, cal):
    return [solve_net(netf(x, cal, f), f, G0) for f in BAND]


def loss_fn(netf):
    def fn(x, cal):
        loss = -jnp.mean(jnp.array([10 * jnp.log10(o[2]) for o in band(netf, x, cal)]))
        if netf is net_b:
            loss = loss + EPS_OUTLINE * jnp.sum(outline_wh(x, cal)[:2])
        return loss
    return fn


def cons_fn(netf):
    def fn(x, cal):
        c = jnp.array([GAMMA_MAX ** 2 - jnp.abs(o[0]) ** 2 for o in band(netf, x, cal)])
        if netf is net_b:
            c = jnp.concatenate([c, layout_margins(x, cal) / 10])
        return c
    return fn


JIT, EV = {}, {}
for _k, _n in (("B", net_b), ("A", net_a), ("A0", net_a0)):
    JIT[_k] = (jax.jit(jax.value_and_grad(loss_fn(_n))), jax.jit(cons_fn(_n)), jax.jit(jax.jacfwd(cons_fn(_n))))
    EV[_k] = jax.jit(jax.vmap(lambda x, cal, f, g, _n=_n: solve_net(_n(x, cal, f), f, g), in_axes=(None, None, 0, None)))


def optimise(kind, x0, lo, hi, cal, fixed=()):
    """SLSQP with exact gradients from x0; indices in 'fixed' stay at x0. Time comes from the common budget."""
    if BUDGET["left"] <= 0:
        sys.exit("optimiser budget used up")
    t0 = time.time()
    lg, cf, cj = JIT[kind]
    x0 = np.array(x0, float)
    free = np.array([i for i in range(len(x0)) if i not in fixed])
    def full(p):
        x = x0.copy()
        x[free] = p
        return jnp.asarray(x)
    def fun(p):
        v, g = lg(full(p), cal)
        return float(v), np.asarray(g)[free]
    r = minimize(fun, x0[free], jac=True, method="SLSQP", bounds=[(lo[i], hi[i]) for i in free],
                 constraints=[dict(type="ineq", fun=lambda p: np.asarray(cf(full(p), cal)), jac=lambda p: np.asarray(cj(full(p), cal))[:, free])],
                 options=dict(maxiter=200, ftol=1e-10))
    BUDGET["left"] -= time.time() - t0
    BUDGET["calls"] += 1
    x = np.array(full(r.x))
    ok = bool(np.all(np.asarray(cf(jnp.asarray(x), cal)) >= -1e-7))
    return x, ok


def snap_caps(kind, x, lo, hi, cal, idx, series):
    """Fix the capacitors in idx to standard values one at a time, nearest to a standard value first, re-optimising the rest."""
    x, fixed = np.array(x, float), []
    while len(fixed) < len(idx):
        rest = [i for i in idx if i not in fixed]
        i = min(rest, key=lambda k: min(abs(math.log(x[k] / s)) for s in series))
        below = max([v for v in series if v <= x[i]], default=series[0])
        above = min([v for v in series if v >= x[i]], default=series[-1])
        fixed.append(i)
        for val in sorted({below, above}, key=lambda v: abs(math.log(x[i] / v))):      # the nearest standard value, else its other neighbour
            xt = x.copy()
            xt[i] = val
            xt, ok = optimise(kind, xt, lo, hi, cal, fixed=fixed)
            if ok:
                break
        if not ok:
            return xt, False
        x = xt
    return x, True


# ---------------------------------------------------------------- field solutions of the drawn loops
def field_cache():
    return json.load(open(CACHE)) if os.path.exists(CACHE) else {}


def ld_path(p, a, e, lead, xs=0.0):
    """Centre line of L_D (all in one unit): from node D at xs left along the RF axis by a (bottom bar), up the left side by p, right by e
    (top bar), then the cold lead up into the +3.3 V RF island. Open on the right: a C above the axis."""
    return [(xs, 0.0), (xs - a, 0.0), (xs - a, p), (xs - a + e, p), (xs - a + e, p + lead)]


def solve_ld(l_nh, w_mm, a_mm, e_mm):
    key = f"LD C tap {l_nh:.4f} {w_mm:.4f} {a_mm:.3f} {e_mm:.3f} lead {LEAD_C}"
    c = field_cache()
    if key in c:
        return c[key]
    w, a = w_mm * 1e-3, (a_mm + ld_tap(w_mm)) * 1e-3           # the conductor starts at the C_BLK land: tap and bottom bar
    target = l_nh
    for _ in range(3):                                          # solve_size stops within about 1 %: correct its target until L is within 0.2 %
        r = mi.solve_size(lambda p: (ld_path(p, a, e_mm * 1e-3, LEAD_C * 1e-3), w), target * 1e-9, 0.3e-3, 9e-3)
        if r is None:
            sys.exit(f"L_D of {l_nh:.2f} nH cannot be drawn with a {w_mm:.3f} mm trace and bars {a_mm:.3f}, {e_mm:.3f} mm")
        if abs(r["L"] * 1e9 / l_nh - 1) < 0.002:
            break
        target *= l_nh / (r["L"] * 1e9)
    out = dict(p=float(r["p"]), L=float(r["L"]), R=float(r["R"]), Q=float(r["Q"]), C=float(r["C"]), length=float(r["length"]), a=a_mm, e=e_mm)
    c[key] = out
    json.dump(c, open(CACHE, "w"))
    return out


def solve_choke():
    key = f"choke {L_CHOKE_NH:.2f} serpentine 12 legs 0.2 mm trace 0.2 mm gap"
    c = field_cache()
    if key in c:
        return c[key]
    w, g = 0.2e-3, 0.2e-3
    r = mi.solve_size(lambda leg: (mi.serp_pts(12, leg, w, g), w), L_CHOKE_NH * 1e-9, 0.5e-3, 20e-3)
    out = dict(p=float(r["p"]), L=float(r["L"]), R=float(r["R"]), Q=float(r["Q"]), C=float(r["C"]), length=float(r["length"]),
               x_mm=float(r["x"]) * 1e3, y_mm=float(r["y"]) * 1e3)
    c[key] = out
    json.dump(c, open(CACHE, "w"))
    return out


def cal_of(sol, w):
    lp, cp, rp, q = (float(v) for v in per_length(w))
    rp_smooth = rp / ROUGH
    return [sol["L"] / (lp * sol["length"]), sol["R"] / (rp_smooth * sol["length"]), sol["C"] / (cp * sol["length"])]


# ---------------------------------------------------------------- layout of B with the stage-05 network (mm; die at the origin)
# Arrangement (the structure choice; every dimension in it is continuous): the gate trace, C_BLK and R_BIAS on the RF axis at the gate as
# before. The GRF2013 turned by 90 degrees below the axis: RF_OUT (pin 4) on top, a vertical RF_OUT trace up into the C_BLK land (node D);
# RF_IN (pin 3) and VENABLE (pin 1) at its bottom, C_IN and R_EN hanging below them, the SAW arriving from below. L_D above the axis: a C
# from node D left along the axis, up, right, its cold lead up into the +3.3 V RF island; C_BYP, C_DEC and their ground land above the
# island, the +3.3 V RF feed leaving to the left. This keeps the input stage within 3.6 mm of the gate on -x; the stage-05 V_PA feed rises
# beside the LF loop (output_network_printed.vpa_feed) so that the space above the axis is free for L_D.
MIN = 0.1524
MIN_D = MIN + 0.002                # clearance the optimiser holds (the drawing rounds the bars of L_D to 0.001 mm)
BODY_GAP = 0.20
B45 = 0.45 / math.sqrt(2)
DIE = Polygon([(0.636, 0), (0, 0.636), (-0.636, 0), (0, -0.636)])
X_RB = -1.115                      # centre of the 470 ohm: its body 0.165 mm clear of the -y source pad (x >= -0.7)
GEO = {}                           # stage-05 outline and the left edge of its V_PA feed riser, set by stage05_reference()


def place(x, a_mm, e_mm, p_mm):
    """Positions of the placement rules for the values x, L_D bars a_mm, e_mm and height p_mm (numbers or JAX values)."""
    wd, lo, lg, xo, cdx, cgap, edx, egap = x[1], x[2], x[3], x[7], x[10], x[11], x[12], x[13]
    x_cl = -B45 - lg - 1.0                          # left end of the DC block body
    xs = x_cl - 0.05 - MIN - wd / 2                 # L_D leaves node D 6 mil before the C_BLK land (clear of the C_BLK body)
    xl, xe = xs - a_mm, xs - a_mm + e_mm           # left side, end of the top bar
    yu = -1.25 - lo                                 # GRF2013 centre: RF_OUT land top edge lo below the C_BLK land (y -0.30)
    ypb = yu - 0.95                                 # bottom edge of its bottom lands
    return dict(x_cl=x_cl, xs=xs, xl=xl, xe=xe, xr=xe + wd / 2, yi=p_mm + LEAD_C, p=p_mm, xo=xo, xu=xo - 0.5, yu=yu, ypb=ypb,
                xc=xo + cdx, yt=ypb - cgap, xen=xo - 1.0 + edx, ye=ypb - egap, wd=wd)


def edges(q):
    """Left, bottom, top edge of the input stage (copper, without the feeds that leave it) from place()."""
    left = [q["xr"] - 1.80, q["xl"] - q["wd"] / 2, q["xo"] - 1.10, q["xc"] - 0.30, q["xen"] - 0.30]
    return left, [q["yt"] - 1.30, q["ye"] - 1.50], [q["yi"] + 2.00]


def outline_wh(x, cal):
    """Width and height of both stages together [mm] (stage 05 as output_network_printed.stage_box counts it)."""
    q = place(x, x[8], x[9], ld_height(x[0], x[1], x[8], x[9], cal))
    left, bottom, top = edges(q)
    g = GEO["box"]
    lft = jnp.min(jnp.stack(left + [g[0]]))
    return jnp.stack([g[2] - lft, jnp.max(jnp.stack(top + [g[3]])) - jnp.min(jnp.stack(bottom + [g[1]]))])


def layout_margins(x, cal):
    """Placement conditions [mm], >= 0 when met: the gaps of the parts that can approach each other, the opening of L_D, the outline."""
    q = place(x, x[8], x[9], ld_height(x[0], x[1], x[8], x[9], cal))
    return jnp.stack([(X_RB - 0.25 - MIN_D) - (q["xu"] + 0.75),              # GRF2013 body (1.5 x 1.5 mm) clear of the R_BIAS lands
                      (q["xo"] - 0.10) - (q["x_cl"] - 0.05),                  # RF_OUT trace inside the C_BLK land
                      (q["x_cl"] + 0.35) - (q["xo"] + 0.10),
                      (X_RB - 0.10 - MIN_D) - (q["xc"] + 0.30),               # C_IN column clear of the VG_FINAL feed going down
                      (q["xc"] - 0.30) - (q["xen"] + 0.30) - MIN_D,           # C_IN beside R_EN
                      (GEO["xv"] - MIN_D) - q["xr"],                          # top bar, cold lead and island left of the stage-05 V_PA riser
                      q["p"] - q["wd"] - OPEN_MIN] +                          # opening of L_D
                     list(OUTLINE_DESIGN - outline_wh(x, cal)))


def build_b(v, sol):
    """Shapes of the input stage: name -> (polygon, net), and the centre line of L_D. sol: field solution of L_D (height p [m], bars a, e [mm]).
    Nets that may touch are listed in TOUCH."""
    from shapely import affinity
    x = [v[n] for n in NB]
    q = place(x, sol["a"], sol["e"], sol["p"] * 1e3)
    s, wd, x_cl = {}, v["wD_mm"], q["x_cl"]
    x_cr = x_cl + 1.0
    s["gate trace"] = (box(x_cr - 0.05, -v["wg_mm"] / 2, -B45, v["wg_mm"] / 2), "G")
    s["C_BLK land G"] = (box(x_cr - 0.35, -0.3, x_cr + 0.05, 0.3), "G")
    s["C_BLK land D"] = (box(x_cl - 0.05, -0.3, x_cl + 0.35, 0.3), "D")
    s["C_BLK capacitor"] = (box(x_cl, -0.25, x_cr, 0.25), "C_BLK")
    s["R_BIAS land G"] = (unary_union([box(X_RB - 0.25, -0.95, X_RB + 0.25, -0.55), box(X_RB - 0.10, -0.6, X_RB + 0.10, 0.0)]), "G")
    s["R_BIAS resistor"] = (box(X_RB - 0.25, -1.75, X_RB + 0.25, -0.75), "R_BIAS")
    s["R_BIAS land VG"] = (box(X_RB - 0.25, -1.95, X_RB + 0.25, -1.55), "VG")
    s["VG_FINAL feed"] = (box(X_RB - 0.10, -2.6, X_RB + 0.10, -1.9), "VG")
    # GRF2013 (DFN-6, land pattern of its datasheet) turned by 90 degrees counter-clockwise: pin 4 RF_OUT top right, pin 3 RF_IN bottom right,
    # pin 1 VENABLE bottom left; pins 2, 5, 6 tied to the paddle by ties as wide as the pins (0.20 mm: a narrower tie would be a sliver under MIN)
    u = lambda g: affinity.translate(affinity.rotate(g, 90, origin=(0, 0)), q["xu"], q["yu"])
    s["U8 pin 4 RF_OUT"] = (u(box(0.55, -0.6, 0.95, -0.4)), "D")
    s["U8 pin 3 RF_IN"] = (u(box(-0.95, -0.6, -0.55, -0.4)), "IN")
    s["U8 pin 1 VENABLE"] = (u(box(-0.95, 0.4, -0.55, 0.6)), "EN")
    s["U8 paddle and pins 2, 5, 6"] = (u(unary_union([box(-0.3, -0.55, 0.3, 0.55), box(-0.95, -0.1, -0.55, 0.1), box(0.55, -0.1, 0.95, 0.1),
                                                      box(0.55, 0.4, 0.95, 0.6), box(-0.55, -0.1, -0.3, 0.1), box(0.3, -0.1, 0.55, 0.1),
                                                      box(0.3, 0.4, 0.55, 0.6)])), "GND")
    xo, ypb = q["xo"], q["ypb"]
    s["RF_OUT trace"] = (box(xo - 0.10, q["yu"] + 0.90, xo + 0.10, -0.3 + 1e-3), "D")
    s["node D tap"] = (box(q["xs"], -wd / 2, x_cl - 0.05 + 1e-3, wd / 2), "D")
    # input side: RF_IN -> 100 pF DC block (C_IN) -> from the SAW, below
    xc, yt = q["xc"], q["yt"]
    s["RF_IN trace"] = (box(xo - 0.10, yt - 1e-3, xo + 0.10, ypb + 0.05), "IN")
    s["C_IN land U8"] = (box(xc - 0.3, yt - 0.4, xc + 0.3, yt), "IN")
    s["C_IN capacitor"] = (box(xc - 0.25, yt - 1.0, xc + 0.25, yt), "C_IN")
    s["C_IN land SAW"] = (box(xc - 0.3, yt - 1.3, xc + 0.3, yt - 0.9), "SAW")
    s["from SAW"] = (box(xc - 0.25, yt - 1.85, xc + 0.25, yt - 1.25), "SAW")
    # VENABLE resistor (series resistor from DRV_TRIM), below pin 1
    xen, ye = q["xen"], q["ye"]
    s["VENABLE trace"] = (box(xo - 1.10, ye - 1e-3, xo - 0.90, ypb + 0.05), "EN")
    s["R_EN land U8"] = (box(xen - 0.3, ye - 0.5, xen + 0.3, ye), "EN")
    s["R_EN resistor"] = (box(xen - 0.25, ye - 1.2, xen + 0.25, ye - 0.2), "R_EN")
    s["R_EN land TRIM"] = (box(xen - 0.3, ye - 1.5, xen + 0.3, ye - 0.9), "TRIM")
    # L_D and the +3.3 V RF island with its bypass capacitors above it
    pts = ld_path(q["p"], sol["a"], sol["e"], LEAD_C, q["xs"])
    s["L_D"] = (unary_union([box(min(a[0], b[0]) - wd / 2, min(a[1], b[1]) - wd / 2, max(a[0], b[0]) + wd / 2, max(a[1], b[1]) + wd / 2)
                             for a, b in zip(pts[:-1], pts[1:])]), "LD")
    xr, yi = q["xr"], q["yi"]                        # right edge of the island = right edge of the cold lead; the lead ends at yi
    yb = q["p"] + wd / 2 + MIN_D                     # lower edge of the island and the feed: MIN_D above the top bar of L_D, which they do not join
    s["VDD island"] = (box(xr - 0.65, yb, xr, yi + 0.65), "VDD")
    s["C_BYP capacitor"] = (box(xr - 0.60, yi + 0.40, xr - 0.10, yi + 1.40), "C_BYP")
    s["+3.3 V RF feed"] = (box(xr - 2.10, yb, xr - 0.60, yb + 0.20), "VDD")
    s["C_DEC land VDD"] = (box(xr - 1.55, yi - 0.05, xr - 0.95, yi + 0.65), "VDD")
    s["C_DEC capacitor"] = (box(xr - 1.50, yi + 0.40, xr - 1.00, yi + 1.40), "C_DEC")
    s["bypass ground land"] = (box(xr - 1.80, yi + 1.10, xr - 0.10, yi + 2.00), "GND")
    return s, pts


TRIM_B = os.path.join(HERE, "data", "input_stage_field_trim.json")
X_KEYS = ("x_cl", "xs", "xl", "xe", "xr", "xo", "xu", "xc", "xen")         # x positions of place(): moved by a change of the gate-trace length


def drawn_b(v, sol, change=None):
    """The input stage as drawn: build_b at the values v and the solved L_D sol, plus the field trim (data/input_stage_field_trim.json: changes [mm]
    found on the 3D field solution of both stages, src/em/stage05/ngsolve/lengths.py), or plus 'change' in its place:
      hD_mm  height of L_D: its top bar, cold lead, the +3.3 V RF island with C_BYP, C_DEC, their ground land and the feed move up; the left bar stretches
      lg_mm  length of the gate trace: it stretches, and everything of the input stage left of it (C_BLK, R_BIAS, L_D, U8, ...) moves to -x rigidly.
    Returns the shapes, the centre line of L_D and place() of the drawing."""
    t = json.load(open(TRIM_B)) if change is None else change
    dh, dl = t.get("hD_mm", 0.0), t.get("lg_mm", 0.0)
    sol = dict(sol, p=sol["p"] + dh * 1e-3)
    s, pts = build_b(v, sol)
    q = place([v[n] for n in NB], sol["a"], sol["e"], sol["p"] * 1e3)
    if dl:
        from shapely import affinity
        s = {n: (affinity.translate(g, -dl, 0.0), net) for n, (g, net) in s.items()}
        b = s["gate trace"][0].bounds
        s["gate trace"] = (box(b[0], b[1], -B45, b[3]), "G")
        pts = [(x - dl, y) for x, y in pts]
        q = {k: (val - dl if k in X_KEYS else val) for k, val in q.items()}
    return s, pts, q


OUTSIDE = ("from SAW", "+3.3 V RF feed", "VG_FINAL feed")      # feeds that leave the footprint: not counted in its outline
TOUCH = {frozenset(p) for p in [("D", "C_BLK"), ("G", "C_BLK"), ("G", "R_BIAS"), ("VG", "R_BIAS"), ("D", "LD"), ("VDD", "LD"),
                                 ("VDD", "C_BYP"), ("GND", "C_BYP"), ("VDD", "C_DEC"), ("GND", "C_DEC"), ("IN", "C_IN"), ("SAW", "C_IN"),
                                 ("EN", "R_EN"), ("TRIM", "R_EN")]}


def ports_b(s, q):
    """Port sheets of a field model of the input stage, from the shapes of build_b: name -> list of (polygon, unit vector from - to +); the
    centres of its ground vias; the board edge its RF line ends on (none: the SAW and the feeds continue on the board).
      RF_OUT  GRF2013 pin 4 to its paddle (ground);  gate  gate bump to the two source bumps (one sheet along each die edge, in parallel);
      C_BLK, C_BYP, C_DEC, C_IN, R_BIAS, R_EN  the gap between the two lands (or land and island) under each part.
    q: positions from place()."""
    import yaml
    bump = yaml.safe_load(open(os.path.join(HERE, "..", "params", "stage05.yaml")))["bump_pad_mm"]
    b = lambda n: s[n][0].bounds
    out = {}
    p4, xu, yu = b("U8 pin 4 RF_OUT"), q["xu"], q["yu"]
    out["RF_OUT"] = [(box(p4[0], yu + 0.30, min(p4[2], xu + 0.55), p4[1]), (0.0, 1.0))]      # pin 4 down to the paddle (x to xu + 0.55)
    r, qq = bump / math.sqrt(2), 1 / math.sqrt(2)
    out["gate"] = [(Polygon([(-(B45 - r), 0), (-B45, sy * r), (-r, sy * B45), (0, sy * (B45 - r))]), (-qq, -sy * qq)) for sy in (1, -1)]
    g, d = b("C_BLK land G"), b("C_BLK land D")
    out["C_BLK"] = [(box(d[2], -0.25, g[0], 0.25), (-1.0, 0.0))]                  # + at node D
    isl, gl = b("VDD island"), b("bypass ground land")
    cb, cd = b("C_BYP capacitor"), b("C_DEC capacitor")
    out["C_BYP"] = [(box(cb[0], isl[3], cb[2], gl[1]), (0.0, -1.0))]               # + at the island
    out["C_DEC"] = [(box(cd[0], b("C_DEC land VDD")[3], cd[2], gl[1]), (0.0, -1.0))]
    rg, rv = b("R_BIAS land G"), b("R_BIAS land VG")
    out["R_BIAS"] = [(box(rv[0], rv[3], rv[2], rg[1]), (0.0, 1.0))]                 # + at the gate node
    eu, et = b("R_EN land U8"), b("R_EN land TRIM")
    out["R_EN"] = [(box(eu[0] + 0.05, et[3], eu[2] - 0.05, eu[1]), (0.0, 1.0))]      # + at VENABLE
    cu, cs = b("C_IN land U8"), b("C_IN land SAW")
    out["C_IN"] = [(box(cu[0] + 0.05, cs[3], cu[2] - 0.05, cu[1]), (0.0, 1.0))]      # + at RF_IN
    vias = [(xu + dx, yu) for dx in (-0.35, 0.0, 0.35)] + [(gl[0] + dx, (gl[1] + gl[3]) / 2) for dx in (0.35, 0.85, 1.35)]
    return out, vias, None


def stage05_reference(change=None):
    """Shapes of the stage-05 output network as drawn (output_network_printed.drawn, with its stored field trim or 'change' in its place), without its
    gate trace (replaced here); sets GEO: its outline (output_network_printed.stage_box) and the left edge of its V_PA feed riser."""
    import output_network_printed as onp
    js = json.load(open("results/output_network_printed.json"))
    side = {k: js["inductors"][k]["side_mm"] for k in ("LF", "L2", "L3")}
    folded = {k: js["inductors"][k]["folded"] for k in ("LF", "L2", "L3")}
    _, (s, touch, paths) = onp.drawn(js["values"], side, folded, change)
    GEO.update(box=tuple(onp.stage_box(s)), xv=s["V_PA feed"].bounds[0])
    out = {}
    for n, g in s.items():
        if n == "gate trace":
            continue
        net = "GND" if ("source" in n or "ground land" in n) else "S05:" + n
        out["stage 05 " + n] = (g, net)
    return out, paths, js


def combined_box(mine, theirs):
    """Outline of both stages [x0, y0, x1, y1]: the input stage without its outgoing feeds, the die, and stage 05 as stage_box counts it."""
    cu = unary_union([g for n, (g, net) in mine.items() if n not in OUTSIDE] + [DIE]).bounds
    g = GEO["box"]
    return (min(cu[0], g[0]), min(cu[1], g[1]), max(cu[2], g[2]), max(cu[3], g[3]))


def clearances(mine, theirs, ld_pts, wd):
    """Clearance violations (a, b, distance) of the input stage, inside itself and against stage 05: MIN between shapes whose nets may not touch (TOUCH),
    BODY_GAP from the die to every part, MIN between non-adjacent segments of L_D; and output_network_printed.process_rules on the copper of both stages
    (no slot, notch or sliver under MIN, part bodies BODY_MIN apart), the pieces and pairs that concern the input stage."""
    import output_network_printed as onp
    shapes = dict(mine, **theirs)
    names = list(shapes)
    part = lambda n: "capacitor" in n or "resistor" in n
    bad = onp.process_rules(unary_union([g for n, (g, nt) in shapes.items() if not part(n)]), {n: g for n, (g, nt) in shapes.items() if part(n)},
                            (unary_union([g for n, (g, nt) in mine.items() if not part(n)]), {n for n in mine if part(n)}))
    ok = lambda a, b: a == b or frozenset((a, b)) in TOUCH
    for i, a in enumerate(names):
        ga, na = shapes[a]
        for b in names[i + 1:]:
            if a in theirs and b in theirs:            # pairs inside the stage-05 network are checked by output_network_printed.py
                continue
            gb, nb = shapes[b]
            if ok(na, nb):
                continue
            d = ga.distance(gb)
            if d < MIN - 1e-6:
                bad.append((a, b, d))
    for n, (g, net) in mine.items():
        if net in ("C_BLK", "C_BYP", "C_DEC", "C_IN", "R_BIAS", "R_EN") and DIE.distance(g) < BODY_GAP - 1e-6:
            bad.append(("die body", n, DIE.distance(g)))
    for n, (g, net) in mine.items():
        if DIE.distance(g) < MIN - 1e-6 and net not in ("G",):
            bad.append(("die body", n, DIE.distance(g)))
    segs = [LineString([a, b]).buffer(wd / 2, cap_style=3) for a, b in zip(ld_pts[:-1], ld_pts[1:])]
    for i in range(len(segs)):
        for j in range(i + 2, len(segs)):
            if segs[i].distance(segs[j]) < MIN - 1e-6:
                bad.append((f"L_D segment {i}", f"L_D segment {j}", segs[i].distance(segs[j])))
    return bad


def draw(mine, theirs, paths05, js05, ld_pts, v, sol, q, cbox, bad, fname):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as P, Rectangle, Circle
    fig, ax = plt.subplots(figsize=(13, 12.5))
    def col(n, net):
        if "capacitor" in n:
            return "#3b6ea5"
        if "resistor" in n:
            return "#4a4a4a"
        if net == "GND":
            return "#8a8a8a"
        if net == "LD" or n in ("stage 05 LF", "stage 05 L2", "stage 05 L3"):
            return "#b03a3a"
        if net in ("VDD", "VG", "TRIM", "EN") or "V_PA" in n:
            return "#e7c9a0"
        return "#c9853a"
    for n, (g, net) in list(theirs.items()) + list(mine.items()):
        for poly in (g.geoms if hasattr(g, "geoms") else [g]):
            ax.add_patch(P(np.array(poly.exterior.coords), fc=col(n, net), ec="k", lw=0.4, zorder=3 if ("capacitor" in n or "resistor" in n) else 2))
    ax.add_patch(P(np.array(DIE.exterior.coords), fc="#f2f2f2", ec="k", lw=0.6, alpha=0.9, zorder=4))
    for bx, by in ((-B45, 0), (B45, 0), (0, B45), (0, -B45)):
        ax.add_patch(Circle((bx, by), 0.1, fc="#bbb", ec="k", lw=0.4, zorder=5))
    _, vias, _ = ports_b(mine, q)
    import output_network_printed as onp
    st = {n[len("stage 05 "):]: g for n, (g, net) in theirs.items()}
    vias += [(vx, vy) for vy in (onp.VIA_Y, -onp.VIA_Y, -onp.VIA_Y2) for vx in (-0.45, 0.05)]
    vias += [(st[f"{k} ground land"].centroid.x + dx, st[f"{k} ground land"].centroid.y) for k in ("CH", "C2", "C3", "C4") for dx in (-0.35, 0.35)]
    for vx, vy in vias:
        ax.add_patch(Circle((vx, vy), 0.15, fc="w", ec="k", lw=0.8, zorder=6))
    ax.plot(*zip(*ld_pts), color="w", lw=0.6, zorder=6)
    for k, (pts, w) in paths05.items():
        ax.plot(*zip(*pts), color="w", lw=0.6, zorder=6)
    T = lambda xx, yy, t, **k: ax.text(xx, yy, t, zorder=8, **dict(dict(fontsize=8), **k))
    bb = lambda n: mine[n][0].bounds
    pad = bb("U8 paddle and pins 2, 5, 6")
    xu, yu = (pad[0] + pad[2]) / 2, (pad[1] + pad[3]) / 2
    ax.add_patch(Rectangle((xu - 0.75, yu - 0.75), 1.5, 1.5, fc="none", ec="k", ls="--", lw=0.8, zorder=6))
    T(xu - 0.85, yu, "U8 GRF2013\nDFN-6, turned 90 deg", ha="right", va="center")
    c = bb("C_BLK capacitor")
    T((c[0] + c[2]) / 2, 0.35, f"C_BLK\n{v['Cblk_pF']:g} pF", ha="center", va="bottom", fontsize=7)
    lb = mine["L_D"][0].bounds
    T(lb[0] + 0.45, (lb[1] + lb[3]) / 2, f"L_D {sol['L']*1e9:.2f} nH\nQ {sol['Q']:.0f}\n{v['wD_mm']:.3f} mm\n{lb[2]-lb[0]:.2f} x {lb[3]-lb[1]:.2f}",
      ha="left", va="center", color="#7a1f1f", fontsize=7)
    c = bb("C_BYP capacitor")
    T(c[2] + 0.06, (c[1] + c[3]) / 2, f"C_BYP\n{v['Cbyp_pF']:g} pF", va="center", fontsize=7)
    c = bb("C_DEC capacitor")
    T(c[0] - 0.06, (c[1] + c[3]) / 2, "C_DEC\n100 nF", va="center", ha="right", fontsize=7)
    c = bb("+3.3 V RF feed")
    T(c[0], c[3] + 0.05, "+3.3 V RF", va="bottom", ha="right", fontsize=7)
    c = bb("R_BIAS resistor")
    T(c[2] + 0.06, (c[1] + c[3]) / 2, "R_BIAS\n470 ohm", va="center", fontsize=7)
    T(X_RB + 0.15, -2.6, "VG_FINAL", va="top", fontsize=7)
    c = bb("R_EN resistor")
    T(c[0] - 0.06, (c[1] + c[3]) / 2, "R_EN", va="center", ha="right", fontsize=7)
    T(c[0] - 0.06, c[1] - 0.25, "DRV_TRIM", va="top", ha="right", fontsize=7)
    c = bb("C_IN capacitor")
    T(c[2] + 0.06, (c[1] + c[3]) / 2, "C_IN\n100 pF", va="center", fontsize=7)
    c = bb("from SAW")
    T((c[0] + c[2]) / 2, c[1] - 0.05, "from SAW", va="top", ha="center", fontsize=7)
    T(0.15, 0.7, "Q5 EPC2038", ha="left", va="bottom", fontsize=7)
    vals = js05["values"]
    for k in ("LF", "L2", "L3"):
        b = st[k].bounds
        d = js05["inductors"][k]
        T((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, f"{k}\n{d['L_nH']:.2f} nH", ha="center", va="center", color="#7a1f1f", fontsize=7.5)
    for k, lk in (("CH", "lH_mm"), ("C2", "l2_mm"), ("C3", "l3_mm"), ("C4", "l4_mm")):
        b = st[f"{k} capacitor"].bounds
        T(b[2] + 0.06, (b[1] + b[3]) / 2, f"{k} {vals[k + '_pF']:g} pF", va="center", fontsize=7)
    b = st["CB capacitor"].bounds
    T(b[0], 0.3, f"CB {vals['CB_pF']:g} pF", va="bottom", fontsize=7)
    b = st["T1"].bounds
    T((b[0] + b[2]) / 2, 0.3, "T1", ha="center", va="bottom", fontsize=7.5)
    b = st["V_PA feed"].bounds
    T(b[0] + 0.35, b[3] - 0.1, "V_PA", va="top", fontsize=7)
    b = st["50 ohm line"].bounds
    T(b[2] - 0.1, b[3] + 0.05, "50 ohm out", ha="right", va="bottom", fontsize=7)
    x0, y0, x1, y1 = cbox
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="none", ec="#2a7", ls=":", lw=1.4, zorder=7))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    ax.add_patch(Rectangle((cx - OUTLINE / 2, cy - OUTLINE / 2), OUTLINE, OUTLINE, fc="none", ec="#27c", ls="--", lw=1.1, zorder=7))
    T(cx - OUTLINE / 2, cy - OUTLINE / 2 - 0.15, f"both stages {x1-x0:.2f} x {y1-y0:.2f} mm: x {x0:.2f} .. {x1:.2f}, y {y0:.2f} .. {y1:.2f} (green, dotted); "
      f"{OUTLINE:.0f} x {OUTLINE:.0f} mm (blue, dashed)", va="top", color="#176", fontsize=9)
    for i, (a, b2, d) in enumerate(bad):
        T(cx - OUTLINE / 2, cy + OUTLINE / 2 + 0.2 + 0.3 * i, f"CLEARANCE: {a} to {b2}: {d:.3f} mm", color="r")
    ax.set_title("Input stage (GRF2013 -> printed L_D to +3.3 V RF -> C_BLK -> gate) and stage-05 output network together. Top view, mm; die at the origin.\n"
                 "Brown = RF copper, red = printed inductors, grey = ground with vias (white), blue = 0402 C0G, black = 0402 resistors, light = DC feeds.",
                 fontsize=9.5)
    ax.set_xlim(cx - OUTLINE / 2 - 1.0, cx + OUTLINE / 2 + 1.0)
    ax.set_ylim(cy - OUTLINE / 2 - 1.0, cy + OUTLINE / 2 + 0.6 + 0.3 * len(bad))
    ax.set_aspect("equal")
    ax.grid(True, lw=0.3, alpha=0.4)
    fig.tight_layout()
    fig.savefig(fname, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------- numpy evaluations for the reports
def evaluate(kind, x, cal, f, cs=1.0, rg=1.0, gate=None):
    """Vectorised over the frequencies f: [Gamma, Z_in, eta to the gate resistance, eta to gate + feed, V_gate per V_in]."""
    gate = GATE if gate is None else gate
    g = jnp.array([gate["r_g"] * rg, gate["r_ls"], gate["c_in"] * cs])
    out = EV[kind](jnp.asarray(x), jnp.asarray(cal), jnp.atleast_1d(jnp.asarray(f, float)), g)
    return [np.asarray(v) for v in out]


def stability(netf, x, cal):
    """|Gamma_in| of the GRF2013 (measured 3.3 V S-parameters) with the network as its load, and mu of the part alone."""
    d = json.load(open("data/grf2013_spars_3v3.json"))
    res = {}
    for k, sset in d["sets"].items():
        f = np.array(sset["f_Hz"])
        ri = np.array(sset["ri"])
        s11, s21, s12, s22 = (ri[:, 2 * i] + 1j * ri[:, 2 * i + 1] for i in range(4))
        gl = evaluate(netf, x, cal, f)[0]
        gin = s11 + s12 * s21 * gl / (1 - s22 * gl)
        det = s11 * s22 - s12 * s21
        mu = (1 - abs(s11) ** 2) / (abs(s22 - det * np.conj(s11)) + abs(s12 * s21))
        i = int(np.argmax(abs(gin)))
        res[k] = dict(max_gin=float(abs(gin[i])), f_at=float(f[i]), min_mu=float(mu.min()), f_mu=float(f[int(np.argmin(mu))]),
                      max_gl=float(np.abs(gl).max()))
    return res, d["source"]


def report_net(name, netf, x, cal, names):
    print(f"  {name}: " + ", ".join(f"{n} {v:.4g}" for n, v in zip(names, x)))
    rows = []
    for f in (902e6, 915e6, 928e6):
        gam, zin, eta, eta_gb, vg = (v[0] for v in evaluate(netf, x, cal, f))
        rows.append((f, float(abs(gam)), complex(zin), -10 * math.log10(float(eta)), -10 * math.log10(float(eta_gb))))
        print(f"    {f/1e6:5.0f} MHz: |Gamma| at the GRF2013 {abs(gam):.3f} (return loss {-20*math.log10(abs(gam)):.1f} dB), Z_in {complex(zin).real:5.1f} "
              f"{complex(zin).imag:+5.1f}j ohm; loss to the gate resistance {rows[-1][3]:.3f} dB, of which match (without the 470 ohm feed) {rows[-1][4]:.3f} dB")
    return rows


if __name__ == "__main__":
    os.makedirs("results/.jax_cache", exist_ok=True)
    g = GATE
    print("Input stage of the EPC2038 final, fed by the GRF2013 (study; INPUT_STAGE.md)")
    print(f"Gate load at the design point (results/final_stage_drive.json): R_G part {g['r_g']:.2f} ohm + source-inductance part {g['r_ls']:.2f} ohm "
          f"= {g['r_g']+g['r_ls']:.2f} ohm, in series with {g['c_in']*1e12:.2f} pF ({-1/(2*math.pi*F0*g['c_in']):.1f}j ohm); swing +/-{g['amp']:.2f} V; "
          f"470 ohm feed to VG_FINAL at the gate node")
    print(f"Conditions: |Gamma| <= {GAMMA_MAX} against 50 ohm at the GRF2013 output at 902/915/928 MHz (its data are into 50 ohm, no load pull); the match loss is reported")

    # ---------------- structure B
    t0 = time.time()

    def converge(x, cal, fixed=()):
        """Optimise, draw and field-solve L_D, recalibrate; again from the last values until the calibration moves < 0.5 %. The last pass keeps
        L_D (inductance, width, bars) as drawn and solved, so that the drawing is the layout the model evaluates."""
        for it in range(5):
            x, ok = optimise("B", x, LOB, HIB, cal, fixed=fixed)
            x[0], x[1], x[8], x[9] = round(float(x[0]), 4), round(float(x[1]), 4), math.floor(float(x[8]) * 1e3) / 1e3, math.floor(float(x[9]) * 1e3) / 1e3      # bars drawn on a 1 um grid, rounded down: the outline and the gaps they set stay met
            sol = solve_ld(round(float(x[0]), 4), round(float(x[1]), 4), x[8], x[9])
            new = cal_of(sol, round(float(x[1]), 4) * 1e-3)
            moved = max(abs(a / b - 1) for a, b in zip(new, cal))
            cal = new
            if moved < 0.005:
                break
        x[0] = sol["L"] * 1e9                       # the inductance of the loop as drawn: the calibration was made on it
        x, ok = optimise("B", x, LOB, HIB, cal, fixed=tuple(fixed) + (0, 1, 8, 9))
        return x, ok, cal, sol, it + 1

    theirs, paths05, js05 = stage05_reference()                   # the stage-05 network as drawn: its outline enters the conditions of B
    xb, ok_c, cal_b, sol, n1 = converge(np.array(XB0, float), [1.0, 1.0, 1.0])
    if not ok_c:
        sys.exit("structure B: no point meets the conditions inside the bounds from the start point")
    xb_cont = xb.copy()
    xb, ok_s = snap_caps("B", xb, LOB, HIB, cal_b, [5, 6], E24)
    xb, ok_b, cal_b, sol, n2 = converge(xb, cal_b, fixed=(5, 6))
    print(f"\n1. Structure B (merged): optimised with L_D calibrated on its field solution ({n1} + {n2} passes, kL/kR/kC "
          f"{cal_b[0]:.3f}/{cal_b[1]:.3f}/{cal_b[2]:.3f}); {time.time()-t0:.1f} s")
    print("  continuous capacitors: C_BLK %.1f pF, C_BYP %.1f pF; fixed to E24 one at a time" % (xb_cont[5], xb_cont[6]))
    rows_b = report_net("B", "B", xb, cal_b, NB)
    print(f"    L_D as drawn: {sol['L']*1e9:.2f} nH, R {sol['R']:.3f} ohm smooth (Q {sol['Q']:.0f}), stray {sol['C']*1e12:.3f} pF, trace {sol['length']*1e3:.2f} mm, "
          f"bars {sol['a']:.3f} / {sol['e']:.3f} mm, height {sol['p']*1e3:.2f} mm")

    # ---------------- structure A
    t0 = time.time()
    ch = solve_choke()
    cal_ch = cal_of(ch, 0.2e-3)
    xa, ok_a = optimise("A", XA0, LOA, HIA, cal_ch)
    xa, ok_a2 = snap_caps("A", xa, LOA, HIA, cal_ch, [3], E24_SMALL)
    ok_a = ok_a and ok_a2
    srf = 1 / (2 * math.pi * math.sqrt(ch["L"] * ch["C"] / 3))
    print(f"\n2. Structure A (50 ohm interface, PRD 05 section 4.1) with the driver's 33 nH choke printed: {time.time()-t0:.1f} s"
          f" ({'conditions met' if ok_a else 'CONDITIONS NOT MET'})")
    print(f"  printed choke: serpentine, 12 legs, 0.2 mm trace and gap, {ch['x_mm']:.2f} x {ch['y_mm']:.2f} mm, {ch['length']*1e3:.0f} mm of trace, "
          f"{ch['L']*1e9:.1f} nH, Q {ch['Q']:.0f}, stray {ch['C']*1e12:.2f} pF (lumped self-resonance about {srf/1e9:.2f} GHz)")
    lp, cp, _, _ = (float(v) for v in per_length(0.2e-3))
    th = 2 * math.pi * F0 * math.sqrt(ch["L"] * ch["C"])
    print(f"    as a line it is {math.degrees(th):.0f} degrees long at 915 MHz (Z {math.sqrt(ch['L']/ch['C']):.0f} ohm): "
          f"|Z| into it {abs(complex(np.asarray(1/shunt_line_to(loop(L_CHOKE_NH, 0.2e-3, cal_ch, F0), z_cap(100.0, F0, L_VIAS))))):.0f} ohm at 915 MHz")
    rows_a = report_net("A", "A", xa, cal_ch, NA)
    xa0, ok_a0 = optimise("A0", xa, LOA, HIA, cal_ch, fixed=(3,))
    print(f"\n2a. Structure A0: A with the maker's 0402 multilayer 33 nH chip choke (Q {CHIP_Q:.0f}, self-resonance {CHIP_SRF/1e9:.1f} GHz, assumed) "
          f"instead of the printed one; C_SH kept, traces re-optimised ({'conditions met' if ok_a0 else 'CONDITIONS NOT MET'})")
    rows_a0 = report_net("A0", "A0", xa0, cal_ch, NA)
    path_b = xb[2] + 1.0 + xb[3]
    path_a = 0.4 + 1.0 + xa[2] + 1.0 + xa[0]
    print(f"   RF path from the RF_OUT land to the gate bump: B {path_b:.1f} mm (trace, C_BLK, gate trace); A/A0 {path_a:.1f} mm (trace, block, 50 ohm line, block, series trace)")

    # ---------------- sensitivity (information, not constraints)
    print("\n3. Sensitivity at 915 MHz (information only; src/CLAUDE.md rule 4): loss to the gate resistance [dB] and |Gamma| at the GRF2013")
    print("   case                                  structure B            structure A")
    sens = {}
    for label, cs, rg in (("nominal", 1.0, 1.0), ("C_ISS at the datasheet maximum (x1.2)", 1.2, 1.0), ("C_ISS x0.9", 0.9, 1.0),
                          ("R_G -30 % (assumed spread)", 1.0, 0.7), ("R_G +30 % (assumed spread)", 1.0, 1.3)):
        out = []
        for netf, x, cal in (("B", xb, cal_b), ("A", xa, cal_ch)):
            gam, zin, eta, eta_gb, vg = (v[0] for v in evaluate(netf, x, cal, F0, cs, rg))
            out.append((-10 * math.log10(float(eta)), float(abs(gam))))
        sens[label] = out
        print(f"   {label:38s} {out[0][0]:.3f} dB, {out[0][1]:.3f}        {out[1][0]:.3f} dB, {out[1][1]:.3f}")
    print("   (with C_ISS x1.2 the drive power itself also rises: final_stage_drive.py gives 33.7 mW instead of 25.7 mW)")
    print("   B with C_ISS x1.2, C_BLK changed alone (bench trim; E24, everything else as designed): |Gamma| at 902 / 915 / 928 MHz")
    trim = {}
    for c in sorted({27.0, 30.0, 33.0, 36.0, 39.0, 47.0, float(xb[5])}):
        xt = xb.copy()
        xt[5] = c
        g3 = np.abs(evaluate("B", xt, cal_b, np.asarray(BAND), 1.2)[0])
        trim[c] = g3.tolist()
        print(f"     C_BLK {c:4.0f} pF: {g3[0]:.3f} / {g3[1]:.3f} / {g3[2]:.3f}")
    xb47, ok47 = optimise("B", np.r_[xb[:5], 47.0, 47.0, xb[7:]], LOB, HIB, cal_b, fixed=(5, 6))
    r47 = [(float(np.abs(v[0])), -10 * math.log10(float(v[3]))) for v in zip(*evaluate("B", xb47, cal_b, np.asarray(BAND)))]
    print(f"   B with C_BLK and C_BYP both 47 pF (the 47 pF part of BOM_verified.md), printed dimensions re-optimised: "
          f"{'conditions met' if ok47 else 'CONDITIONS NOT MET'}; |Gamma| " + " / ".join(f"{a:.3f}" for a, b in r47)
          + "; match loss " + " / ".join(f"{b:.3f}" for a, b in r47) + f" dB; L_D {xb47[0]:.2f} nH, w {xb47[1]:.3f} mm (model, not field-solved)")

    # ---------------- harmonics reaching the gate, relative to the fundamental, for equal available driver power
    print("\n4. Driver harmonics at the gate: gate voltage per unit available driver power, relative to 915 MHz")
    harm = {}
    for nm, netf, x, cal in (("B", "B", xb, cal_b), ("A", "A", xa, cal_ch)):
        def vgate(f):
            gam, zin, eta, eta_gb, vg = (v[0] for v in evaluate(netf, x, cal, f))
            return abs(complex(vg)) * abs(1 + complex(gam))           # V_gate for 1 V incident from 50 ohm
        h = [20 * math.log10(vgate(k * F0) / vgate(F0)) for k in (2, 3)]
        harm[nm] = h
        print(f"   {nm}: 2f {h[0]:+.1f} dB, 3f {h[1]:+.1f} dB")

    # ---------------- stability of the GRF2013 with the network as its load
    print("\n5. Stability of the GRF2013 (measured S-parameters at 3.3 V; 10 MHz-10 GHz) with the network as its load; the source (SAW) may be any passive load")
    stab = {}
    for nm, netf, x, cal in (("B", "B", xb, cal_b), ("A", "A", xa, cal_ch)):
        st, src = stability(netf, x, cal)
        stab[nm] = st
        for k, r in st.items():
            print(f"   {nm} {k:5s}: max |Gamma_in| {r['max_gin']:.3f} at {r['f_at']/1e6:.0f} MHz; mu of the part alone >= {r['min_mu']:.2f} "
                  f"(at {r['f_mu']/1e6:.0f} MHz); max |Gamma_L| {r['max_gl']:.3f}")
    stable_b = all(r["max_gin"] < 1.0 for r in stab["B"].values())
    print(f"   data: {src[:120]}...")

    # ---------------- layout of B
    v = dict(zip(NB, xb))
    mine, ld_pts, q = drawn_b(v, sol)
    bad = clearances(mine, theirs, ld_pts, v["wD_mm"])
    outline = unary_union([gg for n, (gg, net) in mine.items() if n not in OUTSIDE] + [DIE]).bounds
    allb = combined_box(mine, theirs)
    fits = allb[2] - allb[0] <= OUTLINE + 1e-6 and allb[3] - allb[1] <= OUTLINE + 1e-6
    ports, vias, edge = ports_b(mine, q)
    print(f"\n6. Layout of B (die at the origin, gate bump at ({-B45:.3f}, 0)): clearance check at {MIN} mm against {len(mine)} new shapes and "
          f"{len(theirs)} shapes of the stage-05 network: " + ("no violation" if not bad else "CLEARANCE VIOLATION: " + "; ".join(f"{a} -- {b} {d:.3f} mm" for a, b, d in bad)))
    print(f"   input stage (GRF2013, C_IN, R_EN, L_D, bypasses, C_BLK, R_BIAS, gate trace, die; not the feeds that leave it): "
          f"{outline[2]-outline[0]:.2f} x {outline[3]-outline[1]:.2f} mm, x {outline[0]:.2f} .. {outline[2]:.2f}, y {outline[1]:.2f} .. {outline[3]:.2f}")
    print(f"   both stages together (stage 05 as output_network_printed.stage_box counts it): {allb[2]-allb[0]:.2f} x {allb[3]-allb[1]:.2f} mm, "
          f"x {allb[0]:.2f} .. {allb[2]:.2f}, y {allb[1]:.2f} .. {allb[3]:.2f}: " + (f"inside {OUTLINE:.0f} x {OUTLINE:.0f} mm" if fits else f"OUTSIDE {OUTLINE:.0f} x {OUTLINE:.0f} mm")
          + f" (model {' x '.join(f'{float(q):.2f}' for q in outline_wh(jnp.asarray(xb), jnp.asarray(cal_b)))} mm)")
    print(f"   GRF2013 centre ({q['xu']:.3f}, {q['yu']:.3f}), turned 90 deg, RF_OUT land top edge {v['lo_mm']:.3f} mm below the C_BLK land; "
          f"C_IN centre x {q['xc']:.3f}, top y {q['yt']:.3f}; R_EN centre x {q['xen']:.3f}, top y {q['ye']:.3f}")
    print(f"   L_D from x {q['xs']:.3f} on the axis: left to x {q['xl']:.3f}, up to y {q['p']:.3f}, right to x {q['xe']:.3f}, lead up to the +3.3 V RF island "
          f"(x {q['xr']-0.65:.3f} .. {q['xr']:.3f}, y {q['yi']-0.2:.3f} .. {q['yi']+0.65:.3f}); bypass ground land top y {q['yi']+2.0:.3f}")
    print(f"   port sheets of a field model (ports_b): {', '.join(ports)}; {len(vias)} ground vias")
    draw(mine, theirs, paths05, js05, ld_pts, v, sol, q, allb, bad, "results/input_stage_layout.png")
    print("   picture: results/input_stage_layout.png")

    # ---------------- drive and driver power
    print("\n7. Drive at the GRF2013 output for +28.0 dBm at the antenna (typical part), and driver DC power")
    cases = drive_cases()
    print("   GRF2013 on 3.3 V: OP1dB 14.1 dBm at 20 mA, 17.9 dBm at 56 mA (measured), interpolated in dBm between them")
    drive = []
    print("   case                             gate needs   B: driver out   A: driver out   PRD (0.3 dB)   GRF2013 OP1dB at 3.3 V reached at")
    for label, r in cases:
        gg = gate_of(r)
        outs = []
        for netf, x, cal in (("B", xb, cal_b), ("A", xa, cal_ch)):
            gam, zin, eta, eta_gb, vg = (v[0] for v in evaluate(netf, x, cal, F0, gate=gg))
            outs.append((r["p_rg"] + r["p_ls"]) / float(eta))
        p_need = r["p_rg"] + r["p_ls"]
        drive.append((label, p_need, outs[0], outs[1], r["p_drive"], r))
        pb = 10 * math.log10(outs[0] * 1e3)
        print(f"   {label:32s} {p_need*1e3:5.1f} mW     {outs[0]*1e3:5.1f} mW {pb:5.2f} dBm  {outs[1]*1e3:5.1f} mW {10*math.log10(outs[1]*1e3):5.2f} dBm"
              f"   {r['p_drive']*1e3:5.1f} mW      B: {i_for(pb):4.1f} mA quiescent")
    m_des = op1(I_DRV_MA[0]) - 10 * math.log10(drive[0][2] * 1e3)
    m_hot = op1(I_DRV_MA[1]) - 10 * math.log10(drive[-1][2] * 1e3)
    print(f"   margin of B against OP1dB: {m_des:+.2f} dB at {I_DRV_MA[0]:.1f} mA (design point; OP1dB {float(op1(I_DRV_MA[0])):.2f} dBm), {m_hot:+.2f} dB at "
          f"{I_DRV_MA[1]:.0f} mA (hot, V_PA low; OP1dB {float(op1(I_DRV_MA[1])):.2f} dBm)")
    print("   (OP1dB is the 1 dB compression point, not saturation; the constant-envelope signal allows compression. Current under compression is not published.)")
    print(f"\n   Battery-to-RF efficiency (efficiency_budget.py: driver {I_DRV_MA[0]:.1f} mA from the +3.3 V rail, V_PA converter read from TI's curve):")
    print("   case                             drive       battery-to-RF at 3.0 / 3.7 / 4.2 V")
    eff = []
    for label, p_need, pb, pa, pprd, r in drive:
        row = []
        for tag, p in (("PRD 0.3 dB", pprd), ("B", pb), ("A", pa)):
            rr = dict(r, p_drive=p)
            e = [eb.system(rr, eb.ETA_VRM_READ[vc])[2] * 100 for vc in (3.0, 3.7, 4.2)]
            row.append((tag, p, e))
            print(f"   {label[:26]:26s} {tag:10s} {p*1e3:5.1f} mW     {e[0]:.2f} / {e[1]:.2f} / {e[2]:.2f} %")
        eff.append((label, row))

    # ---------------- verdict
    loss_b = max(r[4] for r in rows_b)
    print(f"\nInformation: B match loss {loss_b:.3f} dB over the band (drain_hb.py's drive figure assumes {LOSS_LIMIT_DB} dB)")
    conds = [("B meets |Gamma| <= %.2f over 902-928 MHz with E24 capacitors" % GAMMA_MAX, ok_b),
             ("GRF2013 stable with B as its load at 15-70 mA (|Gamma_in| < 1, 10 MHz-10 GHz)", stable_b),
             ("no clearance violation", not bad),
             (f"both stages inside {OUTLINE:.0f} x {OUTLINE:.0f} mm", fits),
             (f"drive margin at the design point ({I_DRV_MA[0]:.1f} mA) {m_des:+.2f} dB >= 0", m_des >= 0),
             (f"drive margin hot, V_PA low ({I_DRV_MA[1]:.0f} mA) {m_hot:+.2f} dB >= 0", m_hot >= 0)]
    print("\nConditions:")
    for t, ok in conds:
        print(f"   {'met    ' if ok else 'NOT MET'}  {t}")
    passed = all(ok for _, ok in conds)
    json.dump(dict(gate=GATE, B=dict(values=dict(zip(NB, map(float, xb))), field=sol, calibration=cal_b, band=[r[:2] + (str(r[2]),) + r[3:] for r in rows_b]),
                   A=dict(values=dict(zip(NA, map(float, xa))), choke=ch, band=[r[:2] + (str(r[2]),) + r[3:] for r in rows_a]),
                   A0=dict(values=dict(zip(NA, map(float, xa0))), band=[r[:2] + (str(r[2]),) + r[3:] for r in rows_a0]),
                   path_mm=dict(B=path_b, A=path_a), ciss_trim=trim, both_47pF=dict(ok=ok47, gamma_loss=r47),
                   sensitivity=sens, harmonics_db=harm, stability=stab, outline_mm=list(outline), with_stage05_mm=list(allb), ports={k: [[list(pg.exterior.coords), list(u)] for pg, u in val] for k, val in ports.items()}, vias_mm=vias, clearance_violations=bad,
                   drive=[dict(case=l, gate_mw=p * 1e3, b_mw=b * 1e3, a_mw=a * 1e3, prd_mw=q * 1e3) for l, p, b, a, q, _ in drive],
                   margin_db=dict(design_25mA=m_des, hot_40mA=m_hot), optimiser_s=LIMIT_S - BUDGET["left"], optimiser_calls=BUDGET["calls"], passed=passed),
              open("results/input_stage.json", "w"), indent=1, default=float)
    print(f"\nOptimiser time {LIMIT_S - BUDGET['left']:.1f} s in {BUDGET['calls']} calls; whole run {time.time()-T_START:.1f} s")
    print("\nRESULT: " + ("PASS" if passed else "FAIL: see the conditions above"))
    sys.exit(0 if passed else 2)
