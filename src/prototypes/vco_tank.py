"""Clapp VCO tank: printed loop L1, varactor coupling capacitor C3, trim C4 (PRD 02 section 2, task 02-SIM-2, criterion 02-1).

f = 1 / (2 pi sqrt(L1 C_tot)),  C_tot = C1 C2 / (C1 + C2) + C4 + C_par + C3 Cv / (C3 + Cv),  C_par = C_OTHER + C_loop / 3.
The VCO is the LO of the digital IF modulator: 15 MHz below the carrier for channels 903-920 MHz (LO 888-905 MHz) and 15 MHz
above it for 921-927 MHz (LO 936-942 MHz), PRD 01 and PRD 03. Criterion 02-1: the LO frequencies 888-942 MHz lie inside
0.6-3.6 V of tuning voltage at both capacitance limits of the varactor, with L1 2 % high or low or the parasitic 0.1 pF high or
low (each alone), and with both together after the C4 trim.

Varactor: MACOM MAVR-001350-12790T, typical C-V table of datasheet MAVR-0013xx Rev V11 page 2, log-linear between the points;
the tolerance (C_T 9.5-13.5 pF at 0.5 V) scales the whole curve, an assumption about how parts spread; its 0.6 nH package
inductance raises the effective capacitance, C / (1 - w^2 Ls C) at 915 MHz.

Variables. Printed, continuous: the inductance of the loop L1 and its trace width (the loop side follows from both). Bought: C3,
continuous until it is fixed at an E24 value, the only list choice. C4 is not optimised: 0.2 pF on a trim pad that takes
0-0.5 pF, so the trim moves the window by -0.2 / +0.3 pF on the bench. C1 / C2 (2.7 / 3.0 pF) are the feedback divider
(PRD 02 section 2), not tuning parts.
Model (JAX, double precision, exact gradients and Jacobians): the loop is a microstrip of length l = L1 / (kL L'(w)) with
stray capacitance kC C'(w) l and resistance kR R'(w) l (Hammerstad-Jensen L', C' with the thickness correction, Pucel's R',
as microstrip.py); kL, kC, kR are calibrated on the field solution of the loop as drawn (meander_inductor.py: open square loop,
terminals 0.3 mm apart), and the optimisation runs again from the last values until the calibration stops moving.
Margins at 0.6 V and 3.6 V in MHz: 888 MHz - f(0.6 V) and f(3.6 V) - 942 MHz.
  Seven cases must keep MARGIN (5 MHz): varactor at its low limit, typical and high limit; L1 +2 %, -2 %; C_par +0.1, -0.1 pF.
  The two cases with L1 and C_par together in the same direction must keep 0 MHz without the trim (the trim is then spare).
Stage 1: the smallest C3 that meets these (Kvco and with it the loop's sensitivity to tuning-line noise grow with C3), loop free.
Stage 2: C3 at the next E24 value up; the loop (L1, width) maximises the smallest margin t plus 0.01 Q (the Q weight of task
02-OPT), with t >= 0.
Start point: L1 7.5 nH, 0.30 mm trace, C3 2.2 pF, a hand value that puts 915 MHz near 2 V with the typical varactor.
Bounds: L1 6.0-8.0 nH; trace 0.20-0.60 mm (lower bound: a third above the board's minimum trace, 0.1524 mm, so that the etch
tolerance stays a small part of the width); C3 2.2-3.9 pF; the loop keeps an opening, side >= 3 widths + 0.5 mm.
The 5 MHz margin and the combined cases without the trim are this program's rule, stricter than 02-1, so that the trim is left
for the tank parasitic of task 02-EM-1.

Report: windows, tuning voltages and local Kvco (central difference over +/-50 mV) at the LO frequencies; the C4 trim each
combined case needs; the varactor limits stacked on the L1 / C_par cases (information, not a condition, src/CLAUDE.md rule 4);
Kvco per LO frequency over the varactor's tolerance swept in 41 steps. Writes results/vco_tank.json (read by pll_loop_filter.py).
Ends with RESULT: PASS or RESULT: FAIL (exit code 2).
Run: timeout 45 python3 vco_tank.py        (src/CLAUDE.md: 45 s hard limit for the whole run)
"""
import json
import sys
import numpy as np
import jax
import jax.numpy as jnp
from scipy.optimize import minimize
import meander_inductor as mi
from microstrip import ER, H, SIGMA, C0

jax.config.update("jax_enable_x64", True)
jax.config.update("jax_compilation_cache_dir", "results/.jax_cache")

C1, C2 = 2.7e-12, 3.0e-12                # feedback divider (PRD 02 section 2)
C4 = 0.2e-12                             # trim capacitor, nominal; its pad takes 0-0.5 pF
C4_TRIM = (0.0, 0.5e-12)
C_OTHER = 0.61e-12                       # transistor input and pads across the tank (estimate, task 02-EM-1); the loop's stray is computed
T_GAP, ROUGH, F0 = 0.3e-3, 1.2, 915e6    # loop terminal gap (meander_inductor.loop_pts), copper roughness factor, design frequency
T_CU = mi.T_CU
IF, SPLIT = 15e6, 920e6                  # IF and the last channel with the LO below the carrier (PRD 03)
LO_FREQS = [c * 1e6 - IF for c in range(903, int(SPLIT / 1e6) + 1)] + [c * 1e6 + IF for c in range(int(SPLIT / 1e6) + 1, 928)]   # 888-905, 936-942 MHz
BAND = (min(LO_FREQS), max(LO_FREQS))
V_MIN, V_MAX = 0.6, 3.6                  # criterion 02-1
MARGIN = 5.0                             # MHz, each single case
L_TOL, CP_TOL = 0.02, 0.1e-12
CV_TABLE_V = np.array([0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0])
CV_TABLE_PF = np.array([11.4, 9.3, 7.6, 5.9, 4.5, 3.4, 2.9, 2.5, 2.2, 2.0])
CT_05V_MIN_PF, CT_05V_MAX_PF = 9.5, 13.5  # datasheet limits on C_T at 0.5 V (typical 11.4 pF)
S_LO, S_HI = CT_05V_MIN_PF / 11.4, CT_05V_MAX_PF / 11.4
LS_VAR = 0.6e-9                           # package series inductance, same datasheet
E24 = np.array([1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1])
X0 = np.array([7.5, 0.30, 2.2])           # L1 [nH], trace width [mm], C3 [pF]: start point (docstring)
LB, UB = np.array([6.0, 0.20, 2.2]), np.array([8.0, 0.60, 3.9])
# cases: (varactor scale, L1 factor, C_par offset [F], required margin [MHz])
CASES = [(S_LO, 1, 0, MARGIN), (1, 1, 0, MARGIN), (S_HI, 1, 0, MARGIN), (1, 1 + L_TOL, 0, MARGIN), (1, 1 - L_TOL, 0, MARGIN),
         (1, 1, CP_TOL, MARGIN), (1, 1, -CP_TOL, MARGIN), (1, 1 + L_TOL, CP_TOL, 0.0), (1, 1 - L_TOL, -CP_TOL, 0.0)]
NAMES = ["varactor low limit", "typical", "varactor high limit", "L1 +2 %", "L1 -2 %", "C_par +0.1 pF", "C_par -0.1 pF",
         "L1 +2 % and C_par +0.1 pF", "L1 -2 % and C_par -0.1 pF"]
CA = jnp.array([c[:3] for c in CASES])
REQ = jnp.array([c[3] for c in CASES])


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


def cv(v, s):
    """Effective varactor capacitance at tuning voltage v, curve scaled by s, with the package inductance."""
    c = s * 1e-12 * jnp.exp(jnp.interp(v, CV_TABLE_V, np.log(CV_TABLE_PF)))
    return c / (1 - (2 * jnp.pi * F0) ** 2 * LS_VAR * c)


def loop(x, cal):
    """Length, stray capacitance, Q (smooth copper) and side of the loop L1 for x = (L1 nH, width mm, ...)."""
    l1, w = x[0] * 1e-9, x[1] * 1e-3
    lp, cp, rp = per_length(w)
    ell = l1 / (cal[0] * lp)
    return ell, cal[1] * cp * ell, 2 * jnp.pi * F0 * l1 / (cal[2] * rp * ell), (ell + w + T_GAP) / 4


def freq(x, cal, v, s, lf, dc, c4=C4):
    l1, c3 = x[0] * 1e-9, x[2] * 1e-12
    c_loop = loop(x, cal)[1]
    c = C1 * C2 / (C1 + C2) + c4 + C_OTHER + c_loop / 3 + dc + c3 * cv(v, s) / (c3 + cv(v, s))
    return 1 / (2 * jnp.pi * jnp.sqrt(l1 * lf * c))


def margins(x, cal):
    """Margin [MHz] minus the required margin, at 0.6 V and at 3.6 V, for every case."""
    s, lf, dc = CA[:, 0], CA[:, 1], CA[:, 2]
    lo = (BAND[0] - freq(x, cal, V_MIN, s, lf, dc)) / 1e6 - REQ
    hi = (freq(x, cal, V_MAX, s, lf, dc) - BAND[1]) / 1e6 - REQ
    return jnp.concatenate([lo, hi])


def opening(x, cal):
    w = x[1] * 1e-3
    return (loop(x, cal)[3] - 3 * w - 0.5e-3) * 1e3


_m = jax.jit(lambda x, cal: (margins(x, cal), jax.jacfwd(margins)(x, cal)))
_o = jax.jit(lambda x, cal: (opening(x, cal), jax.grad(opening)(x, cal)))


def stage1(x, cal):
    """Smallest C3 that meets every case; L1 and the width free."""
    cons = [dict(type="ineq", fun=lambda y: np.asarray(_m(y, cal)[0]), jac=lambda y: np.asarray(_m(y, cal)[1])),
            dict(type="ineq", fun=lambda y: float(_o(y, cal)[0]), jac=lambda y: np.asarray(_o(y, cal)[1]))]
    r = minimize(lambda y: (y[2], np.array([0.0, 0.0, 1.0])), x, jac=True, method="SLSQP", bounds=list(zip(LB, UB)),
                 constraints=cons, options=dict(maxiter=200, ftol=1e-10))
    return r.x, bool(r.success and min(np.asarray(_m(r.x, cal)[0])) > -1e-6)


def stage2(x, cal):
    """C3 fixed: L1 and the width maximise t + 0.01 Q with every margin >= t. Variables (L1, width, t)."""
    c3 = x[2]
    full = lambda z: jnp.array([z[0], z[1], c3])
    mt = jax.jit(lambda z: (margins(full(z), cal) - z[2], jax.jacfwd(lambda y: margins(full(y), cal) - y[2])(z)))
    ot = jax.jit(lambda z: (opening(full(z), cal), jax.grad(lambda y: opening(full(y), cal))(z)))
    ob = jax.jit(jax.value_and_grad(lambda z: -(z[2] + 0.01 * loop(full(z), cal)[2])))
    z0 = np.array([x[0], x[1], float(min(_m(x, cal)[0]))])
    cons = [dict(type="ineq", fun=lambda z: np.asarray(mt(z)[0]), jac=lambda z: np.asarray(mt(z)[1])),
            dict(type="ineq", fun=lambda z: float(ot(z)[0]), jac=lambda z: np.asarray(ot(z)[1]))]
    r = minimize(lambda z: tuple(np.asarray(a) for a in ob(z)), z0, jac=True, method="SLSQP",
                 bounds=[(LB[0], UB[0]), (LB[1], UB[1]), (-50, 50)], constraints=cons, options=dict(maxiter=300, ftol=1e-12))
    return np.array([r.x[0], r.x[1], c3]), r.x[2]


def draw(x, cal):
    """The loop as drawn for x, solved by the field solver."""
    w = x[1] * 1e-3
    a = float(loop(x, cal)[3])
    pts = mi.loop_pts(a, w, T_GAP)
    l, r, q = mi.lq(mi.segments(pts, w))
    return dict(a=a, w=w, L=l, R=r, Q=q, C=mi.capacitance(pts, w), length=mi.length_of(pts), outline=mi.outline_of(pts, w))


def calibrate(x, sol):
    lp, cp, rp = (float(v) for v in per_length(x[1] * 1e-3))
    return np.array([sol["L"] / (lp * sol["length"]), sol["C"] / (cp * sol["length"]), sol["R"] / (rp * sol["length"])])


def vtune(x, cal, f0, s, lf=1.0, dc=0.0):
    """Tuning voltage for frequency f0 (arrays broadcast), by bisection over 0.5-4.5 V; nan outside."""
    shape = np.broadcast(f0, s).shape
    lo, hi = np.full(shape, 0.5), np.full(shape, 4.5)
    for _ in range(50):
        mid = (lo + hi) / 2
        up = np.asarray(freq(x, cal, mid, s, lf, dc)) < f0
        lo, hi = np.where(up, mid, lo), np.where(up, hi, mid)
    inside = (np.asarray(freq(x, cal, 0.5, s, lf, dc)) < f0) & (np.asarray(freq(x, cal, 4.5, s, lf, dc)) > f0)
    return np.where(inside, (lo + hi) / 2, np.nan)


def kvco(x, cal, v, s, lf=1.0, dc=0.0):
    return (np.asarray(freq(x, cal, v + 0.05, s, lf, dc)) - np.asarray(freq(x, cal, v - 0.05, s, lf, dc))) / 0.1


if __name__ == "__main__":
    lo_mhz = np.array(LO_FREQS) / 1e6
    print(f"LO frequencies: {lo_mhz[0]:.0f}-{lo_mhz[17]:.0f} MHz (channels 903-920 MHz) and {lo_mhz[18]:.0f}-{lo_mhz[-1]:.0f} MHz "
          f"(921-927 MHz); criterion 02-1: {BAND[0]/1e6:.0f}-{BAND[1]/1e6:.0f} MHz inside {V_MIN}-{V_MAX} V")
    print(f"Fixed: C1/C2 = {C1*1e12:.1f}/{C2*1e12:.1f} pF (series {C1*C2/(C1+C2)*1e12:.2f} pF), C4 = {C4*1e12:.1f} pF (trim "
          f"{C4_TRIM[0]*1e12:.1f}-{C4_TRIM[1]*1e12:.1f} pF), transistor input and pads {C_OTHER*1e12:.2f} pF; MAVR-001350 with 0.6 nH package")
    print(f"Start point: L1 {X0[0]} nH, trace {X0[1]:.2f} mm, C3 {X0[2]} pF")
    x, cal, ok_cal = X0.copy(), np.ones(3), False
    sol = draw(x, cal)
    cal = calibrate(x, sol)
    for it in range(1, 7):
        xr, ok1 = stage1(x, cal)
        if not ok1:
            print(f"Iteration {it}: no C3 inside {LB[2]}-{UB[2]} pF meets the cases")
            break
        c3 = float(E24[np.searchsorted(E24, xr[2] - 1e-6)])
        x, t = stage2(np.array([xr[0], xr[1], c3]), cal)
        sol = draw(x, cal)
        new = calibrate(x, sol)
        moved = float(np.max(np.abs(new / cal - 1)))
        print(f"Iteration {it}: C3 relaxed {xr[2]:.3f} pF -> E24 {c3:.1f} pF; loop L1 {x[0]:.3f} nH, trace {x[1]:.3f} mm, smallest "
              f"margin above the requirement {t:+.2f} MHz; field solution L1 {sol['L']*1e9:.3f} nH; calibration kL kC kR "
              f"{new[0]:.3f} {new[1]:.3f} {new[2]:.3f}, largest change {moved*100:.2f} %")
        cal = new
        if moved < 3e-3:
            ok_cal = True
            break
    m = np.asarray(_m(x, cal)[0])
    ell, c_loop, q, side = (float(v) for v in loop(x, cal))
    print(f"\nTank: L1 {x[0]:.2f} nH printed (field solution {sol['L']*1e9:.2f} nH), C3 {x[2]:.1f} pF, C4 {C4*1e12:.1f} pF, C1/C2 "
          f"{C1*1e12:.1f}/{C2*1e12:.1f} pF; C_par {(C_OTHER + c_loop/3)*1e12:.2f} pF ({C_OTHER*1e12:.2f} pF transistor and pads + a third "
          f"of the loop's {sol['C']*1e12:.2f} pF stray)")
    print(f"Loop L1: open square loop on layer 1, side {sol['a']*1e3:.2f} mm (centre line), trace {sol['w']*1e3:.2f} mm, outline "
          f"{sol['outline'][0]*1e3:.2f} x {sol['outline'][1]*1e3:.2f} mm; R {sol['R']:.3f} ohm, Q {sol['Q']:.0f} smooth, "
          f"{sol['Q']/ROUGH:.0f} with the roughness factor {ROUGH}")
    if x[1] <= LB[1] + 1e-6:
        print(f"  the trace width is at its lower bound, {LB[1]:.2f} mm: a narrower trace has less stray capacitance and so more margin, "
              f"which outweighs Q at the weight 0.01 per MHz")
    print(f"\nWindow over {V_MIN}-{V_MAX} V (margin = distance of the LO band from the window edge; required {MARGIN:.0f} MHz, "
          f"0 MHz for the two combined cases); tuning voltage and local Kvco at 888, 905, 936 and 942 MHz:")
    rows = []
    for name, (s, lf, dc, req) in zip(NAMES, CASES):
        fl, fh = float(freq(x, cal, V_MIN, s, lf, dc)), float(freq(x, cal, V_MAX, s, lf, dc))
        cols = []
        for f0 in (888e6, 905e6, 936e6, 942e6):
            v = float(vtune(x, cal, f0, s, lf, dc))
            cols.append(f"{v:.2f} V {float(kvco(x, cal, v, s, lf, dc))/1e6:4.1f}")
        rows.append([name, fl / 1e6, fh / 1e6])
        print(f"  {name:26s} {fl/1e6:6.1f}-{fh/1e6:6.1f} MHz  margins {(BAND[0]-fl)/1e6:+5.1f} / {(fh-BAND[1])/1e6:+5.1f} MHz   "
              + "  ".join(cols) + " MHz/V")
    ok_cases = bool(m.min() >= -1e-6)
    print(f"  every case keeps its required margin: {'yes' if ok_cases else 'NO'} (smallest excess {m.min():+.2f} MHz)")

    print("\nC4 that puts each combined case back in the middle (equal margins below and above):")
    ok_trim = True
    for name, (s, lf, dc, req) in zip(NAMES[7:], CASES[7:]):
        lo_c, hi_c = 0.0, 1.0e-12
        for _ in range(50):
            c4 = (lo_c + hi_c) / 2
            d = (BAND[0] - float(freq(x, cal, V_MIN, s, lf, dc, c4))) - (float(freq(x, cal, V_MAX, s, lf, dc, c4)) - BAND[1])
            lo_c, hi_c = (c4, hi_c) if d < 0 else (lo_c, c4)
        fl, fh = float(freq(x, cal, V_MIN, s, lf, dc, c4)), float(freq(x, cal, V_MAX, s, lf, dc, c4))
        inside = C4_TRIM[0] <= c4 <= C4_TRIM[1]
        ok_trim &= inside
        print(f"  {name}: C4 {c4*1e12:.2f} pF ({'inside' if inside else 'OUTSIDE'} the 0-0.5 pF trim), margins "
              f"{(BAND[0]-fl)/1e6:+.1f} / {(fh-BAND[1])/1e6:+.1f} MHz")

    print("\nInformation, not a condition (src/CLAUDE.md rule 4): varactor limits stacked on the L1 and C_par cases, C4 0.2 pF:")
    for s, sn in ((S_LO, "low"), (S_HI, "high")):
        for lf, dc, n in ((1 + L_TOL, 0, "L1 +2 %"), (1 - L_TOL, 0, "L1 -2 %"), (1, CP_TOL, "C_par +0.1 pF"), (1, -CP_TOL, "C_par -0.1 pF")):
            fl, fh = float(freq(x, cal, V_MIN, s, lf, dc)), float(freq(x, cal, V_MAX, s, lf, dc))
            print(f"  varactor {sn:4s} limit, {n:14s}: {fl/1e6:6.1f}-{fh/1e6:6.1f} MHz, margins {(BAND[0]-fl)/1e6:+5.1f} / {(fh-BAND[1])/1e6:+5.1f} MHz")

    sc = np.linspace(S_LO, S_HI, 41)
    F, S = np.meshgrid(np.array(LO_FREQS), sc, indexing="ij")
    V = vtune(x, cal, F, S)
    K = kvco(x, cal, V, S)
    vtyp = vtune(x, cal, np.array(LO_FREQS), 1.0)
    ktyp = kvco(x, cal, vtyp, 1.0)
    klc = np.array([kvco(x, cal, vtune(x, cal, np.array(LO_FREQS), 1.0, lf, dc), 1.0, lf, dc)
                    for lf, dc in ((1 + L_TOL, 0), (1 - L_TOL, 0), (1, CP_TOL), (1, -CP_TOL))])
    ok_v = bool(np.all(np.isfinite(V)) and V.min() >= V_MIN and V.max() <= V_MAX)
    print(f"\nKvco at the LO frequencies, varactor swept over its tolerance in 41 steps ({CT_05V_MIN_PF}-{CT_05V_MAX_PF} pF at 0.5 V):")
    print("  LO MHz   V typical   V over tolerance   Kvco typical   Kvco over tolerance   max/min   Kvco with L1 +-2 % or C_par +-0.1 pF")
    for i, f0 in enumerate(lo_mhz):
        if f0 in (888, 890, 895, 900, 905, 936, 938, 940, 942):
            print(f"  {f0:6.0f}   {vtyp[i]:6.2f} V    {V[i].min():.2f}-{V[i].max():.2f} V       {ktyp[i]/1e6:6.1f}         "
                  f"{K[i].min()/1e6:5.1f}-{K[i].max()/1e6:5.1f} MHz/V       {K[i].max()/K[i].min():.2f}      "
                  f"{klc[:, i].min()/1e6:5.1f}-{klc[:, i].max()/1e6:5.1f} MHz/V")
    print(f"  all {len(LO_FREQS)} LO frequencies: tuning voltage {V.min():.2f}-{V.max():.2f} V over the tolerance "
          f"({'inside' if ok_v else 'OUTSIDE'} {V_MIN}-{V_MAX} V); Kvco {K.min()/1e6:.1f}-{K.max()/1e6:.1f} MHz/V; largest spread at one "
          f"LO frequency {np.max(K.max(1)/K.min(1)):.2f} : 1")

    ok_q = sol["Q"] / ROUGH >= 60
    ok_l = abs(sol["L"] / (x[0] * 1e-9) - 1) < 5e-3
    json.dump(dict(lo_mhz=lo_mhz.tolist(), kvco_typ=ktyp.tolist(), kvco_min=K.min(1).tolist(), kvco_max=K.max(1).tolist(),
                   kvco_lc_min=klc.min(0).tolist(), kvco_lc_max=klc.max(0).tolist(), vtune_typ=vtyp.tolist(),
                   vtune=[float(V.min()), float(V.max())], window_mhz={r[0]: [r[1], r[2]] for r in rows},
                   l1_nh=float(x[0]), l1_field_nh=sol["L"] * 1e9, trace_mm=sol["w"] * 1e3, side_mm=sol["a"] * 1e3,
                   q_smooth=sol["Q"], c_loop_pf=sol["C"] * 1e12, c3_pf=float(x[2]), c4_pf=C4 * 1e12),
              open("results/vco_tank.json", "w"), indent=1)
    ok = ok_cal and ok_cases and ok_trim and ok_v and ok_q and ok_l
    print(f"\nChecks: calibration converged {ok_cal}; margins {ok_cases}; C4 trim {ok_trim}; LO frequencies inside {V_MIN}-{V_MAX} V over the "
          f"tolerance {ok_v}; Q >= 60 {ok_q}; field-solved L1 within 0.5 % of the model {ok_l}")
    print(f"RESULT: {'PASS' if ok else 'FAIL'}")
    sys.exit(0 if ok else 2)
