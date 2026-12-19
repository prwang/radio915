"""Input stage of the EPC2038 final: the GRF2013 driver (stage 04) feeding the gate (stage 05), bias of both, one footprint.

Study in branch only (INPUT_STAGE.md). Structures compared (a topology choice: the one list scan rule 2 allows besides capacitors):

  A  "50 ohm interface" (PRD 05 section 4.1 as written): GRF2013 RF_OUT -> printed bias choke to +3.0 V RF (Guerrilla RF's 33 nH,
     drawn as a printed serpentine) -> 100 pF DC block (driver) -> 50 ohm line -> 100 pF DC block (stage 05) -> shunt C_SH ->
     printed series trace -> gate node (470 ohm from VG_FINAL) -> gate bump.
  B  "merged" (direct interstage match): GRF2013 RF_OUT -> node D. At node D a printed shunt loop L_D runs to the +3.0 V RF island,
     which is bypassed to ground by C_BYP: L_D is at once the driver's bias feed and the shunt arm of a high-pass L-section.
     Node D -> series DC block C_BLK -> short gate trace -> gate node (470 ohm from VG_FINAL) -> gate bump. The series arm of the
     L-section is the gate's own capacitance: no shunt capacitor, no series inductor, no 50 ohm line.
  A0 A with the maker's 0402 multilayer 33 nH chip choke in place of the printed one (PRD 04 as written), for the comparison only.
All present 50 ohm to the GRF2013 output: Guerrilla RF's gain, OP1dB and stability data are all measured into 50 ohm.

Gate load (from results/final_stage_drive.json, the design point of final_stage_drive.py): fundamental gate charge q1 = c_in x swing,
gate current w q1, R_eq = 2 (P_RG + P_LS) / (w q1)^2 (R_G plus the part reflected by the source inductance), in series with c_in.
The 470 ohm bias feed is part of the network here, so its loss is counted once, inside the network loss.

Model (JAX, double precision; gradients and Jacobians by automatic differentiation, no finite differences):
  traces    Hammerstad-Jensen L', C' (laminate 0.762 mm, Dk 2.65, tan d 0.003), conductor loss from Pucel's formula (meander_inductor.py)
            x 1.2 roughness, rising as sqrt(f); a lossy TEM line.
  loops     L_D (and the choke of A) as a uniform lossy line of length L / (kL L'(w)); kL, kR, kC calibrated on the field solution of the
            loop as drawn (meander_inductor.py), repeated until the inductance stops moving.
  parts     0402 C0G: ESL 0.45 nH, ESR 0.12 ohm at 1 GHz rising as sqrt(f); ground via pair 0.28 nH (the estimates of
            output_network_printed.py, not vendor data). 0402 resistor: ideal.
Optimiser: SLSQP from the start point below, narrow bounds, minimise the network loss averaged over 902/915/928 MHz with the reflection
at the GRF2013 output <= GAMMA_MAX at the three frequencies (nominal values, src/CLAUDE.md rule 4). Capacitors continuous first, then
fixed to E24 one at a time, nearest first, everything else re-optimised.

Start point B (derived 18 December 2026 in INPUT_STAGE.md section 3): closed-form L-section from 50 ohm to R_eq = 8.06 ohm with the gate's
-j19.8 ohm as the series arm: shunt X = 50/Q = 21.8 ohm (3.8 nH), series reactance -R_eq Q + 19.8 = +1.4 ohm, taken by a 0.55 mm gate trace
and a 68 pF block with its ESL; bypass 39 pF (series-resonant with ESL + vias at 915 MHz).
Start point A: PRD 05 section 4.1 (8.2 pF, 6.7 nH printed as an 11 mm, 0.3 mm trace).

Reports: loss, bandwidth, sensitivity to C_ISS (x1.2, datasheet maximum) and to R_G (+-30 %, assumed: no datasheet spread), stability of the
GRF2013 (its measured 3.3 V S-parameters, data/grf2013_spars_3v3.json) with each network as its load 10 MHz-10 GHz, harmonic transfer to the
gate, the layout of B beside the stage-05 network (clearance 6 mil, picture results/input_stage_layout.png), drive and driver DC power.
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

F0 = 915e6
BAND = jnp.array([902e6, 915e6, 928e6])
ER, H, TAND, C0 = ms.ER, ms.H, ms.TAND, ms.C0
ESL, ESR_1G, L_VIAS = 0.45e-9, 0.12, 0.28e-9
ROUGH = 1.2
R_BIAS = 470.0
Z_REF = 50.0
GAMMA_MAX = 0.10                 # reflection at the GRF2013 output against 50 ohm (return loss 20 dB): the load its data are taken into
LOSS_LIMIT_DB = 0.3              # IN_MATCH_LOSS_DB of final_stage_drive.py: what the drive figures of PRD 04/05 assume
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
    zg = g[0] + g[1] + 1 / (1j * w * g[2])
    yl = 1 / zg + 1 / R_BIAS
    vin = m[0, 0] + m[0, 1] * yl                # for 1 V at the gate node
    iin = m[1, 0] + m[1, 1] * yl
    zin = vin / iin
    p_in = 0.5 * jnp.real(vin * jnp.conj(iin))
    p_g = 0.5 * jnp.abs(1 / zg) ** 2 * (g[0] + g[1])
    p_b = 0.5 / R_BIAS
    return (zin - Z_REF) / (zin + Z_REF), zin, p_g / p_in, (p_g + p_b) / p_in, 1 / vin


# ---------------------------------------------------------------- the two networks
# B variables: L_D [nH], w_D [mm], l_o [mm] (RF_OUT pad -> node D), l_g [mm] (DC block -> gate bump), w_g [mm], C_BLK [pF], C_BYP [pF]
NB = ["LD_nH", "wD_mm", "lo_mm", "lg_mm", "wg_mm", "Cblk_pF", "Cbyp_pF"]
XB0 = [3.8, 0.30, 0.40, 0.55, 0.25, 68.0, 39.0]
LOB = [2.5, 0.20, 0.30, 0.549, 0.20, 22.0, 33.0]      # l_g >= 0.549 mm: DC block and 470 ohm clear of the die and the source pad (layout below)
HIB = [5.5, 0.40, 1.00, 1.50, 0.40, 100.0, 68.0]
W_O = 0.20e-3                                          # RF_OUT trace = height of the GRF2013 land (0.20 mm)
C_DEC_PF = 100e3                                       # 100 nF decoupling on the +3.0 V RF island, beside C_BYP
P_MAX = 2.8                                            # [mm] side of L_D at most: the loop stays inside the depth of the R_BIAS / VG_FINAL column
LEAD_C = 0.45                                          # [mm] cold lead of L_D from its left side to the +3.0 V RF island
Y_TOP = 0.75                                           # [mm] top edge of the cold lead below the RF axis (clear of the GRF2013 lands and C_IN)


def ld_side_mm(l_nh, w_mm, cal):
    """Side of the square part of L_D [mm] for inductance l_nh and width w_mm: the drawn path (ld_path) is 3 p - (Y_TOP + w/2) + LEAD_C long."""
    lp = per_length(w_mm * 1e-3)[0]
    length = l_nh * 1e-9 / (cal[0] * lp) * 1e3
    return (length + Y_TOP + w_mm / 2 - LEAD_C) / 3


def cold_end(c_pf, f):
    """+3.0 V RF island: C_BYP and the 100 nF in parallel, each with its ESL and ground vias."""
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
        return -jnp.mean(jnp.array([10 * jnp.log10(o[2]) for o in band(netf, x, cal)]))
    return fn


def cons_fn(netf):
    def fn(x, cal):
        c = [GAMMA_MAX ** 2 - jnp.abs(o[0]) ** 2 for o in band(netf, x, cal)]
        if netf is net_b:
            c.append((P_MAX - ld_side_mm(x[0], x[1], cal)) / P_MAX)
        return jnp.array(c)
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


def ld_path(p, w, xd=0.0):
    """Centre line [m] of L_D: from the RF axis at node D down the right side, across the bottom, up the left side to Y_TOP below the
    axis, then the cold lead left to the +3.0 V RF island. p = side of the square part [m]."""
    y_top = -(Y_TOP * 1e-3 + w / 2)
    return [(xd, 0.0), (xd, -p), (xd - p, -p), (xd - p, y_top), (xd - p - LEAD_C * 1e-3, y_top)]


def solve_ld(l_nh, w_mm):
    key = f"LD {l_nh:.4f} {w_mm:.4f} top {Y_TOP} lead {LEAD_C}"
    c = field_cache()
    if key in c:
        return c[key]
    w = w_mm * 1e-3
    r = mi.solve_size(lambda p: (ld_path(p, w), w), l_nh * 1e-9, 0.5e-3, 4e-3)
    if r is None:
        sys.exit(f"L_D of {l_nh:.2f} nH cannot be drawn with a {w_mm:.3f} mm trace")
    out = dict(p=float(r["p"]), L=float(r["L"]), R=float(r["R"]), Q=float(r["Q"]), C=float(r["C"]), length=float(r["length"]))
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


# ---------------------------------------------------------------- layout of B beside the stage-05 network (mm; die at the origin)
MIN = 0.1524
BODY_GAP = 0.20
B45 = 0.45 / math.sqrt(2)
DIE = Polygon([(0.636, 0), (0, 0.636), (-0.636, 0), (0, -0.636)])
X_RB = -1.115                      # centre of the 470 ohm: its body 0.165 mm clear of the -y source pad (x >= -0.7)


def build_b(v, side_mm):
    """Shapes of the input stage: name -> (polygon, net). Nets that may touch are listed in TOUCH."""
    s = {}
    x_cr = -B45 - v["lg_mm"]                       # right end of the DC block body
    x_cl = x_cr - 1.0
    s["gate trace"] = (box(x_cr - 0.05, -v["wg_mm"] / 2, -B45, v["wg_mm"] / 2), "G")
    s["C_BLK land G"] = (box(x_cr - 0.35, -0.3, x_cr + 0.05, 0.3), "G")
    s["C_BLK land D"] = (box(x_cl - 0.05, -0.3, x_cl + 0.35, 0.3), "D")
    s["C_BLK capacitor"] = (box(x_cl, -0.25, x_cr, 0.25), "C_BLK")
    s["R_BIAS land G"] = (unary_union([box(X_RB - 0.25, -0.95, X_RB + 0.25, -0.55), box(X_RB - 0.10, -0.6, X_RB + 0.10, 0.0)]), "G")
    s["R_BIAS resistor"] = (box(X_RB - 0.25, -1.75, X_RB + 0.25, -0.75), "R_BIAS")
    s["R_BIAS land VG"] = (box(X_RB - 0.25, -1.95, X_RB + 0.25, -1.55), "VG")
    xd = x_cl - 0.05 - MIN - v["wD_mm"] / 2        # L_D leaves the RF_OUT trace 6 mil before the C_BLK land (clear of the C_BLK body)
    xp4 = x_cl - 0.05 - v["lo_mm"]                  # outer edge of the RF_OUT land
    xp = xp4 - 0.95                                 # GRF2013 centre; its RF row on y = 0
    yp = 0.5
    s["RF_OUT trace"] = (box(xp4 - 0.05, -0.1, x_cl - 0.05 + 1e-3, 0.1), "D")
    s["U8 pin 4 RF_OUT"] = (box(xp + 0.55, yp - 0.6, xp + 0.95, yp - 0.4), "D")
    s["U8 pin 3 RF_IN"] = (box(xp - 0.95, yp - 0.6, xp - 0.55, yp - 0.4), "IN")
    s["U8 pin 1 VENABLE"] = (box(xp - 0.95, yp + 0.4, xp - 0.55, yp + 0.6), "EN")
    s["U8 paddle and pins 2, 5, 6"] = (unary_union([box(xp - 0.3, yp - 0.55, xp + 0.3, yp + 0.55),
                                                    box(xp - 0.95, yp - 0.1, xp - 0.55, yp + 0.1), box(xp + 0.55, yp - 0.1, xp + 0.95, yp + 0.1),
                                                    box(xp + 0.55, yp + 0.4, xp + 0.95, yp + 0.6),
                                                    box(xp - 0.55, yp - 0.05, xp - 0.3, yp + 0.05), box(xp + 0.3, yp - 0.05, xp + 0.55, yp + 0.05),
                                                    box(xp + 0.3, yp + 0.45, xp + 0.55, yp + 0.55)]), "GND")
    # input side: RF_IN -> 100 pF DC block (C_IN) -> from the SAW
    s["RF_IN trace"] = (box(xp - 1.35, -0.1, xp - 0.95 + 1e-3, 0.1), "IN")
    s["C_IN land U8"] = (box(xp - 1.75, -0.3, xp - 1.35, 0.3), "IN")
    s["C_IN capacitor"] = (box(xp - 2.35, -0.25, xp - 1.35, 0.25), "C_IN")
    s["C_IN land SAW"] = (box(xp - 2.65, -0.3, xp - 2.25, 0.3), "SAW")
    s["from SAW"] = (box(xp - 3.2, -0.25, xp - 2.6, 0.25), "SAW")
    # VENABLE resistor (series resistor from DRV_TRIM), placed left of pin 1, above C_IN
    s["R_EN land U8"] = (box(xp - 1.45, yp + 0.32, xp - 0.95 + 1e-3, yp + 0.92), "EN")
    s["R_EN resistor"] = (box(xp - 2.15, yp + 0.37, xp - 1.15, yp + 0.87), "R_EN")
    s["R_EN land TRIM"] = (box(xp - 2.45, yp + 0.32, xp - 1.85, yp + 0.92), "TRIM")
    # L_D and the +3.0 V RF island with its bypass capacitors
    pts = [(px * 1e3, py * 1e3) for px, py in ld_path(side_mm * 1e-3, v["wD_mm"] * 1e-3, xd * 1e-3)]
    pts[0] = (pts[0][0], -0.05)
    wd = v["wD_mm"]
    s["L_D"] = (unary_union([box(min(a[0], b[0]) - wd / 2, min(a[1], b[1]) - wd / 2, max(a[0], b[0]) + wd / 2, max(a[1], b[1]) + wd / 2)
                             for a, b in zip(pts[:-1], pts[1:])]), "LD")
    xr, yi = pts[-1][0] + 0.05, pts[-1][1]          # right edge of the island = end of the cold lead
    s["VDD island"] = (box(xr - 0.65, yi - 0.65, xr, yi + 0.20), "VDD")
    s["C_BYP capacitor"] = (box(xr - 0.60, yi - 1.40, xr - 0.10, yi - 0.40), "C_BYP")
    s["+3.0 V RF feed"] = (box(xr - 2.10, yi - 0.10, xr - 0.60, yi + 0.10), "VDD")
    s["C_DEC land VDD"] = (box(xr - 1.55, yi - 0.65, xr - 0.95, yi + 0.05), "VDD")
    s["C_DEC capacitor"] = (box(xr - 1.50, yi - 1.40, xr - 1.00, yi - 0.40), "C_DEC")
    s["bypass ground land"] = (box(xr - 1.80, yi - 2.00, xr - 0.10, yi - 1.10), "GND")
    s["VG_FINAL feed"] = (box(X_RB - 0.10, -2.6, X_RB + 0.10, -1.9), "VG")
    return s, pts


OUTSIDE = ("from SAW", "+3.0 V RF feed", "VG_FINAL feed")      # feeds that leave the footprint: not counted in its outline
TOUCH = {frozenset(p) for p in [("D", "C_BLK"), ("G", "C_BLK"), ("G", "R_BIAS"), ("VG", "R_BIAS"), ("D", "LD"), ("VDD", "LD"),
                                 ("VDD", "C_BYP"), ("GND", "C_BYP"), ("VDD", "C_DEC"), ("GND", "C_DEC"), ("IN", "C_IN"), ("SAW", "C_IN"),
                                 ("EN", "R_EN"), ("TRIM", "R_EN"), ("D", "GND_BODY"), ("IN", "GND_BODY")]}


def existing_stage05():
    """Shapes of the stage-05 output network as drawn (output_network_printed.drawn), without its gate trace (replaced here)."""
    import output_network_printed as onp
    js = json.load(open("results/output_network_printed.json"))
    side = {k: js["inductors"][k]["side_mm"] for k in ("LF", "L2", "L3")}
    folded = {k: js["inductors"][k]["folded"] for k in ("LF", "L2", "L3")}
    _, (s, touch, paths) = onp.drawn(js["values"], side, folded)
    out = {}
    for n, g in s.items():
        if n == "gate trace":
            continue
        net = "GND" if ("source" in n or "ground land" in n) else "S05:" + n
        out["stage 05 " + n] = (g, net)
    return out


def clearances(mine, theirs, ld_pts, wd):
    shapes = dict(mine, **theirs)
    names = list(shapes)
    bad = []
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


def draw(mine, theirs, ld_pts, v, sol, outline, bad, fname):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as P, Rectangle, Circle
    fig, ax = plt.subplots(figsize=(13, 9.5))
    def col(n, net):
        if n.startswith("stage 05"):
            return "#d9d9d9" if net == "GND" else "#eadcc8"
        if "capacitor" in n or "resistor" in n:
            return "#3b6ea5" if "capacitor" in n else "#4a4a4a"
        if net == "GND":
            return "#8a8a8a"
        if net == "LD":
            return "#b03a3a"
        if net in ("VDD", "VG", "TRIM", "EN"):
            return "#e7c9a0"
        return "#c9853a"
    for n, (g, net) in list(theirs.items()) + list(mine.items()):
        for poly in (g.geoms if hasattr(g, "geoms") else [g]):
            ax.add_patch(P(np.array(poly.exterior.coords), fc=col(n, net), ec="k", lw=0.4, zorder=3 if ("capacitor" in n or "resistor" in n) else 2,
                           alpha=0.55 if n.startswith("stage 05") else 1.0))
    ax.add_patch(P(np.array(DIE.exterior.coords), fc="#f2f2f2", ec="k", lw=0.6, alpha=0.9, zorder=4))
    for bx, by in ((-B45, 0), (B45, 0), (0, B45), (0, -B45)):
        ax.add_patch(Circle((bx, by), 0.1, fc="#bbb", ec="k", lw=0.4, zorder=5))
    xp = mine["U8 pin 4 RF_OUT"][0].bounds[0] - 0.55
    ax.add_patch(Rectangle((xp - 0.75, -0.25), 1.5, 1.5, fc="none", ec="k", ls="--", lw=0.8, zorder=6))
    for dy in (0.15, 0.5, 0.85):
        ax.add_patch(Circle((xp, dy), 0.1, fc="w", ec="k", lw=0.8, zorder=6))
    gb = mine["bypass ground land"][0].bounds
    for dx in (0.35, 0.85, 1.35):
        ax.add_patch(Circle((gb[0] + dx, (gb[1] + gb[3]) / 2 - 0.1), 0.2, fc="w", ec="k", lw=0.8, zorder=6))
    ax.plot(*zip(*ld_pts), color="w", lw=0.6, zorder=6)
    T = lambda xx, yy, t, **k: ax.text(xx, yy, t, zorder=8, **dict(dict(fontsize=8), **k))
    T(xp, 1.35, "U8 GRF2013\nDFN-6 1.5 x 1.5", ha="center", va="bottom")
    cb = mine["C_BLK capacitor"][0].bounds
    T((cb[0] + cb[2]) / 2, 0.35, f"C_BLK {v['Cblk_pF']:g} pF", ha="center", va="bottom")
    lb = mine["L_D"][0].bounds
    T((lb[0] + lb[2]) / 2, lb[1] + 0.35, f"L_D {sol['L']*1e9:.2f} nH, Q {sol['Q']:.0f}\ntrace {v['wD_mm']:.3f} mm, {lb[2]-lb[0]:.2f} x {lb[3]-lb[1]:.2f} mm",
      ha="center", va="bottom", color="#7a1f1f")
    c = mine["C_BYP capacitor"][0].bounds
    T(c[2] + 0.08, (c[1] + c[3]) / 2, f"C_BYP\n{v['Cbyp_pF']:g} pF", va="center")
    c = mine["C_DEC capacitor"][0].bounds
    T(c[0] - 0.08, (c[1] + c[3]) / 2, "C_DEC\n100 nF", va="center", ha="right")
    c = mine["R_BIAS resistor"][0].bounds
    T(c[2] + 0.08, (c[1] + c[3]) / 2, "R_BIAS\n470 ohm", va="center")
    T(X_RB + 0.15, -2.55, "VG_FINAL", va="bottom")
    c = mine["R_EN resistor"][0].bounds
    T(c[0] - 0.08, (c[1] + c[3]) / 2, "R_EN\n(VENABLE)", va="center", ha="right")
    T(c[0], c[3] + 0.15, "DRV_TRIM", va="bottom")
    c = mine["C_IN capacitor"][0].bounds
    T((c[0] + c[2]) / 2, 0.35, "C_IN 100 pF", ha="center", va="bottom")
    T(mine["from SAW"][0].bounds[0] - 0.08, 0.0, "from SAW\n(RP_04_SAW_OUT)", va="center", ha="right")
    vi = mine["+3.0 V RF feed"][0].bounds
    T(vi[0], vi[3] + 0.1, "+3.0 V RF", va="bottom")
    T(-0.2, 0.75, "Q5 EPC2038\n(45 deg)", ha="center", va="bottom", fontsize=7.5)
    T(-0.62, 0.05, "G", fontsize=7, ha="center")
    ox = outline
    ax.add_patch(Rectangle((ox[0], ox[1]), ox[2] - ox[0], ox[3] - ox[1], fc="none", ec="#2a7", ls=":", lw=1.3, zorder=7))
    T(ox[0], ox[1] - 0.15, f"input stage outline {ox[2]-ox[0]:.2f} x {ox[3]-ox[1]:.2f} mm: x {ox[0]:.2f} .. {ox[2]:.2f}, y {ox[1]:.2f} .. {ox[3]:.2f} (green, dotted)",
      va="top", color="#176", fontsize=9)
    for i, (a, b, d) in enumerate(bad):
        T(ox[0], ox[3] + 0.4 + 0.3 * i, f"CLEARANCE: {a} to {b}: {d:.3f} mm", color="r")
    ax.set_title("Input stage (merged match, structure B): GRF2013 -> printed L_D to +3.0 V RF (red) -> C_BLK -> gate of the EPC2038. Top view, mm.\n"
                 "Brown = RF copper, grey = ground with vias, blue = 0402 C0G, black = 0402 resistors, light = DC feeds; faded = stage-05 output network.",
                 fontsize=9.5)
    ax.set_xlim(ox[0] - 1.8, 3.0)
    ax.set_ylim(min(ox[1], -4.8) - 0.6, max(ox[3], 3.0) + 0.6 + 0.3 * len(bad))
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
    print(f"Conditions: |Gamma| <= {GAMMA_MAX} against 50 ohm at the GRF2013 output at 902/915/928 MHz; match loss <= {LOSS_LIMIT_DB} dB (the drive figures assume it)")

    # ---------------- structure B
    t0 = time.time()

    def converge(x, cal, fixed=()):
        """Optimise, draw and field-solve L_D, recalibrate; again from the last values until the calibration moves < 0.5 %."""
        for it in range(5):
            x, ok = optimise("B", x, LOB, HIB, cal, fixed=fixed)
            sol = solve_ld(round(float(x[0]), 4), round(float(x[1]), 4))
            new = cal_of(sol, round(float(x[1]), 4) * 1e-3)
            moved = max(abs(a / b - 1) for a, b in zip(new, cal))
            cal = new
            if moved < 0.005:
                break
        x, ok = optimise("B", x, LOB, HIB, cal, fixed=fixed)
        return x, ok, cal, sol, it + 1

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
          f"side {sol['p']*1e3:.2f} mm")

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
    for c in (27.0, 30.0, 33.0, 36.0, 39.0, 47.0, 62.0):
        xt = xb.copy()
        xt[5] = c
        g3 = np.abs(evaluate("B", xt, cal_b, np.asarray(BAND), 1.2)[0])
        trim[c] = g3.tolist()
        print(f"     C_BLK {c:4.0f} pF: {g3[0]:.3f} / {g3[1]:.3f} / {g3[2]:.3f}")
    xb47, ok47 = optimise("B", np.r_[xb[:5], 47.0, 47.0], LOB, HIB, cal_b, fixed=(5, 6))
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
    mine, ld_pts = build_b(v, sol["p"] * 1e3)
    theirs = existing_stage05()
    bad = clearances(mine, theirs, ld_pts, v["wD_mm"])
    cu = unary_union([gg for n, (gg, net) in mine.items() if n not in OUTSIDE] + [DIE])
    outline = cu.bounds
    print(f"\n6. Layout of B (die at the origin, gate bump at ({-B45:.3f}, 0)): clearance check at {MIN} mm against {len(mine)} new shapes and "
          f"{len(theirs)} shapes of the stage-05 network: " + ("no violation" if not bad else "CLEARANCE VIOLATION: " + "; ".join(f"{a} -- {b} {d:.3f} mm" for a, b, d in bad)))
    print(f"   input stage outline (GRF2013, its input DC block and VENABLE resistor, L_D, bypasses, C_BLK, R_BIAS, gate trace, die): "
          f"{outline[2]-outline[0]:.2f} x {outline[3]-outline[1]:.2f} mm, x {outline[0]:.2f} .. {outline[2]:.2f}, y {outline[1]:.2f} .. {outline[3]:.2f}")
    s05 = unary_union([gg for gg, net in theirs.values()]).bounds
    allb = (min(outline[0], s05[0]), min(outline[1], s05[1]), max(outline[2], s05[2]), max(outline[3], s05[3]))
    print(f"   with the stage-05 output network: {allb[2]-allb[0]:.2f} x {allb[3]-allb[1]:.2f} mm, x {allb[0]:.2f} .. {allb[2]:.2f}, y {allb[1]:.2f} .. {allb[3]:.2f}")
    xp = mine["U8 pin 4 RF_OUT"][0].bounds[0] - 0.55
    print(f"   GRF2013 centre ({xp:.2f}, 0.50); RF_OUT land edge to the gate bump {(-B45) - (xp + 0.95):.2f} mm")
    draw(mine, theirs, ld_pts, v, sol, outline, bad, "results/input_stage_layout.png")
    print("   picture: results/input_stage_layout.png")

    # ---------------- drive and driver power
    print("\n7. Drive at the GRF2013 output for +28.0 dBm at the antenna (typical part), and driver DC power")
    import efficiency_budget as eb
    cases = [("design point 8.28 V, 25 C", DRV["reference"])]
    for c in DRV["cases"]:
        if c.get("case") == "typical part" and c.get("p_ant_dbm") == 28.0 and c.get("t_board") == 60.0:
            cases.append((f"board 60 C, V_PA {c['v_pa']:.2f} V", c))
    # GRF2013 output capability, Guerrilla RF tune notes (into 50 ohm): OP1dB 14.1 dBm at 3.3 V / 20 mA (941 MHz), 17.9 dBm at 3.3 V / 56 mA
    # (1000 MHz); 22.2-22.5 dBm at 5 V for 63, 85 and 90 mA alike (400-1000 MHz and 700-900 MHz tunes, standard tune): at 5 V the
    # compression point does not follow the current, so it is set by the voltage swing. ESTIMATE for 3.0 V: the 56 mA point is taken as
    # voltage-limited, P ~ (V_DD - V_k)^2; V_k = 0.72 V makes 22.3 dBm at 5 V and 17.9 dBm at 3.3 V consistent, and gives -1.07 dB at
    # 3.0 V. The 20 mA point (1.6 V peak into 50 ohm, 2.6 V of headroom) is taken as current-limited and kept. Interpolated linearly in
    # dBm against the quiescent current between the two. Not data at 3.0 V.
    V_K = (5.0 - 3.3 * 10 ** ((22.3 - 17.9) / 20)) / (1 - 10 ** ((22.3 - 17.9) / 20))
    P56 = 17.9 + 20 * math.log10((3.0 - V_K) / (3.3 - V_K))
    op1 = lambda i_ma: 14.1 + (i_ma - 20.0) * (P56 - 14.1) / (56.0 - 20.0)
    i_for = lambda p_dbm: 20.0 + (p_dbm - 14.1) * (56.0 - 20.0) / (P56 - 14.1)
    print(f"   GRF2013 OP1dB at 3.0 V (estimate): knee {V_K:.2f} V from the 5 V and 3.3 V points; 56 mA point {P56:.2f} dBm (3.3 V: 17.9 dBm); 20 mA point 14.1 dBm")
    drive = []
    print("   case                             gate needs   B: driver out   A: driver out   PRD (0.3 dB)   GRF2013 OP1dB at 3.0 V (estimate) reached at")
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
    m_des = op1(25.0) - 10 * math.log10(drive[0][2] * 1e3)
    m_hot = op1(40.0) - 10 * math.log10(drive[-1][2] * 1e3)
    print(f"   margin of B against OP1dB: {m_des:+.2f} dB at 25 mA (design point; OP1dB {op1(25):.1f} dBm), {m_hot:+.2f} dB at 40 mA (hot, V_PA low; OP1dB {op1(40):.1f} dBm)")
    print("   (OP1dB is the 1 dB compression point, not saturation; the constant-envelope signal allows compression. Current under compression is not published.)")
    print("\n   Driver DC power and battery-to-RF efficiency (efficiency_budget.py model: driver 34 % assumed, buck 90 %, VRM read from TI's curve):")
    print("   case                             drive       driver DC     battery-to-RF at 3.0 / 3.7 / 4.2 V")
    eff = []
    for label, p_need, pb, pa, pprd, r in drive:
        row = []
        for tag, p in (("PRD 0.3 dB", pprd), ("B", pb), ("A", pa)):
            rr = dict(r, p_drive=p)
            e = [eb.system(rr, eb.ETA_VRM_READ[vc])[2] * 100 for vc in (3.0, 3.7, 4.2)]
            row.append((tag, p, eb.driver_mw(p * 1e3), e))
            print(f"   {label[:26]:26s} {tag:10s} {p*1e3:5.1f} mW  {eb.driver_mw(p*1e3):5.1f} mW     {e[0]:.2f} / {e[1]:.2f} / {e[2]:.2f} %")
        eff.append((label, row))

    # ---------------- verdict
    loss_b = max(r[4] for r in rows_b)
    conds = [("B meets |Gamma| <= %.2f over 902-928 MHz with E24 capacitors" % GAMMA_MAX, ok_b),
             (f"B match loss {loss_b:.3f} dB <= {LOSS_LIMIT_DB} dB over the band", loss_b <= LOSS_LIMIT_DB),
             ("GRF2013 stable with B as its load at 15-70 mA (|Gamma_in| < 1, 10 MHz-10 GHz)", stable_b),
             ("no clearance violation", not bad),
             (f"drive margin at the design point (25 mA) {m_des:+.2f} dB >= 0", m_des >= 0),
             (f"drive margin hot, V_PA low (40 mA) {m_hot:+.2f} dB >= 0", m_hot >= 0)]
    print("\nConditions:")
    for t, ok in conds:
        print(f"   {'met    ' if ok else 'NOT MET'}  {t}")
    passed = all(ok for _, ok in conds)
    json.dump(dict(gate=GATE, B=dict(values=dict(zip(NB, map(float, xb))), field=sol, calibration=cal_b, band=[r[:2] + (str(r[2]),) + r[3:] for r in rows_b]),
                   A=dict(values=dict(zip(NA, map(float, xa))), choke=ch, band=[r[:2] + (str(r[2]),) + r[3:] for r in rows_a]),
                   A0=dict(values=dict(zip(NA, map(float, xa0))), band=[r[:2] + (str(r[2]),) + r[3:] for r in rows_a0]),
                   path_mm=dict(B=path_b, A=path_a), ciss_trim=trim, both_47pF=dict(ok=ok47, gamma_loss=r47),
                   sensitivity=sens, harmonics_db=harm, stability=stab, outline_mm=list(outline), with_stage05_mm=list(allb), clearance_violations=bad,
                   drive=[dict(case=l, gate_mw=p * 1e3, b_mw=b * 1e3, a_mw=a * 1e3, prd_mw=q * 1e3) for l, p, b, a, q, _ in drive],
                   margin_db=dict(design_25mA=m_des, hot_40mA=m_hot), optimiser_s=LIMIT_S - BUDGET["left"], optimiser_calls=BUDGET["calls"], passed=passed),
              open("results/input_stage.json", "w"), indent=1, default=float)
    print(f"\nOptimiser time {LIMIT_S - BUDGET['left']:.1f} s in {BUDGET['calls']} calls; whole run {time.time()-T_START:.1f} s")
    print("\nRESULT: " + ("PASS" if passed else "FAIL: see the conditions above"))
    sys.exit(0 if passed else 2)
