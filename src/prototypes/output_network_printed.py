"""Class F output network for the EPC2038 final with every inductor printed on layer 1 (PRD 05 section 4.3).

User requirements (13 December 2026): no wound or chip inductor; the stage inside 12 mm x 12 mm; the harmonic limits met by the
network itself, not by a part's self-resonance; two layers, ground on layer 2 solid; 6 mil process limits; every printed
dimension is a continuous optimisation variable with gradients from automatic differentiation; list scanning only for
the capacitor values; all optimiser calls of a run together take at most 45 s.

Topology, from the drain pad to the 50 ohm line:
  CH   capacitor to ground through a tuning trace: series-resonant at 2f (the 2f short), resonates C_OUT at 3f
  LF   printed loop from the pad to the bypassed V_PA island: DC feed and shunt inductance
  T1   series trace
  C2   capacitor to ground at node A through a tuning trace
  L2   printed loop in series
  CB   series DC-block capacitor
  C3   capacitor to ground at node B through a tuning trace
  L3   printed loop in series
  C4   capacitor to ground at node C through a tuning trace
Rules: no inductors in parallel, capacitors in standard values, every inductor printed.

Variables (17). Continuous, printed: the five tuning-trace and T1 lengths, the T1 width, and for each of the three loops its
inductance and its trace width (12 in all). Discrete, bought: five capacitors; they are continuous until each is fixed at
a standard value, one at a time, with everything else re-optimised (the only list scan). The standard values offered
are the eight whose part has been verified in stock by a live page; a new value needs that check first.

Model (JAX, double precision; gradients and Jacobians by automatic differentiation, no finite differences):
  capacitors   series ESL 0.45 nH, ESR 0.12 ohm at 1 GHz rising as sqrt(f); vias 0.28 nH; tuning traces 0.4 mm wide
  traces       Hammerstad-Jensen impedance and effective permittivity, conductor and dielectric loss as in microstrip.py
  loops        a uniform lossy line: length l = L / (kL L'(w)), series resistance kR x 1.2 (roughness) x R'(w) l at 915 MHz
               rising as sqrt(f), stray capacitance kC C'(w) l spread along it with the laminate's loss tangent.
               L'(w), C'(w): Hammerstad-Jensen with the thickness correction; R'(w): Pucel's formula. kL, kR, kC and the
               lead length are calibrated on the field solution of the loop as drawn (meander_inductor.py), so the model
               equals the field solution at the calibration point and follows the line formulas around it.
               There is no capacitor across any inductor: no trap, the rejection comes from the ladder and the branches.
  outline      the width and height of the stage as functions of the same variables (the placement rules of build()).
Layout (build): the chain on the +x axis from the drain, LF above it with the V_PA island at its foot; the V_PA feed rises beside LF to its top
(vpa_feed), so that the -x side of the die is left to the input stage (input_stage.py). ports() gives the port sheets, the via centres and the
board edge of the 50 ohm line (+x) for a field model.
Conditions: reflection at the die <= 0.03 against R_L; |Z(2f)| <= 0.1 R_L; |Z(3f)| >= 5 R_L; harmonics at the load
<= -70 dBc (2f..6f) and -55 dBc (7f) with the stray capacitance at 0.8, 1.0 and 1.2 times its value; stage <= 12 x 12 mm;
each loop at least 3 trace widths + 0.7 mm on a side, so that it has an opening.

The mask is a design goal at nominal values (src/CLAUDE.md rule 4). The unit-to-unit spread is computed and reported at the
end as information for the first samples; it is not a constraint. The stray-capacitance cases are kept because the owner
asked that the harmonics do not depend on an inductor's self-resonance.

Start point: found on 13 December 2026 (a one-off wide search, then two local refinements as the model was completed),
frozen below; the program only refines it locally inside narrow bounds (SLSQP with exact gradients). If it cannot hold the conditions it stops and says so.
Loop: optimise -> E24 capacitors -> draw the loops and solve their fields -> recalibrate -> optimise again from the last
values, until the calibration stops moving.

Run: timeout 45 python3 output_network_printed.py        (src/CLAUDE.md: 45 s hard limit for the whole run)
"""
import json
import math
import os
import sys
import time
import numpy as np
import jax
import jax.numpy as jnp
from scipy.optimize import minimize, brentq
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
import meander_inductor as mi
import microstrip as ms
from epc2038_sizing import R_L, C_OUT, L_PKG, LOSS_DB

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "")
jax.config.update("jax_enable_x64", True)
jax.config.update("jax_compilation_cache_dir", "results/.jax_cache")      # compiled model kept on disk: later runs start in seconds (src/CLAUDE.md rule 1)
F0 = 915e6
ER, H, TAND, SIGMA, C0, T_CU = ms.ER, ms.H, ms.TAND, ms.SIGMA, ms.C0, 35e-6
# Component models (our estimates, not vendor data, until task 05-EM-1 gives them; Murata's data is in data/murata_gjm1555.json): 0402 C0G capacitor ESL and ESR at 1 GHz (ESR rises as sqrt(f)),
# inductance of a pair of ground vias, inductance of the V_PA bypass path, width of the tuning traces.
ESL, ESR_1G, L_VIAS, L_COLD, STUB_W = 0.45e-9, 0.12, 0.28e-9, 0.40e-9, 0.4e-3
# The mask at the load at nominal values (PRD 05 criterion 05-7, the owner's), held on the 902, 915 and 928 MHz channels:
# (harmonic k, harmonic current over the fundamental, limit in dBc). Currents: half-sine drain current (I2 0.424, I4 0.085, I6 0.036 of I1);
# odd harmonics 0.1 I1 assumed. 3f, 4f, 5f and part of 6f fall in FCC restricted bands (47 CFR 15.205): -41 dBm EIRP is -69 dBc at +28 dBm,
# -70 dBc with 1 dB for antenna gain. 2f (1804-1856 MHz) and 7f do not: 15.247(d) asks for 20 dB under the strongest 100 kHz of the band,
# 30 dB when the output power is measured as an average; the owner holds 2f at -40 dBc (19 December 2026), 10 dB inside the 30 dB case.
LIMITS = [(2, 0.424, -40.0), (3, 0.1, -70.0), (4, 0.085, -70.0), (5, 0.1, -70.0), (6, 0.036, -70.0), (7, 0.1, -55.0)]
MASK = {k: lim for k, r, lim in LIMITS}
G_DESIGN, Z2_MAX, Z3_DESIGN = 0.03, 0.1, 5.0                      # reflection at the die against R_L; |Z(2f)| / R_L at most; |Z(3f)| / R_L at least
# Layout constants [mm]
MIN = 0.1524                                                      # process minimum width and gap (6 mil)
CH_X, VIA_Y, VIA_Y2 = 0.97, 0.90, 1.40                               # CH branch on the drain pad; rows of source vias (the second on the -y side, where CH returns)
DIE = Polygon([(0.636, 0), (0, 0.636), (-0.636, 0), (0, -0.636)]); BODY_GAP = 0.20      # body of the 0.9 mm die rotated by 45 degrees; least gap from it to a capacitor
T_GAP = 0.30                                                      # clear gap between the two terminals of a loop
HF = 0.94                                                         # 915 MHz inductance over the uniform-current estimate (meander_inductor.py)
B = 0.45 / math.sqrt(2)                                           # bump offset of the die rotated by 45 degrees
T1_DEPTH, T1_DEPTH_MIN, T1_FAN = 0.9, 0.65, 0.15                   # T1 is a hairpin on -y: its design length sets node A (x_a), its field trim changes only the depth (at least T1_DEPTH_MIN), so a change of T1 moves no other part; legs T1_FAN clear of the drain pad and node A
CAP, OVL = 1.0, 0.3                                               # 0402 body length; overlap of each capacitor end on copper
for _a in sys.argv[1:]:                                           # optional: "2f=-70" sets the limit of one harmonic [dBc]
    if _a[1:3] == "f=":
        LIMITS = [(k, r, float(_a[3:]) if k == int(_a[0]) else lim) for k, r, lim in LIMITS]
C_SCALES = (0.8, 1.0, 1.2)
ROUGH = 1.2
SLOT, FOLD = 0.40, False                                        # plain open loops: folding adds stray capacitance per nH
LIMIT_S = 45.0                                                  # wall-clock limit of ALL optimiser calls of a run together (user rule)
BUDGET = {"left": LIMIT_S, "calls": 0}
DESIGN_MARGIN_DB = 1.0                                          # harmonic margin asked before the capacitors are rounded
OUTLINE, OUTLINE_DESIGN = 12.0, 11.9                           # requirement, and the value the optimiser is held to (0.1 mm for the model's error)

NAMES = ["CH_pF", "lH_mm", "l1_mm", "C2_pF", "l2_mm", "C3_pF", "l3_mm", "CB_pF", "LF_nH", "L2_nH", "L3_nH", "C4_pF", "l4_mm", "wF_mm", "w2_mm", "w3_mm", "w1_mm"]
X0 = [3.0, 3.22, 4.6, 1.8, 0.48, 2.2, 1.16, 47.0, 4.56, 4.12, 5.57, 2.2, 4.86, 0.58, 0.21, 0.24, 0.51]
LO = [2.7, 0.3, 4.4, 1.5, 0.3, 1.20, 0.3, 12.0, 2.0, 2.0, 3.0, 1.8, 0.3, 0.20, 0.20, 0.20, 0.30]      # tuning traces from 0.3 mm (PRD 05 section 4.6); loop traces from 0.20 mm: the 6 mil process limit is kept as a reserve
HI = [5.1, 3.5, 6.5, 3.3, 2.5, 2.70, 2.5, 47.0, 6.0, 6.0, 6.5, 4.7, 5.5, 1.00, 0.60, 0.60, 0.55]
HEIGHT = {"LF": "hF_mm", "L2": "h2_mm", "L3": "h3_mm"}           # height of each loop away from the axis, as a change against its side
CAPS, CB_I = [0, 3, 5, 11], 7
PRINTED = [1, 2, 4, 6, 8, 9, 10, 12, 13, 14, 15, 16]            # every printed dimension: continuous
WIDTH = {"LF": X0[13], "L2": X0[14], "L3": X0[15]}
E24S = [1.2, 1.5, 1.8, 2.2, 2.4, 2.7, 3.0, 3.3, 3.9, 4.3, 4.7, 5.1, 47.0]    # E24 values with Murata's measured data whose part is in stock on a live page (00_system/BOM_verified.md)
CHANNELS = (F0, 902e6, 928e6)                                       # the harmonics are judged on the middle and both edge channels of the band
F_ALL = jnp.array([fc * k for fc in CHANNELS for k in range(1, 8)])
TOL0 = jnp.array([1.0] * 10 + [0.0] * 5 + [1.0, 0.0])            # CH C2 C3 CB C4 | LF L2 L3 | ESL | stray | dlH dl1 dl2 dl3 dl4 [m] | C_OUT factor | die inductance offset [H]
# Field calibration (src/em/stage05/ngsolve/calibrate.py): what the 3D field solution of the drawn stage has and the line model does not. Added inductance of
# each capacitor branch and of T1 [nH], factors on the loop inductances, on the stray capacitance and on all losses; the drain inductance is L_BOARD.
FIELD = {"v": jnp.array([json.load(open(DATA + "stage05_field_calibration.json"))[k] for k in ("CH_nh", "C2_nh", "C3_nh", "C4_nh", "T1_nh", "kLF", "kL2", "kL3", "k_stray", "k_loss")])}
KL0 = jnp.ones(9)                                               # loss switches: CH LF T1 C2 L2 CB C3 L3 C4


# ---------------------------------------------------------------- model (JAX)
def hj(w):
    u = w / H
    a = 1 + jnp.log((u**4 + (u / 52) ** 2) / (u**4 + 0.432)) / 49 + jnp.log(1 + (u / 18.1) ** 3) / 18.7
    b = 0.564 * ((ER - 0.9) / (ER + 3)) ** 0.053
    ee = (ER + 1) / 2 + (ER - 1) / 2 * (1 + 10 / u) ** (-a * b)
    fu = 6 + (2 * jnp.pi - 6) * jnp.exp(-((30.666 / u) ** 0.7528))
    return 60 * jnp.log(fu / u + jnp.sqrt(1 + (2 / u) ** 2)) / jnp.sqrt(ee), ee


def per_length(w):
    """L' [H/m], C' [F/m], R' at 915 MHz [ohm/m] of a microstrip of width w [m] (thickness-corrected L', Pucel's R')."""
    we = w + T_CU / jnp.pi * (jnp.log(2 * H / T_CU) + 1)
    z0e, eee = hj(we)
    z0, ee = hj(w)
    rs = jnp.sqrt(jnp.pi * F0 * 4e-7 * jnp.pi / SIGMA)
    r = rs / (jnp.pi * H) * (1 - (we / (4 * H)) ** 2) * (1 + H / we + H / (jnp.pi * we) * (jnp.log(2 * H / T_CU) - T_CU / H))
    return z0e * jnp.sqrt(eee) / C0, jnp.sqrt(ee) / (C0 * z0), r


def cas(m, n):
    return (m[0] * n[0] + m[1] * n[2], m[0] * n[1] + m[1] * n[3], m[2] * n[0] + m[3] * n[2], m[2] * n[1] + m[3] * n[3])


def tline(w, length, f, k_loss):
    z0, ee = hj(w)
    a_d = 27.3 * ER * (ee - 1) * TAND / (jnp.sqrt(ee) * (ER - 1) * (C0 / f))
    a_c = 8.686 * jnp.sqrt(jnp.pi * f * 4e-7 * jnp.pi / SIGMA) / (z0 * w)
    g = (k_loss * (a_d + a_c) / 8.686 + 1j * 2 * jnp.pi * f * jnp.sqrt(ee) / C0) * length
    return jnp.cosh(g), z0 * jnp.sinh(g), jnp.sinh(g) / z0, jnp.cosh(g)


def branch_y(c_pf, l_mm, dl, f, k_loss, esl, damp):
    """Admittance of a capacitor to ground through its tuning trace and two vias."""
    w = 2 * jnp.pi * f
    zc = damp + k_loss * ESR_1G * jnp.sqrt(f / 1e9) + 1j * (w * esl - 1 / (w * c_pf * 1e-12))
    a, b, c, d = tline(STUB_W, l_mm * 1e-3 + dl, f, k_loss)
    zt = 1j * w * L_VIAS
    return 1 / (zc + (a * zt + b) / (c * zt + d))


def loop_line(l_nh, w_mm, cal, f, k_loss, cs):
    lp, cp, rp = per_length(w_mm * 1e-3)
    length = l_nh * 1e-9 / (cal[0] * lp)
    w = 2 * jnp.pi * f
    zs = k_loss * cal[1] * ROUGH * rp * length * jnp.sqrt(f / F0) + 1j * w * l_nh * 1e-9
    yp = w * cal[2] * cp * length * cs * (TAND + 1j)
    g, zc = jnp.sqrt(zs * yp), jnp.sqrt(zs / yp)
    return jnp.cosh(g), zc * jnp.sinh(g), jnp.sinh(g) / zc, jnp.cosh(g)


def loop_side_mm(l_nh, w_mm, cal):
    """Side of the square loop [mm] for this inductance and width: (line length - leads and gap) / 4."""
    lp, cp, rp = per_length(w_mm * 1e-3)
    return (l_nh * 1e-9 / (cal[0] * lp) * 1e3 - cal[3]) / 4


def network(x, cal, kl, tol, f, field=None, damp=(0.0, 0.0, 0.0, 0.0)):
    """ABCD from the drain pad to the 50 ohm line at the frequencies f (array); field: the field calibration, FIELD unless calibrate.py fits it;
    damp: resistance added to the branches of CH, C2, C3, C4 [ohm], only for the fit in calibrate.py."""
    fc = FIELD["v"] if field is None else field
    kl = kl * fc[9]
    ch, lh, l1, c2, l2, c3, l3, cb, lf, ls2, ls3, c4, l4, wf, w2, w3, w1 = x
    esl, cs, one, zero = ESL * tol[8], tol[9] * fc[8], jnp.ones_like(f) + 0j, jnp.zeros_like(f) + 0j
    m = (one, zero, branch_y(ch * tol[0], lh, tol[10], f, kl[0], esl + fc[0] * 1e-9, damp[0]), one)
    a, b, c, d = loop_line(lf * tol[5] * fc[5], wf, cal[0], f, kl[1], cs)
    zt = 1j * 2 * jnp.pi * f * L_COLD
    m = cas(m, (one, zero, (c * zt + d) / (a * zt + b), one))
    lp1 = per_length(w1 * 1e-3)[0]                                   # T1, a hairpin: a line calibrated on its field solution like the loops (its legs cancel part of its inductance)
    m = cas(m, loop_line(cal[3][0] * lp1 * (l1 * 1e-3 + tol[11]) * 1e9, w1, cal[3], f, kl[2], fc[8]))
    m = cas(m, (one, 2j * jnp.pi * f * fc[4] * 1e-9, zero, one))
    m = cas(m, (one, zero, branch_y(c2 * tol[1], l2, tol[12], f, kl[3], esl + fc[1] * 1e-9, damp[1]), one))
    m = cas(m, loop_line(ls2 * tol[6] * fc[6], w2, cal[1], f, kl[4], cs))
    w = 2 * jnp.pi * f
    m = cas(m, (one, kl[5] * ESR_1G * jnp.sqrt(f / 1e9) + 1j * (w * esl - 1 / (w * cb * tol[3] * 1e-12)), zero, one))
    m = cas(m, (one, zero, branch_y(c3 * tol[2], l3, tol[13], f, kl[6], esl + fc[2] * 1e-9, damp[2]), one))
    m = cas(m, loop_line(ls3 * tol[7] * fc[7], w3, cal[2], f, kl[7], cs))
    return cas(m, (one, zero, branch_y(c4 * tol[4], l4, tol[14], f, kl[8], esl + fc[3] * 1e-9, damp[3]), one))


def evaluate(x, cal, kl, tol):
    """Conditions at the die [reflection, |Z2f|/R_L, R_L/|Z3f|] at 915 MHz; harmonics 2f..7f at the load [dBc], the worst of the three channels
    (a smooth maximum, 0.1 dB wide, so that the gradient stays exact); loss [dB] at 915, 902, 928 MHz."""
    a, b, c, d = network(x, cal, kl, tol, F_ALL)
    w = 2 * jnp.pi * F_ALL
    zp = (a * 50 + b) / (c * 50 + d)
    c_out, l_pkg = C_OUT * tol[15], L_PKG + tol[16]                  # device values; the factors move them for output_network_tuning.py
    vi = 1 / (1j * w * c_out + 1 / (1j * w * l_pkg + zp))
    pl = jnp.abs(vi * zp / (1j * w * l_pkg + zp) / (a + b / 50)) ** 2 / 100
    res = jnp.stack([jnp.abs((vi[0] - R_L) / (vi[0] + R_L)), jnp.abs(vi[1]) / R_L, R_L / jnp.abs(vi[2])])
    ik = jnp.array([r for k, r, lim in LIMITS])
    vi, pl = vi.reshape(3, 7), pl.reshape(3, 7)
    clamp = jnp.minimum(1.0, (jnp.abs(vi[:, :1]) / 3) / (ik * jnp.abs(vi[:, 1:])))
    hd = 0.1 * jax.nn.logsumexp((20 * jnp.log10(ik * clamp) + 10 * jnp.log10(pl[:, 1:] / pl[:, :1])) / 0.1, axis=0)
    loss = 10 * jnp.log10(jnp.real((a + b / 50) * jnp.conj(c + d / 50)) * 50)
    return res, hd, loss[::7]


def extent(x, cal):
    """Width and height of the stage outline [mm] from the placement rules of build()."""
    ch, lh, l1, c2, l2, c3, l3, cb, lf, ls2, ls3, c4, l4, wf, w2, w3, w1 = x
    af, a2, a3 = loop_side_mm(lf, wf, cal[0]), loop_side_mm(ls2, w2, cal[1]), loop_side_mm(ls3, w3, cal[2])
    xa = x_a(l1)
    xg2 = xa + 0.5 + 0.30 + w2 / 2 + (w2 + T_GAP) / 2
    xb = xg2 + (w2 + T_GAP) / 2 + 0.35 - OVL + CAP - OVL
    xg3 = xb + 1.2 + 0.30 + w3 / 2 + (w3 + T_GAP) / 2
    xg3 = xg3 + jnp.maximum(0.0, (xg2 + a2 / 2 + w2 / 2) + 0.40 - (xg3 - a3 / 2 - w3 / 2))
    xc = xg3 + (w3 + T_GAP) / 2 + 0.35
    x50 = jnp.maximum(xc + 1.0, xg3 + a3 / 2 + w3 / 2 + 0.20)                      # the 50 ohm line starts clear of the L3 loop
    right = jnp.maximum(x50 + 0.3, xc + 0.5 + 0.65)
    left = jnp.minimum(-0.7, 0.85 - (wf + T_GAP) / 2 - af / 2 - wf / 2)
    top = jnp.max(jnp.stack([2.55 + 0.225 + wf + af, 1.6 + l2, 1.6 + l3, 1.6 + l4]))
    bottom = jnp.min(jnp.stack([-(1.5 + lh), -(0.9 + w2 + a2), -(0.9 + w3 + a3), -(T1_DEPTH + w1 / 2)]))
    return jnp.stack([right - left, top - bottom])


UNIT_SPREAD = False                                             # src/CLAUDE.md rule 4: no tolerance corners among the constraints before samples exist
N_UNITS = 48
_U = jnp.asarray(np.random.default_rng(7).uniform(-1, 1, (N_UNITS, 13)))       # fixed draws: 4 shunt capacitors, CB, 3 inductances, 5 lengths


def unit_samples(x):
    """N_UNITS fixed samples of the unit-to-unit spread: shunt capacitors +/-0.05 pF up to 3 pF and +/-0.1 pF above (the classes that
    are stocked), CB +/-2 %, etched inductances +/-2 %, trace lengths +/-0.05 mm. The limits must hold on every one of them."""
    c = jnp.stack([x[0], x[3], x[5], x[11]])
    rel = jnp.where(c > 3.0, 0.1, 0.05) / c
    t = jnp.tile(TOL0, (N_UNITS, 1))
    t = t.at[:, jnp.array([0, 1, 2, 4])].set(1 + _U[:, :4] * rel)
    t = t.at[:, 3].set(1 + 0.02 * _U[:, 4])
    t = t.at[:, 5:8].set(1 + 0.02 * _U[:, 5:8])
    return t.at[:, 10:15].set(0.05e-3 * _U[:, 8:13])


def margins_fn(x, cal, extra):
    """All conditions as margins (>= 0 when met). One batched evaluation: three stray-capacitance scales, and the 16 capacitor
    tolerance corners if asked for."""
    lims = jnp.array([lim for k, r, lim in LIMITS])
    t = jnp.tile(TOL0, (3, 1)).at[:, 9].set(jnp.array(C_SCALES))
    if UNIT_SPREAD:
        t = jnp.concatenate([t, unit_samples(x)])
    res, hd, loss = jax.vmap(evaluate, in_axes=(None, None, None, 0))(x, cal, KL0, t)
    nom = C_SCALES.index(1.0)
    cls = jnp.stack([(G_DESIGN - res[nom, 0]) * 10, (Z2_MAX - res[nom, 1]) * 10, (1 / Z3_DESIGN - res[nom, 2]) * 10])
    lf, ls2, ls3, wf, w2, w3 = x[8], x[9], x[10], x[13], x[14], x[15]
    room = jnp.stack([loop_side_mm(l_, w_, cal[i]) - (3 * w_ + T_GAP + 0.40) for i, (l_, w_) in enumerate(((lf, wf), (ls2, w2), (ls3, w3)))])   # a loop needs an opening
    parts = [cls, ((lims - extra - hd[:3]) / 10).ravel(), (OUTLINE_DESIGN - extent(x, cal)) / 2, room]
    if UNIT_SPREAD:
        parts.append(((lims - hd[3:]) / 10).ravel())
    return jnp.concatenate(parts)


def loss_fn(x, cal):
    return jnp.mean(evaluate(x, cal, KL0, TOL0)[2])


_mj = jax.jit(lambda x, cal, extra: (margins_fn(x, cal, extra), jax.jacfwd(margins_fn)(x, cal, extra)))     # conditions and their exact Jacobian
_lg = jax.jit(jax.value_and_grad(loss_fn))                                                               # loss and its exact gradient
_MEMO = {}


def _both(kind, x, extra=0.0):
    key = (kind, float(extra), np.asarray(x, float).tobytes(), np.asarray(CAL["v"]).tobytes())
    if key not in _MEMO:
        if len(_MEMO) > 64:
            _MEMO.clear()
        xs = jnp.asarray(x, float)
        _MEMO[key] = tuple(np.asarray(q) for q in (_mj(xs, CAL["v"], float(extra)) if kind == "m" else _lg(xs, CAL["v"])))
    return _MEMO[key]


_evaluate = jax.jit(evaluate)
_evaluate_tol = jax.jit(jax.vmap(evaluate, in_axes=(None, None, None, 0)))
CAL = {"v": jnp.array([[0.80, 1.0, 1.0, 3.0], [0.80, 1.0, 1.0, 3.0], [0.80, 1.0, 1.0, 3.0], [1.0, 1.0, 1.0, 0.0]])}     # LF, L2, L3, T1: kL, kR, kC, lead length [mm]; set by calibrate()


def margins(x, extra=0.0):
    return _both("m", x, extra)[0]


def band_loss(x):
    return float(_both("l", x)[0])


def harmonics(x, scale=1.0):
    return [float(h) for h in _evaluate(jnp.asarray(x, float), CAL["v"], KL0, TOL0.at[9].set(scale))[1]]


# ---------------------------------------------------------------- optimiser: SLSQP with exact gradients, one time budget
def optimise(x_start, free, extra=0.0, maxiter=200):
    """Minimise the loss over the variables 'free' (indices), the others fixed at x_start. Returns (loss, x, worst margin) of
    the best point that meets the conditions, or None. Time is taken from the common budget."""
    t_in = time.time()
    if BUDGET["left"] <= 0:
        return None
    deadline, base, fi = t_in + BUDGET["left"], np.array(x_start, float), np.array(free)
    lo, hi = np.array(LO)[fi], np.array(HI)[fi]
    best = [None]

    def full(p):
        xs = base.copy()
        xs[fi] = p
        return xs

    def note(p):
        if time.time() > deadline:
            raise TimeoutError
        xs = full(p)
        m = margins(xs, extra)
        if m.min() > -0.004:
            l = band_loss(xs)
            if best[0] is None or l < best[0][0]:
                best[0] = (l, [float(v) for v in xs], float(m.min()))
        return m

    try:
        minimize(lambda p: band_loss(full(p)), np.clip(base[fi], lo, hi), jac=lambda p: _both("l", full(p))[1][fi],
                 method="SLSQP", bounds=list(zip(lo, hi)), options={"maxiter": maxiter, "ftol": 1e-7},
                 constraints=[{"type": "ineq", "fun": note, "jac": lambda p: _both("m", full(p), extra)[1][:, fi]}])
    except TimeoutError:
        pass
    BUDGET["left"] -= time.time() - t_in
    BUDGET["calls"] += 1
    return best[0]


def snap(x):
    """E24 capacitors, one at a time (the only list scan): the capacitor nearest to a standard value is fixed first, its two nearest
    values are tried, and every remaining variable is re-optimised before the next capacitor is fixed."""
    near_all = lambda val, n: sorted(E24S, key=lambda s_: abs(math.log(s_ / val)))[:n]
    t0, xs, todo, calls, best = time.time(), list(x), CAPS + [CB_I], 0, None
    while todo:
        near = lambda val, n: near_all(val, n)
        i = min(todo, key=lambda j: abs(math.log(near(xs[j], 1)[0] / xs[j])))
        todo.remove(i)
        free = sorted(todo + PRINTED)
        best = None
        for val in [c for c in near(xs[i], 2) if LO[i] - 1e-9 <= c <= HI[i] + 1e-9] or near(xs[i], 1):   # standard values inside the bounds
            trial = list(xs)
            trial[i] = val
            r = optimise(trial, free, maxiter=80)
            calls += 1
            if r and (best is None or r[0] < best[0]):
                best = r
        if best is None:
            print(f"  E24 stage: {time.time()-t0:.1f} s, {calls} optimiser calls; no standard value of {NAMES[i]} near {xs[i]:.2f} pF keeps the conditions")
            return None
        xs = best[1]
    print(f"  E24 stage: {time.time()-t0:.1f} s, {calls} optimiser calls")
    return best


def calibrate(x, sol):
    """Set kL, kR, kC and the lead length of each loop, and kL, kR, kC of the T1 hairpin, so that the line model equals the field solution as drawn.
    Returns the largest relative change of a calibration factor."""
    v, new = dict(zip(NAMES, x)), []
    for k, wk in (("LF", "wF_mm"), ("L2", "w2_mm"), ("L3", "w3_mm"), ("T1", "w1_mm")):
        lp, cp, rp = (float(q) for q in per_length(v[wk] * 1e-3))
        ln = sol[k]["length_mm"] * 1e-3
        new.append([sol[k]["L_nH"] * 1e-9 / (lp * ln), sol[k]["R_ohm"] / (rp * ln), sol[k]["C_pF"] * 1e-12 / (cp * ln), sol[k]["length_mm"] - 4 * sol[k]["side_mm"] if k != "T1" else 0.0])
    new = np.array(new)
    moved = float(np.max(np.abs(new[:, :3] / np.asarray(CAL["v"])[:, :3] - 1)))
    CAL["v"] = jnp.asarray(new)
    return moved


# ---------------------------------------------------------------- layout: all dimensions in mm
def fold3(ax, ay, w, slot, depth, xg, tgap=T_GAP):
    """Loop with three sides folded inward (not used while FOLD is False). Local coordinates, terminal side on y = 0,
    loop toward +y. Returns the centre line from the right terminal around to the left terminal."""
    s, g = slot + w, (w + tgap) / 2
    m1x, m2x, m1y, m2y, d = (ax - s) / 2, (ax + s) / 2, (ay - s) / 2, (ay + s) / 2, depth
    return [(xg + g, 0), (ax, 0), (ax, m1y), (ax - d, m1y), (ax - d, m2y), (ax, m2y), (ax, ay), (m2x, ay), (m2x, ay - d), (m1x, ay - d),
            (m1x, ay), (0, ay), (0, m2y), (d, m2y), (d, m1y), (0, m1y), (0, 0), (xg - g, 0)]


def max_depth(ax, ay, w, slot):
    return min(ax, ay) / 2 - (slot + w) / 2 - (w + MIN)


def to_m(pts):
    return [(x * 1e-3, y * 1e-3) for x, y in pts]


def seg_boxes(pts, w):
    out = []
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        out.append(box(min(x0, x1) - w / 2, min(y0, y1) - w / 2, max(x0, x1) + w / 2, max(y0, y1) + w / 2))
    return out


def branch_z(c, length, f):
    """Capacitor (ESL, ESR) in series with its tuning trace and the via pair at its end. Plain numpy, for the report."""
    ln, w = ms.Line(w=STUB_W), 2 * math.pi * f
    g = ln.alpha(f) + 1j * w * math.sqrt(ln.eeff) / C0
    ch, sh, zt = np.cosh(g * length), np.sinh(g * length), 1j * w * L_VIAS
    return ESR_1G * math.sqrt(f / 1e9) + 1j * (w * ESL - 1 / (w * c)) + (ch * zt + ln.z0 * sh) / (sh / ln.z0 * zt + ch)


def loop_local(a, w, notched, b):
    """Loop of width a along the axis and height b away from it (a folded loop is square)."""
    if notched:
        if b != a:
            raise ValueError("a folded loop is square")
        return fold3(a, a, w, SLOT, max_depth(a, a, w, SLOT), a / 2)
    g = (w + T_GAP) / 2
    return [(a / 2 + g, 0), (a, 0), (a, b), (0, b), (0, 0), (a / 2 - g, 0)]


def lf_path(a, w, notched, b):
    xg, yb = 0.85 - (w + T_GAP) / 2, 2.55 + 0.225 + w / 2
    loop = [(xg - a / 2 + x, yb + y) for x, y in loop_local(a, w, notched, b)]
    return [(0.85, 0.5)] + loop + [(loop[-1][0], 2.55)]


def series_path(a, w, x_in, x_out_min, notched, b):
    """Series inductor hanging toward -y: from x_in on the axis, lead, loop, lead, along the axis to at least x_out_min."""
    yt = -(0.6 + 0.3 + w / 2)
    xg = x_in + 0.30 + w / 2 + (w + T_GAP) / 2
    loop = [(xg - a / 2 + x, yt - y) for x, y in loop_local(a, w, notched, b)][::-1]
    x_out = max(loop[-1][0] + 0.35, x_out_min)
    return [(x_in, 0.0), (loop[0][0], 0.0)] + loop + [(loop[-1][0], 0.0), (x_out, 0.0)]


def size_loop(path_fn, w, l_target):
    """Loop side for the target inductance by the full field solution; folded if it is large enough for a notch, else a plain loop.
    Returns (a, notched, L, R, Q, C)."""
    for notched in ((True, False) if FOLD else (False,)):
        lo = (SLOT + w + 2 * (2 * w + 2 * MIN) + 0.02) if notched else (3 * w + T_GAP + 0.25)
        est = lambda a: mi.l_fast(mi.segments(to_m(path_fn(a, w, notched)), w * 1e-3)) * HF - l_target
        if est(lo) > 0:
            if notched:
                continue
            a = lo                                                     # smallest loop that has an opening; its own inductance is reported
            l, r, q = mi.lq(mi.segments(to_m(path_fn(a, w, notched)), w * 1e-3))
            return a, notched, l, r, q, mi.capacitance(to_m(path_fn(a, w, notched)), w * 1e-3)
        a = brentq(est, lo, 12.0, xtol=1e-4)
        for _ in range(3):
            l, r, q = mi.lq(mi.segments(to_m(path_fn(a, w, notched)), w * 1e-3))
            if abs(l / l_target - 1) < 0.003:
                break
            a = max(lo, a * (l_target / l) ** 0.8)
        l, r, q = mi.lq(mi.segments(to_m(path_fn(a, w, notched)), w * 1e-3))
        return a, notched, l, r, q, mi.capacitance(to_m(path_fn(a, w, notched)), w * 1e-3)
    raise ValueError(f"no loop for {l_target*1e9:.2f} nH at {w} mm")


def x_a(l1):
    """Node A [mm] for the design length of T1 (lengths count from the drain pad centre): a hairpin T1_DEPTH deep takes 2 T1_DEPTH of it."""
    return 1.1 + l1 - 2 * T1_DEPTH


def t1_path(l1, w1, xa):
    """Centre line of T1 from the drain pad edge to node A at xa: a hairpin on -y whose depth takes the length beyond the straight xa - 1.1 mm.
    Legs T1_FAN clear of the drain pad and of node A. The shallow depth keeps the legs' cancellation and the coupling to the CH trace small."""
    h, x1, x2 = (l1 - (xa - 1.1)) / 2, 1.6 + T1_FAN + w1 / 2, xa - 0.4 - T1_FAN - w1 / 2
    return [(1.6, 0.0), (x1, 0.0), (x1, -h), (x2, -h), (x2, 0.0), (xa - 0.4, 0.0)]


VPA_W, VPA_CLEAR = 0.30, 0.43                                     # V_PA feed width; clear gap from the LF loop's left side to its riser


def vpa_feed(p_lf, wf, side):
    """V_PA feed: from the island left at y 2.0 ... 2.3, then up beside the LF loop to the top of the square loop of the network design (side
    'side'), where it leaves the stage upward; a field trim of the loop height does not move it. The riser keeps VPA_CLEAR from the loop's
    left side: outside the 0.4 mm band beside the loop that the loop-height field of src/em/stage05/ngsolve/lengths.py moves. The left of
    the stage is left free for the input stage (input_stage.py)."""
    xl, top = min(px for px, py in p_lf) - wf / 2, 2.55 + 0.225 + wf + side
    xv = xl - VPA_CLEAR - VPA_W
    return unary_union([box(xv, 2.0, -0.7, 2.3), box(xv, 2.0, xv + VPA_W, top)])


def build(x, geo, xa=None):
    """Copper and component outlines of the stage for the values x and the loops geo = {name: (width a, folded, height b)}; xa: node A, by default
    that of the design length of T1 in x."""
    v = dict(zip(NAMES, x))
    WIDTH.update(LF=v["wF_mm"], L2=v["w2_mm"], L3=v["w3_mm"])
    xa, w1 = x_a(v["l1_mm"]) if xa is None else xa, v["w1_mm"]
    p_t1 = t1_path(v["l1_mm"], w1, xa)
    p_lf = lf_path(geo["LF"][0], WIDTH["LF"], geo["LF"][1], geo["LF"][2])
    p_l2 = series_path(geo["L2"][0], WIDTH["L2"], xa + 0.5, 0.0, geo["L2"][1], geo["L2"][2])
    cb_x = p_l2[-1][0] - OVL                                           # CB sits on the end of the L2 exit trace
    xb = cb_x + CAP - OVL                                              # node B pad starts under the other end of CB
    x_l3 = xb + 1.2
    l2_right = max(px for px, py in p_l2) + WIDTH["L2"] / 2
    p_l3 = series_path(geo["L3"][0], WIDTH["L3"], x_l3, 0.0, geo["L3"][1], geo["L3"][2])
    shift = max(0.0, l2_right + 0.40 - (min(px for px, py in p_l3[2:-2]) - WIDTH["L3"] / 2))      # keep the two loops 0.4 mm apart
    if shift > 0:
        p_l3 = [(x_l3, 0.0)] + [(px + shift, py) for px, py in p_l3[1:]]
    xc = p_l3[-1][0]                                                   # node C pad starts here
    x50 = max(xc + 1.0, max(px for px, py in p_l3) + WIDTH["L3"] / 2 + 0.20)     # the wide 50 ohm line starts clear of the L3 loop
    sh = lambda xn, yn, ln, sgn: (box(xn - 0.2, min(yn + sgn * (CAP - OVL) - sgn * OVL, yn + sgn * (CAP - OVL) + sgn * ln), xn + 0.2,
                                      max(yn + sgn * (CAP - OVL) - sgn * OVL, yn + sgn * (CAP - OVL) + sgn * ln)),
                                  box(xn - 0.65, yn + sgn * (CAP - OVL + ln) - 0.3, xn + 0.65, yn + sgn * (CAP - OVL + ln) + 0.3),
                                  box(xn - 0.25, min(yn - sgn * OVL, yn + sgn * (CAP - OVL)), xn + 0.25, max(yn - sgn * OVL, yn + sgn * (CAP - OVL))))
    s = {"gate trace": box(-3.2, -0.125, -B, 0.125), "drain neck": Polygon([(B, -0.14), (0.47, -0.42), (0.6, -0.5), (0.6, 0.5), (0.47, 0.42), (B, 0.14)]),
         "source pad +y": box(-0.7, 0.6, 0.3, 1.5), "source pad -y": box(-0.7, -VIA_Y2 - 0.25, 0.3, -0.6),
         "drain pad": box(0.6, -0.5, 1.6, 0.5), "T1": unary_union(seg_boxes(p_t1, w1)), "node A": box(xa - 0.4, -0.6, xa + 0.5, 0.6),
         "CB capacitor": box(cb_x, -0.25, cb_x + CAP, 0.25), "node B": box(xb, -0.6, xb + 1.2, 0.6), "node C": box(xc, -0.6, x50, 0.6),
         "50 ohm line": box(x50, -1.04, x50 + 2.0, 1.04),
         "V_PA island": box(-0.7, 1.75, 0.43, 2.55), "V_PA bypass capacitor": box(-0.45, 1.2, 0.05, 2.2), "V_PA feed": vpa_feed(p_lf, WIDTH["LF"], geo["LF"][0]),
         "LF": unary_union(seg_boxes(p_lf, WIDTH["LF"])), "L2": unary_union(seg_boxes(p_l2, WIDTH["L2"])), "L3": unary_union(seg_boxes(p_l3, WIDTH["L3"]))}
    for nm, xn, yn, ln, sgn in (("CH", CH_X, -0.5, v["lH_mm"], -1), ("C2", xa, 0.6, v["l2_mm"], 1), ("C3", xb + 0.6, 0.6, v["l3_mm"], 1), ("C4", xc + 0.5, 0.6, v["l4_mm"], 1)):
        s[f"{nm} trace"], s[f"{nm} ground land"], s[f"{nm} capacitor"] = sh(xn, yn, ln, sgn)
    touch = [{"drain neck", "drain pad", "T1", "node A", "CH capacitor", "C2 capacitor"}, {"node B", "C3 capacitor", "CB capacitor"}, {"node C", "C4 capacitor", "50 ohm line"},
             {"LF", "drain pad", "drain neck"}, {"LF", "V_PA island"}, {"L2", "node A"}, {"L2", "CB capacitor"}, {"L3", "node B"}, {"L3", "node C"},
             {"V_PA island", "V_PA bypass capacitor", "V_PA feed"}, {"V_PA bypass capacitor", "source pad +y"}]
    touch += [{f"{nm} trace", f"{nm} ground land", f"{nm} capacitor"} for nm in ("CH", "C2", "C3", "C4")]
    return s, touch, {"LF": (p_lf, WIDTH["LF"]), "L2": (p_l2, WIDTH["L2"]), "L3": (p_l3, WIDTH["L3"]), "T1": (p_t1, w1)}


def drawn(values, side, folded, change=None):
    """The stage as drawn: values and loop sides of the network design plus the field trim (data/stage05_field_trim.json: changes of the trace lengths and of
    the loop heights [mm] found on the 3D field solution, src/em/stage05/ngsolve/lengths.py), or plus 'change' in its place. Returns values and build()."""
    t = json.load(open(DATA + "stage05_field_trim.json")) if change is None else change
    v = {n: q + t.get(n, 0.0) for n, q in values.items()}
    return v, build([v[n] for n in NAMES], {k: (side[k], folded[k], side[k] + t.get(h, 0.0)) for k, h in HEIGHT.items()}, x_a(values["l1_mm"]))


def stage_box(s):
    cu = unary_union([g for n, g in s.items() if n not in ("gate trace", "V_PA feed", "50 ohm line")] + [box(s["node C"].bounds[2], -1.04, s["node C"].bounds[2] + 0.3, 1.04)])
    return cu.bounds


def ports(s, paths, bump_pad, via_offset):
    """Port sheets of the field model, read from the shapes and paths of build(): name -> list of (polygon, unit vector from - to +; in the board
    plane (x, y), except P2, which stands vertical on the board edge, (0, 0, 1)); the centres of the
    ground vias; the board edge on which the 50 ohm line ends. bump_pad: side of the square land under each bump, via_offset: each via from the
    centre of its ground land [mm] (both from src/params/stage05.yaml).
      P1  drain bump to the two source bumps, one sheet along each die edge, driven in parallel
      P2  end of the 50 ohm line on the board edge
      CH C2 C3 C4  gap between the tuning trace and its node (the trace runs straight up or down from the node); CB the gap of the DC block;
      CBY  gap of the V_PA bypass capacitor between the +y source pad and the V_PA island."""
    r, q, out = bump_pad / math.sqrt(2), 1 / math.sqrt(2), {}
    out["P1"] = [(Polygon([(B - r, 0), (B, sy * r), (r, sy * B), (0, sy * (B - r))]), (q, -sy * q)) for sy in (1, -1)]
    l50 = s["50 ohm line"].bounds
    out["P2"] = [(box(l50[2], l50[1], l50[2], l50[3]), (0.0, 0.0, 1.0))]            # a vertical sheet in the plane x = l50[2], ground plane (-) up to the line (+): +z
    for nm, node in (("CH", "drain pad"), ("C2", "node A"), ("C3", "node B"), ("C4", "node C")):
        tr, nd = s[f"{nm} trace"].bounds, s[node].bounds
        up = tr[1] > nd[3] - 1e-9
        y0, y1 = (nd[3], tr[1]) if up else (tr[3], nd[1])
        out[nm] = [(box(tr[0], y0, tr[2], y1), (0.0, -1.0 if up else 1.0))]
    l2, nb, w2 = s["L2"], s["node B"].bounds, paths["L2"][1]
    xr = l2.intersection(box(-9, -0.01, 99, 0.01)).bounds[2]
    out["CB"] = [(box(xr, -w2 / 2, nb[0], w2 / 2), (-1.0, 0.0))]                   # as wide as the exit trace of L2 under CB
    isl, src, cap = s["V_PA island"].bounds, s["source pad +y"].bounds, s["V_PA bypass capacitor"].bounds
    out["CBY"] = [(box(cap[0], src[3], cap[2], isl[1]), (0.0, 1.0))]
    vias = [(vx, vy) for vy in (VIA_Y, -VIA_Y, -VIA_Y2) for vx in (-0.45, 0.05)]
    for nm in ("CH", "C2", "C3", "C4"):
        c = s[f"{nm} ground land"].centroid
        vias += [(c.x - via_offset, c.y), (c.x + via_offset, c.y)]
    return out, vias, "+x"


def clearances(s, touch, paths):
    """Clearance violations as (a, b, distance): every pair of shapes that is not joined, and every pair of
    non-adjacent segments inside one loop, must keep the process minimum MIN; every capacitor keeps BODY_GAP to the die."""
    bad, names = [], list(s)
    ok = lambda a, b: any(a in g and b in g for g in touch)
    # an inductor's end lies on the copper it joins: that part of it belongs to the joined shape for this check
    clear = {n: (s[n].difference(unary_union([s[m] for m in names if m != n and ok(n, m)]).buffer(1e-6)) if n in paths else s[n]) for n in names}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if ok(a, b):
                continue
            d = clear[a].distance(clear[b])
            if d < MIN - 1e-6:
                bad.append((a, b, d))
    bad += [("die body", n, DIE.distance(s[n])) for n in names if "capacitor" in n and DIE.distance(s[n]) < BODY_GAP - 1e-6]
    for name, (pts, w) in paths.items():
        bx = seg_boxes(pts, w)
        for i in range(len(bx)):
            for j in range(i + 2, len(bx)):
                d = bx[i].distance(bx[j])
                if d < MIN - 1e-6:
                    bad.append((f"{name} segment {i}", f"{name} segment {j}", d))
    return bad


def draw(s, paths, bad, x, sol, fname):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, Rectangle, Circle
    fig, ax = plt.subplots(figsize=(12.5, 11.5))
    col = lambda n: ("#3b6ea5" if "capacitor" in n else "#8a8a8a" if ("source" in n or "ground" in n) else "#e7c9a0" if "V_PA" in n
                     else "#b03a3a" if n in ("LF", "L2", "L3") else "#c9853a")
    for n, g in s.items():
        for poly in (g.geoms if hasattr(g, "geoms") else [g]):
            ax.add_patch(Polygon(np.array(poly.exterior.coords), fc=col(n), ec="k", lw=0.5, zorder=3 if "capacitor" in n else 2))
    ax.add_patch(Polygon(np.array(DIE.exterior.coords), fc="#f2f2f2", ec="k", lw=0.6, alpha=0.85, zorder=4))
    for n in s:
        if "ground land" in n:
            for dx in (-0.35, 0.35):
                ax.add_patch(Circle((s[n].centroid.x + dx, s[n].centroid.y), 0.2, fc="w", ec="k", lw=1.0, zorder=5))
    for vy in (VIA_Y, -VIA_Y, -VIA_Y2):
        for vx in (-0.45, 0.05):
            ax.add_patch(Circle((vx, vy), 0.2, fc="w", ec="k", lw=1.0, zorder=5))
    T = lambda xx, yy, t, **k: ax.text(xx, yy, t, zorder=8, **dict(dict(fontsize=8.5), **k))
    for name, (pts, w) in paths.items():
        ax.plot(*zip(*pts), color="w", lw=0.6, zorder=6)
        if name not in sol:
            continue
        b, d = s[name].bounds, sol[name]
        txt = f"{name}: {d['L_nH']:.2f} nH, Q {d['Q']:.0f}\ntrace {w:.3f} mm, {b[2]-b[0]:.2f} x {b[3]-b[1]:.2f} mm"
        if name == "LF":
            T(b[2] + 0.15, b[3], txt, va="top", color="#7a1f1f")
        else:
            T((b[0] + b[2]) / 2, b[1] - 0.15, txt, va="top", ha="center", color="#7a1f1f")
    v = dict(zip(NAMES, x))
    for nm in ("CH", "C2", "C3", "C4"):
        bt = s[f"{nm} trace"].bounds
        T(bt[2] + 0.1, (bt[1] + bt[3]) / 2, f"{nm} {v[nm + '_pF']:g} pF\n{v['l' + {'CH': 'H', 'C2': '2', 'C3': '3', 'C4': '4'}[nm] + '_mm']:.2f} mm", va="center")
    T(s["CB capacitor"].bounds[0], 0.35, f"CB {v['CB_pF']:g} pF", va="bottom")
    vb = s["V_PA feed"].bounds
    T(-3.3, 0.3, "gate", va="bottom"); T(vb[0] - 0.1, vb[3], "V_PA", va="top", ha="right")
    T((1.6 + s["T1"].bounds[2]) / 2, 0.35, f"T1 {v['l1_mm']:.2f} mm, hairpin", ha="center", va="bottom")
    bx = stage_box(s)
    ax.add_patch(Rectangle((bx[0], bx[1]), bx[2] - bx[0], bx[3] - bx[1], fc="none", ec="#2a7", ls=":", lw=1.2))
    ax.add_patch(Rectangle((bx[0], (bx[1] + bx[3]) / 2 - 6), 12, 12, fc="none", ec="#27c", ls="--", lw=1.0))
    T(bx[0], bx[1] - 0.25, f"stage outline {bx[2]-bx[0]:.1f} x {bx[3]-bx[1]:.1f} mm (green, dotted); 12 x 12 mm (blue, dashed)", va="top", color="#176")
    for i, (a, b2, d) in enumerate(bad):
        T(bx[0], bx[3] + 0.8 + 0.35 * i, f"CLEARANCE: {a} to {b2}: {d:.3f} mm", color="r")
    ax.set_title("Stage 05 output network: every inductor printed (red), ground on layer 2 solid. Top view, mm.\n"
                 "Brown = RF copper, grey = ground copper with vias, blue = 0402 C0G capacitors, light = V_PA island.", fontsize=9.5)
    ax.set_xlim(bx[0] - 3.0, bx[0] + 13.5); ax.set_ylim(min(bx[1], (bx[1] + bx[3]) / 2 - 6) - 1.6, max(bx[3], (bx[1] + bx[3]) / 2 + 6) + 1.0 + 0.35 * len(bad)); ax.set_aspect("equal")
    fig.tight_layout(); fig.savefig(fname, dpi=150); plt.close(fig)


def field_solutions(x):
    """Size the three inductors for the values in x; return geometry and solved L, R, Q (smooth), C."""
    v = dict(zip(NAMES, x))
    WIDTH.update(LF=v["wF_mm"], L2=v["w2_mm"], L3=v["w3_mm"])
    geo, sol = {}, {}
    for name, fn in (("LF", lambda a, w, n: lf_path(a, w, n, a)), ("L2", lambda a, w, n: series_path(a, w, 0.0, 0.0, n, a)), ("L3", lambda a, w, n: series_path(a, w, 0.0, 0.0, n, a))):
        a, notched, l, r, q, c = size_loop(fn, WIDTH[name], v[f"{name}_nH"] * 1e-9)
        geo[name] = (a, notched, a)
        sol[name] = dict(side_mm=a, folded=notched, L_nH=l * 1e9, R_ohm=r, Q=q, C_pF=c * 1e12, width_mm=WIDTH[name], length_mm=mi.length_of(fn(a, WIDTH[name], notched)))
    p1, w1 = t1_path(v["l1_mm"], v["w1_mm"], x_a(v["l1_mm"])), v["w1_mm"]
    l, r, q = mi.lq(mi.segments(to_m(p1), w1 * 1e-3))
    sol["T1"] = dict(L_nH=l * 1e9, R_ohm=r, Q=q, C_pF=mi.capacitance(to_m(p1), w1 * 1e-3) * 1e12, width_mm=w1, length_mm=mi.length_of(p1))
    return geo, sol


def report(x, label):
    xs = jnp.asarray(x, float)
    res, hd, loss = _evaluate(xs, CAL["v"], KL0, TOL0)
    ext = extent(xs, CAL["v"])
    print(f"  {label}")
    print("    " + ", ".join(f"{n} {val:.3f}" if n[0] == "w" else f"{n} {val:.2f}" for n, val in zip(NAMES, x)))
    print(f"    loss {float(jnp.mean(loss)):.3f} dB (band average); reflection at the die {float(res[0]):.3f} (limit 0.03); |Z(2f)| {float(res[1])*R_L:.1f} ohm (limit {0.1*R_L:.1f}); "
          f"|Z(3f)| {R_L/float(res[2]):.0f} ohm (minimum {5*R_L:.0f}); outline model {float(ext[0]):.2f} x {float(ext[1]):.2f} mm")
    for sc in C_SCALES:
        print(f"    harmonics 2f..7f with stray capacitance x {sc}: " + " ".join(f"{h:6.1f}" for h in harmonics(x, sc)) + " dBc   (limits " + " ".join(f"{lim:.0f}" for k, r, lim in LIMITS) + ")")
    v_, rs = dict(zip(NAMES, x)), []
    for nm, lk in (("CH", "lH_mm"), ("C2", "l2_mm"), ("C3", "l3_mm"), ("C4", "l4_mm")):
        fr = next((f for f in np.arange(1.0e9, 12.0e9, 5e6) if branch_z(v_[nm + "_pF"] * 1e-12, v_[lk] * 1e-3, f).imag >= 0), float("nan"))
        rs.append(f"{nm} {fr/F0:.2f} f0")
    print("    series resonance of each capacitor branch: " + ", ".join(rs))
    l0 = float(loss[0])
    print("    loss by element at 915 MHz [dB]: " + ", ".join(
        f"{e} {l0 - float(_evaluate(xs, CAL['v'], KL0.at[i].set(0.0), TOL0)[2][0]):.3f}" for i, e in enumerate(("CH", "LF", "T1", "C2", "L2", "CB", "C3", "L3", "C4"))))


def tolerance_run(x, n=2000, seed=2):
    """Unit-to-unit spread, nothing re-tuned: capacitors +/-0.05 pF (+/-0.1 pF above 3 pF), CB +/-2 %, etched inductances +/-2 %,
    trace lengths +/-0.05 mm, uniform. Then the two systematic model errors alone: capacitor ESL and stray capacitance, +/-20 %."""
    rng = np.random.default_rng(seed)
    t = np.tile(np.asarray(TOL0), (n, 1))
    for col, i in ((0, 0), (1, 3), (2, 5), (4, 11)):
        t[:, col] = 1 + ((0.1 if x[i] > 3.0 else 0.05) / x[i]) * rng.uniform(-1, 1, n)
    t[:, 3] = 1 + 0.02 * rng.uniform(-1, 1, n)
    t[:, 5:8] = 1 + 0.02 * rng.uniform(-1, 1, (n, 3))
    t[:, 10:15] = 0.05e-3 * rng.uniform(-1, 1, (n, 5))
    res, hd, loss = (np.asarray(q) for q in _evaluate_tol(jnp.asarray(x, float), CAL["v"], KL0, jnp.asarray(t)))
    out = {}
    rows = [("reflection", res[:, 0], ""), ("|Z(2f)|", res[:, 1] * R_L, "ohm"), ("|Z(3f)|", R_L / res[:, 2], "ohm"), ("loss", loss[:, 0], "dB")] + [(f"{k}f", hd[:, k - 2], "dBc") for k in range(2, 8)]
    for name, col, unit in rows:
        p = np.percentile(col, [2.5, 50, 97.5])
        out[name] = [float(q) for q in p]
        print(f"    {name:10s} 2.5 % {p[0]:8.2f}   median {p[1]:8.2f}   97.5 % {p[2]:8.2f} {unit}")
    print("  Systematic model errors, one at a time, nothing re-tuned (harmonics 2f..7f [dBc]; reflection; |Z(2f)|, |Z(3f)| [ohm]):")
    for lab, idx in (("capacitor ESL", 8), ("stray capacitance", 9)):
        for sc in (0.8, 1.2):
            r, h, l = _evaluate(jnp.asarray(x, float), CAL["v"], KL0, TOL0.at[idx].set(sc))
            out[f"{lab} x {sc}"] = [float(q) for q in h]
            print(f"    {lab:17s} x {sc}: " + " ".join(f"{float(q):6.1f}" for q in h) + f";  {float(r[0]):.3f};  {float(r[1])*R_L:.1f}, {R_L/float(r[2]):.0f}")
    return out


if __name__ == "__main__":
    t_run = time.time()
    print(f"EPC2038 class F output network, all inductors printed. R_L = {R_L:.1f} ohm, C_OUT = {C_OUT*1e12:.2f} pF. {len(NAMES)} variables: {len(PRINTED)} printed dimensions (continuous), 5 capacitors (standard values).")
    x = list(X0)
    print("Start point: " + ", ".join(f"{n.split('_')[0]} {val:g}" for n, val in zip(NAMES, X0)))
    geo, sol = field_solutions(x)
    calibrate(x, sol)
    t0 = time.time()
    margins(x); band_loss(x)
    print(f"Model compiled in {time.time()-t0:.1f} s (automatic differentiation: exact gradient of the loss, exact Jacobian of {len(margins(x))} conditions).")
    print(f"Optimiser budget for the whole run: {LIMIT_S:.0f} s.")
    hist, allv = [], list(range(len(NAMES)))
    for it in range(1, 7):
        print(f"\nIteration {it}: calibration of the loops (kL, kR, kC, lead length mm): " + "; ".join(f"{k} " + " ".join(f"{float(c):.3f}" for c in CAL['v'][i]) for i, k in enumerate(("LF", "L2", "L3"))))
        t0 = time.time()
        r = optimise(x, PRINTED) if it > 1 else None                 # capacitors already standard: printed dimensions only
        if r is None:
            r = optimise(x, allv, extra=DESIGN_MARGIN_DB)
            if r is None:
                sys.exit(f"  the optimiser found no point that meets the conditions inside the bounds ({LIMIT_S - BUDGET['left']:.1f} s used): the start point or the topology must change")
            print(f"  continuous optimum ({DESIGN_MARGIN_DB} dB of harmonic margin): loss {r[0]:.3f} dB")
            r = snap(r[1])
            if r is None:
                sys.exit("  no E24 capacitor set meets the conditions")
        x = r[1]
        print(f"  optimiser time this iteration {time.time()-t0:.1f} s; used so far {LIMIT_S - BUDGET['left']:.1f} s of {LIMIT_S:.0f} s in {BUDGET['calls']} calls")
        geo, sol = field_solutions(x)
        moved = calibrate(x, sol)
        ok_now = bool(min(margins(x)) > -0.004)
        hist.append([float(v) for v in x])
        for k in ("LF", "L2", "L3"):
            print(f"  {k} drawn and solved: trace {sol[k]['width_mm']:.3f} mm, loop side {sol[k]['side_mm']:.2f} mm, L {sol[k]['L_nH']:.2f} nH, R {sol[k]['R_ohm']:.3f} ohm, "
                  f"Q {sol[k]['Q']:.0f} smooth / {sol[k]['Q']/ROUGH:.0f} rough, stray {sol[k]['C_pF']:.2f} pF")
        print(f"  largest change of a calibration factor {moved*100:.1f} %; conditions with the solved loops: {'met' if ok_now else 'not met'}")
        if moved < 0.02 and ok_now:
            print("  converged: the network holds every condition with the loops as drawn and solved")
            break
    print(f"\nOptimiser time used: {LIMIT_S - BUDGET['left']:.1f} s in {BUDGET['calls']} calls (limit {LIMIT_S:.0f} s).")
    print("\nFinal design, evaluated with the field-solved loops:")
    report(x, "values")
    ok = bool(min(margins(x)) > -0.004)
    print(f"    all conditions met: {ok}")
    vd, (st, touch, paths) = drawn(dict(zip(NAMES, x)), {k: q[0] for k, q in geo.items()}, {k: q[1] for k, q in geo.items()})
    print("As drawn, with the field trim: " + ", ".join(f"{n} {vd[n]:.3f}" for n in NAMES if n[0] == "l") + "; loop heights " + ", ".join(f"{k} {geo[k][0] + json.load(open(DATA + 'stage05_field_trim.json'))[h]:.3f}" for k, h in HEIGHT.items()) + " mm")
    bad = clearances(st, touch, paths)
    bx = stage_box(st)
    fits = (bx[2] - bx[0]) <= OUTLINE + 1e-6 and (bx[3] - bx[1]) <= OUTLINE + 1e-6
    print(f"\nLayout: clearance check at {MIN:.4f} mm, {len(st)} shapes and three inductors segment by segment: " + ("no violation" if not bad else "CLEARANCE VIOLATION: " + "; ".join(f"{a} -- {b} {d:.3f} mm" for a, b, d in bad)))
    print(f"  stage outline as drawn {bx[2]-bx[0]:.2f} x {bx[3]-bx[1]:.2f} mm: " + ("inside 12 x 12 mm" if fits else "OUTSIDE 12 x 12 mm"))
    draw(st, paths, bad, [vd[n] for n in NAMES], sol, "results/stage05_layout.png")
    print("\nTolerance run, 2000 samples: reported for information, not a design constraint (src/CLAUDE.md rule 4):")
    tol = tolerance_run(x)
    loss = band_loss(x)
    res_n = _evaluate(jnp.asarray(x, float), CAL["v"], KL0, TOL0)[0]
    refl, z2, z3 = float(res_n[0]), float(res_n[1]) * R_L, R_L / float(res_n[2])
    print(f"\nNetwork loss {loss:.3f} dB with rough copper on the loops; the efficiency budget allows {LOSS_DB} dB (efficiency_budget.py).")
    print(f"|Z(3f)| at the die {z3:.0f} ohm: final_stage_drive.py reads it from results/output_network_printed.json.")
    print(f"\nWhole run: {time.time()-t_run:.0f} s.")
    design_ok = ok and fits and not bad
    print("\nRESULT: " + ("PASS: conditions met, no clearance violation, inside the outline" if design_ok else "FAIL: see the lines above"))
    json.dump(dict(values=dict(zip(NAMES, [float(v) for v in x])), values_drawn=vd, inductors=sol, calibration=np.asarray(CAL["v"]).tolist(), loss_db=loss, conditions_met=ok,
                   stage_outline_mm=[bx[2] - bx[0], bx[3] - bx[1]], clearance_violations=[[a, b, d] for a, b, d in bad], tolerance=tol, iterations=hist,
                   optimiser_seconds=LIMIT_S - BUDGET["left"], optimiser_calls=BUDGET["calls"], reflection=refl, z2_ohm=z2, z3_ohm=z3, r_load_ohm=R_L,
                   limits_dbc={f"{k}f": lim for k, r, lim in LIMITS}, mask_dbc={f"{k}f": v for k, v in MASK.items()}, harmonics_dbc={str(sc): [float(h) for h in harmonics(x, sc)] for sc in C_SCALES},
                   field_calibration=json.load(open(DATA + "stage05_field_calibration.json")), paths_mm={k: [[round(px, 4), round(py, 4)] for px, py in p] for k, (p, w) in paths.items()}),
              open("results/output_network_printed.json", "w"), indent=1)
    sys.exit(0 if design_ok else 2)
