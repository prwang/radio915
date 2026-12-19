"""Final stage, post-processing: one step of the printed lengths and the capacitor values of both stages toward the least power from the cell, on the
stored field result of the stored design (field.py: the 21-port Z and its adjoint Jacobian dZ/dp at the 21 step frequencies). No field solution:
a readout and an optimiser, inside the 45 s of src/CLAUDE.md rule 1.

Unknowns. Lengths (field.NAMES): the five tuning lengths of PRD 05 section 4.6 (CH, T1, C2, C3, C4), the heights of the three loops LF, L2, L3 away from
the axis, the depth of the T1 fold at constant T1 length, and two of the input stage: the height of L_D and the length of the gate trace; their mesh
motion is the field layer's (field.motion). Capacitors (CAPS): CH C2 C3 C4 CB of stage 05 and C_BLK C_BYP of the input stage, the capacitor design
variables of output_network_printed.py and input_stage.py, inside their bounds there. A capacitor is a termination on top of the field's Z
(network.z_cap, continuous and differentiable in the value), so its derivative is exact and costs no field solution.
Frequencies: f0 to 7f0 of the 902, 915 and 928 MHz channels (field.FREQ); the harmonics are judged at their worst channel.
Start point: the stored design, that is the layout programs plus the field trims (src/prototypes/data/stage05_field_trim.json, input_stage_field_trim.json)
and the capacitor values of src/prototypes/data/final_stage_field_parts.json. The field result of its geometry must be stored (field.load), with its
gradient check passed. The step:
1. Check of the last step: if results/lengths.json records a step whose geometry and capacitors are the stored design, the field solved at that
   geometry is its check: adopt() against the start point it recorded (less violation is better; with none at either, less power from the cell). If it
   is not better, the start point's trims and capacitors are written back and the run stops; a later run from that same start point stops too (the
   same field result would give the same step).
2. Range of each length: the tuning bounds of PRD 05 section 4.6 for the lengths, an opening of at least 0.7 mm for a loop (section 4.3) and for
   L_D (input_stage.OPEN_MIN), the least depth of T1 (output_network_printed.T1_DEPTH_MIN), narrowed to what the layout allows (final_stage.check:
   clearances of both stages, stage 05 inside 12 x 12 mm, both stages inside 15 x 15 mm). The width of both stages is not used for the ranges of the
   gate trace and the T1 fold: it is linear in them (W_SLOPE: +1 and -2 per mm), and the step holds it at 15 mm as a condition of all unknowns
   together, so that the fold makes room for a longer gate trace.
3. Step (plan()): Z linear in the lengths, Z0 + dZ/dp p, the parts exact on top, the circuit on top exact (network.two_port), the drain on top of that by
   drain_hb.py: the least power from the cell for +28.0 dBm at the load (typical part, V_PA_NOM, 25 C board, mean of the three channels), the objective
   of output_network_printed.py, subject to the conditions it shares with that program and analyse.py (evaluate()): 2f to 7f against the mask with
   0.3 dB of margin both with the assumed harmonic currents and with the balance's own, the RDS(on)-maximum part at the lowest V_PA and a 60 C board
   inside the 6 V gate rating, battery-to-RF efficiency at least SYS-3 on each channel (with the drive the field's input network takes); and the input
   stage (network.input_j): |Gamma| <= 0.10 at RF_OUT on each channel (the GRF2013's gain, OP1dB and stability are known into 50 ohm only, there is no
   load pull), drive margin against OP1dB >= 0 at the design point (the drive the field's input network takes at the step's own operating point,
   915 MHz) and hot with V_PA low (the operating point of results/final_stage_drive.json), and the loop of the GRF2013's output and the final's input
   below 1 at the 21 frequencies (network.stability_j at the bias point; the whole sweep is analyse.py's); with the layout, the width of both stages
   (W_SLOPE). Reported, not conditions: reflection at the die, |Z(2f)|, |Z(3f)| (PRD 05, 05-4, 05-5), the network loss, the drain efficiency's
   break-even, the input match loss, the field's drive and drain_hb's against DRIVE_MAX_MW. SLSQP with the exact gradient and Jacobian (JAX through the
   parts, the 21 x 21 inversion, the circuit, the input stage and the harmonic balance). First with the capacitors continuous, from the stored design, the
   lengths inside the ranges (a length that wants to go further stops at the end of its range; if all lengths together fail the clearance check or
   the outline, the ranges are drawn in and the step made again). If no point meets every condition, the step
   is the least shortfall, then the least power from there. Then standard values one capacitor at a time (snap(): nearest to a stocked value first,
   at its nearest stocked value, every other unknown re-optimised, Z still linear in the lengths; the other neighbour too if the conditions are not
   met). Stock: stage 05's small capacitors the values with
   Murata data (src/em/cap0402/fit.json); the owner's choice: C3 2.2 pF and C4 1.8 pF, held throughout (HELD), CB, C_BLK and C_BYP 33 or 47 pF.
   Geometry checked again at the step, picture results/lengths_step.png. The step logic is tested on a synthetic 21-port built from the circuit
   models of both stages: test_step.py, test_snap.py, test_shortfall.py.
4. The step becomes the stored design: both field trims and the capacitor values are rewritten, and results/lengths.json records the start point
   (trims, capacitors, geometry key, violation, power from the cell), the step and its prediction. The field of the new geometry is solved by field.py
   (a new geometry key); its result is both the check of this step (1. on the next run) and the start of the next step. A capacitor whose value changed
   keeps the series inductance of sheet.json at its old value (network.py) until cap0402_sheet.py has solved its site with the new part.
Run: timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python lengths.py   Writes results/lengths.json and results/lengths.txt."""
import functools, json, math, os, sys, time
os.environ["OPENBLAS_NUM_THREADS"] = "1"           # before scipy loads its OpenBLAS: SLSQP's small products, threaded, spin on 24 cores and took 34 s of a dry
#                                                  run's step, single-threaded 4.9 s (19 December 2026); src/CLAUDE.md rule 8, as fem.THREADS
import numpy as np
import jax
import jax.numpy as jnp
from scipy.optimize import minimize
import network as nw
import field
from network import HERE
import drain_hb as hb
import efficiency_budget as eb
g, net = nw.g, nw.net
NAMES, LOOP, FREQ = field.NAMES, field.LOOP, field.FREQ                          # the geometric unknowns, loop of each height, the step frequencies
inp = nw.inp
KS = [1, 2, 3, 4, 5, 6, 7]
OPENING = 0.7                                                                     # least opening of a loop [mm], PRD 05 section 4.3
WIDTH = {"LF": nw.VAL["wF_mm"], "L2": nw.VAL["w2_mm"], "L3": nw.VAL["w3_mm"]}
BASE = {**{n: nw.VAL[n] for n in list(NAMES)[:5]}, **{h: nw.RES["inductors"][k]["side_mm"] for h, k in LOOP.items()},
        "hD_mm": nw.g.layout(dict())["q"]["p"], "lg_mm": nw.INP["lg_mm"], "d1_mm": nw.VAL["d1_mm"]}  # design without trim [mm]; L_D: axis to its top bar
LO = {"lH_mm": 0.3, "l1_mm": nw.VAL["l1_mm"] - 2 * (nw.VAL["d1_mm"] - net.T1_DEPTH_MIN), "l2_mm": 0.3, "l3_mm": 0.3, "l4_mm": 0.3, **{h: OPENING + 2 * WIDTH[k] for h, k in LOOP.items()},
      "hD_mm": inp.OPEN_MIN + nw.INP["wD_mm"], "lg_mm": 0.3, "d1_mm": net.T1_DEPTH_MIN}          # least length, height or depth
HI = {"lH_mm": 2.0, "l1_mm": 2.0, "l2_mm": 2.0, "l3_mm": 2.0, "l4_mm": 2.0, **{h: 4.0 for h in LOOP}, "hD_mm": 4.0, "lg_mm": 2.0, "d1_mm": 2.0}   # greatest increase: section 4.6; loops, L_D, gate trace, T1 fold: the layout decides
# Width of both stages: the gate trace widens it by its change (the input stage moves to -x), the T1 fold narrows it by twice its change (node A and all of
# stage 05 beyond it move to -x). The range of the gate trace leaves this outline to the step, which holds it as a linear condition (step()).
W_SLOPE = {"lg_mm": 1.0, "d1_mm": -2.0}
TRIM = {**{n: os.path.join(g.ROOT, "prototypes/data/stage05_field_trim.json") for n in g.S05_NAMES}, **{n: inp.TRIM_B for n in g.INP_NAMES}}
START = np.array([g.trim()[n] for n in NAMES])                                    # the stored design: where the last adopted step ended
MARGIN = 0.3                                                                      # dB on every harmonic that a step aims at: the error of the linear model and of the mesh
N = len(NAMES)
OUT = os.path.join(HERE, "results/lengths.json")
LINES = []


def say(s=""):
    print(s, flush=True)
    LINES.append(s)


# ---------------------------------------------------------------- the step's model, in JAX: Z linear in the lengths, the parts exact, the circuit on top exact, the drain by drain_hb
FJ = jnp.asarray(FREQ) * 1e9
CAPS = ["CH", "C2", "C3", "C4", "CB", "C_BLK", "C_BYP"]                                  # capacitor unknowns [pF]: the design variables of both design programs
NC = len(CAPS)
C_START = np.array([nw.SITES[n] for n in CAPS])                                         # the stored design's values (final_stage.field_parts)
_BOUND = [(net.LO, net.HI, net.NAMES.index(n + "_pF")) for n in CAPS[:5]] + [(inp.LOB, inp.HIB, inp.NB.index(k)) for k in ("Cblk_pF", "Cbyp_pF")]
C_LO, C_HI = np.array([a[i] for a, b, i in _BOUND]), np.array([b[i] for a, b, i in _BOUND])  # the design programs' bounds [pF]
# what can be bought: stage 05's small capacitors the fitted Murata values (src/em/cap0402/fit.json, the stocked list output_network_printed.E24S) inside
# their bounds
STOCK = {n: [v for v in nw.FITTED if lo - 1e-9 <= v <= hi + 1e-9] for n, lo, hi in zip(CAPS, C_LO, C_HI) if n in ("CH", "C2")}
# the owner's choice (19 December 2026): C3 2.2 pF and C4 1.8 pF fixed; every large capacitor (CB, C_BLK, C_BYP) 33 or 47 pF, the copper carries the rest
STOCK.update(C3=[2.2], C4=[1.8], **{n: [33.0, 47.0] for n in ("CB", "C_BLK", "C_BYP")})
HELD = {i: STOCK[n][0] for i, n in enumerate(CAPS) if len(STOCK[n]) == 1}           # a capacitor with one value (C3, C4) is held there
_CI = [nw.PORTS[2:].index(n) for n in CAPS]
ZC0 = np.array([nw.terms(f * 1e9) for f in FREQ])                                       # the terminations at the stored design, at the 21 frequencies
I0 = [7 * i for i in range(3)]                                                           # f0 of each channel in FREQ
GM, GDS = nw.bias_point()
CASE_D, CASE_H = nw.CASES[0][1], nw.CASES[-1][1]                                         # drive cases: design point, hot with V_PA low (input_stage.I_DRV_MA)
OP1 = jnp.asarray([inp.op1(i) for i in inp.I_DRV_MA])
S22_GRF = jnp.asarray(nw.grf_s22_max(np.array(FREQ) * 1e9))                              # the driver's output reflection, largest of its bias sets
LIMS, IK = jnp.asarray([lim for k, r, lim in net.LIMITS]), jnp.asarray([r for k, r, lim in net.LIMITS])
DRIVE_MAX = jnp.asarray(nw.RES["drive_max_mw"]) * 1e-3                             # the design program's drive limit [W], 915, 902, 928 MHz
CH = [f"{c / 1e6:.0f} MHz" for c in nw.CHANNELS]
COND = ([f"{k}f {c}" for c in CH for k in KS[1:]] + [f"{k}f balance {c}" for c in CH for k in KS[1:]] + ["gate rating " + c for c in CH]
        + ["battery-to-RF " + c for c in CH] + ["RF_OUT Gamma " + c for c in CH] + ["drive margin design point", "drive margin hot case"] + [f"loop {f:.3f}" for f in FREQ])
GROUPS = ([f"{k}f" for k in KS[1:]] + [f"{k}f balance" for k in KS[1:]] + ["gate rating", "battery-to-RF", "RF_OUT Gamma", "drive margin", "loop"])


def caps(x):
    """Capacitor values [pF] of the unknowns x (the lengths [mm], then the logarithm of each value over its stored value)."""
    return C_START * jnp.exp(x[N:])


def zc_of(c):
    """The terminations of PORTS[2:] at the 21 frequencies with the capacitor values c [pF] (CAPS order) in place of the stored ones (JAX)."""
    col = jnp.stack([jnp.stack([nw.z_cap(n, f * 1e9, c[i]) for f in FREQ]) for i, n in enumerate(CAPS)], axis=1)
    return jnp.asarray(ZC0).at[:, jnp.asarray(_CI)].set(col)


def met(z, c=C_START):
    zc = np.asarray(zc_of(jnp.asarray(c)))
    q = [nw.quantities(nw.two_port(zz, f * 1e9, t), f * 1e9) for zz, f, t in zip(z, FREQ, zc)]
    return nw.band_metrics({ch: dict(zip(KS, q[7 * i:7 * i + 7])) for i, ch in enumerate(nw.CHANNELS)})


def view(zz, zc):
    """From the 21-port Z and the terminations at the 21 frequencies: Z at the intrinsic drain and power at the load per A^2 (channels x f0..7f0), loss
    at f0 per channel."""
    m = jax.vmap(nw.two_port)(zz, FJ, zc)
    zp, vi, loss, pl = jax.vmap(nw.quantities_j)(m, FJ)
    return vi.reshape(3, 7), pl.reshape(3, 7), loss.reshape(3, 7)[:, 0]


def input_view(zz, zc):
    """Input stage from the 21-port Z and the terminations at the 21 frequencies: |Gamma| at RF_OUT and match loss at f0 of each channel (design case),
    the drive [W] at 915 MHz of the hot case with V_PA low (its operating point from results/final_stage_drive.json; the design point's drive is the
    step's own, evaluate()), and at every frequency the loop of the GRF2013's output and the final's input, |S22_GRF| |S11| (bias point)."""
    i0 = jnp.array(I0)
    gam, _, loss, _, _ = jax.vmap(nw.input_j, in_axes=(0, 0, 0, None, None, None))(zz[i0], FJ[i0], zc[i0], CASE_D["c_in"], CASE_D["q1"], CASE_D["i1"])
    hot = nw.input_j(zz[0], FJ[0], zc[0], **CASE_H)[3]
    loop = jnp.abs(jax.vmap(nw.stability_j, in_axes=(0, 0, 0, None, None))(zz, FJ, zc, GM, GDS)[4]) * S22_GRF
    return gam, loss, hot, loop


def evaluate(zz, zc, margin):
    """Conditions as margins (>= 0 when met; 1 = clearly wrong, as in the violation measure), the objective [mW] and the drain's operating points.
    Conditions, the same as output_network_printed.py's and analyse.py's: the mask on all three channels with the assumed harmonic currents and with the
    balance's own (margin [dB] asked of every harmonic), the sizing case inside the 6 V gate rating (+28.0 dBm at the load reached with at most 6 V
    peak), and battery-to-RF efficiency at least SYS-3 (efficiency_budget.SYS3_MIN) on each channel: +28.0 dBm at the load over the power from the
    cell, the drain's DC power through the VRM read at 3.7 V plus the overhead of efficiency_budget.py with the driver at the design's quiescent
    current (network.battery_to_rf, which also gives the drive the field's input network takes, reported); and the input stage, where the GRF2013's data are into 50 ohm only (no
    load pull): |Gamma| at RF_OUT at most 0.10 on each channel, the drive margin against its OP1dB at least 0 (field, network.input_j), the loop of the
    driver's output and the final's input below 1. Not conditions, reported only: reflection at the die, |Z(2f)|, |Z(3f)|, the network loss, the
    drain efficiency's break-even, the input match loss, the field's drive and drain_hb's against DRIVE_MAX_MW."""
    vi, pl, loss = view(zz, zc)
    gam, mloss, hot, loop = input_view(zz, zc)
    op = jax.vmap(hb._point, in_axes=(0, 0, 0, None))(vi, pl, net._HB_P, hb.U0)
    n = len(net.SIZING_CASES)
    rail = jax.vmap(hb._point, in_axes=(0, 0, 0, None))(jnp.tile(vi, (n, 1)), jnp.tile(pl, (n, 1)), net._RAIL_P, hb.U0)
    clamp = jnp.minimum(1.0, (jnp.abs(vi[:, :1]) / 3) / (IK * jnp.abs(vi[:, 1:])))
    hd = 20 * jnp.log10(IK * clamp) + 10 * jnp.log10(pl[:, 1:] / pl[:, :1])
    i0 = jnp.array(I0)
    batt, drv = jax.vmap(nw.battery_to_rf)(zz[i0], FJ[i0], zc[i0], op["p_dc"], op["p_load"], op["q1"], op["amp"], op["p_ls"])
    op = dict(op, drive_field=drv, batt=batt)
    drive = jnp.stack([drv[0], hot])                                      # the design point's drive: the step's own operating point at 915 MHz, the field's input network
    m = jnp.concatenate([((LIMS - margin - hd) / 3).ravel(), ((LIMS - margin - op["hd"]) / 3).ravel(), 10 * jnp.log10(rail["p_load"] / net.P_ANT_MIN) / 0.3,
                         (batt - eb.SYS3_MIN) / 0.01, (inp.GAMMA_MAX - gam) / 0.1, (OP1 - 10 * jnp.log10(drive * 1e3)) / 0.3, (1 - loop) / 0.2])
    return m, jnp.mean(op["cell_mw"]), op, jnp.maximum(op["residual"].max(), rail["residual"].max())


_evaluate = jax.jit(evaluate)
lin = lambda z, dz, p: z + jnp.einsum("p,kpij->kij", p, dz)
model = lambda x, z, dz: evaluate(lin(z, dz, x[:N]), zc_of(caps(x)), MARGIN)
_fgc = jax.jit(lambda x, z, dz: (lambda r: (r[0][0], r[1], r[0][1]))(jax.value_and_grad(lambda x_: model(x_, z, dz)[1::-1], has_aux=True)(x)))   # objective [mW], its gradient, conditions: one balance
_conj = jax.jit(jax.jacfwd(lambda x, z, dz: model(x, z, dz)[0]))
_short = jax.jit(jax.value_and_grad(lambda x, z, dz: jnp.sum(jnp.minimum(model(x, z, dz)[0], 0.0) ** 2)))


ADOPT_TOL = 1e-4                                                                  # violation counted as none: 0.003 dB of drive or of load power, 0.01 point of efficiency


def conditions(z, c=C_START, margin=0.0):
    """Margins, power from the cell [mW] and operating points for the 21-port Z (21 frequencies) with the capacitor values c [pF]; None if the harmonic
    balance has no solution there (+28.0 dBm out of reach of the network: a linear model far from its start can give such a Z)."""
    m, cell, op, res = _evaluate(jnp.asarray(z), zc_of(jnp.asarray(c)), margin)
    if not float(res) < hb.TOL_A:
        return None
    return np.asarray(m), float(cell), jax.tree_util.tree_map(np.asarray, op)


def violation(z, c=C_START):
    """Sum of squared violations of the conditions (no margin), and by group; nan if the balance has no solution there."""
    q = conditions(z, c)
    if q is None:
        return float("nan"), {gr: float("nan") for gr in GROUPS}
    v = np.minimum(q[0], 0.0) ** 2
    return float(v.sum()), {gr: float(sum(s for c_, s in zip(COND, v) if c_.rsplit(" ", 2)[0] == gr or c_ == gr)) for gr in GROUPS}


def step(z, dz, lo, hi, start=None, fixed=None):
    """The step: least power from the cell (the design program's objective), Z linear in the lengths, the parts exact, subject to the conditions with
    MARGIN on every harmonic; SLSQP with the exact gradient and Jacobian through the parts, the circuit and the harmonic balance (JAX). Unknowns x: the
    lengths [mm], then ln(c / C_START) of each capacitor, inside the design programs' bounds. The lengths inside their ranges lo, hi, and all of them
    together inside the clearance check, the outline and the width of both stages (width_both, a linear condition of the step); the ranges hold for one unknown alone, so if the step fails that check the ranges of the lengths on the side they moved are drawn in to 0.8 of it and the
    step is made again. Each try: L-BFGS-B to the least squared shortfall of the conditions (it stays at the start if that meets them), then SLSQP to
    the least power from there; SLSQP's point is kept unless it falls short of the conditions by more than the first. fixed: {capacitor index: value
    [pF]} held, besides HELD. start: the start of the optimiser (default the stored design).
    Returns the unknowns and the ranges of the lengths as drawn in (lo, hi unchanged if the first step passed the layout check)."""
    z, dz = jnp.asarray(z), jnp.asarray(dz)
    lo_ = np.r_[np.array(lo, float), np.log(C_LO / C_START)]
    hi_ = np.r_[np.array(hi, float), np.log(C_HI / C_START)]
    gw = np.zeros(N + NC)                                                 # the width of both stages, linear in the unknowns of W_SLOPE
    for n, k in W_SLOPE.items():
        gw[list(NAMES).index(n)] = -k
    for i, v in {**HELD, **(fixed or {})}.items():
        lo_[N + i] = hi_[N + i] = math.log(v / C_START[i])
    x0 = np.zeros(N + NC) if start is None else np.array(start, float)

    memo = {}

    def fgc(x):                                                           # objective, gradient and conditions at x: one evaluation for SLSQP's f and con
        k = x.tobytes()
        if k not in memo:
            memo.clear()
            v, g, c = _fgc(jnp.asarray(x), z, dz)
            memo[k] = (float(v) * 1e-3, np.asarray(g) * 1e-3, np.asarray(c))     # in W: steps of the size of the conditions
        return memo[k]
    f = lambda x: fgc(x)[:2]
    con = lambda x: fgc(x)[2]
    conj = lambda x: np.asarray(_conj(jnp.asarray(x), z, dz))

    def short(x):                                                         # squared shortfall of the conditions with MARGIN and of the outline width,
        v, g = _short(jnp.asarray(x), z, dz)                              # and its exact gradient
        e = max(0.0, width_both(x) - inp.OUTLINE) / W_UNIT
        return float(v) + e * e, np.asarray(g) - 2 * e / W_UNIT * gw         # gw: the gradient of 15 mm less the width

    def near_enough(intermediate_result):                                 # the squared shortfall vanishes slowly near zero: a hundredth of ADOPT_TOL is
        if intermediate_result.fun < 0.01 * ADOPT_TOL:                     # close enough for SLSQP to start from
            raise StopIteration
    for _ in range(8):
        x0 = np.where(lo_ == hi_, lo_, np.clip(x0, lo_ + 1e-9, hi_ - 1e-9))
        # the least shortfall of the conditions inside the bounds (none if the start meets them), then the least power from there; if no point that meets
        # every condition is found, the one with the least shortfall
        q = minimize(short, x0, jac=True, method="L-BFGS-B", bounds=list(zip(lo_, hi_)), options=dict(maxiter=500), callback=near_enough).x
        w_max = max(inp.OUTLINE, width_both(q))                           # the width the least shortfall reached, if the outline is out of reach
        cons = [dict(type="ineq", fun=con, jac=conj), dict(type="ineq", fun=lambda x_: np.array([w_max - width_both(x_)]), jac=lambda x_: gw[None, :])]
        r = minimize(f, q, jac=True, method="SLSQP", bounds=list(zip(lo_, hi_)), options=dict(maxiter=300, ftol=1e-6), constraints=cons)
        x = r.x if np.all(np.isfinite(con(r.x))) and short(r.x)[0] <= max(short(q)[0], ADOPT_TOL) else q
        _, bad, size, _ = geometry(x[:N])
        if not bad and inside(size):
            return x, lo_[:N], hi_[:N]
        p = x[:N]
        hi_[:N], lo_[:N] = np.where(p > 0, np.minimum(hi_[:N], 0.8 * p), hi_[:N]), np.where(p < 0, np.maximum(lo_[:N], 0.8 * p), lo_[:N])
        x0 = np.r_[0.8 * p, x[N:]]
    return x, lo_[:N], hi_[:N]


def rank(x, z, dz):
    """(shortfall of the conditions with MARGIN, counted as none below ADOPT_TOL; power from the cell [mW]) at x: the order of two steps."""
    v, _, c = _fgc(jnp.asarray(x), jnp.asarray(z), jnp.asarray(dz))
    s = float(np.sum(np.minimum(np.asarray(c), 0.0) ** 2)) + outline_violation(x)
    return (s if s > ADOPT_TOL else 0.0, float(v))


def snap(z, dz, x, lo, hi):
    """Standard values, one capacitor at a time (the only list scan, src/CLAUDE.md rule 2; as input_stage.snap_caps): the capacitor nearest to a value
    of its STOCK is fixed first, at its nearest stocked value, with every remaining unknown (the lengths inside their ranges, the capacitors not yet
    fixed) re-optimised by step(), Z still linear in the lengths; if that does not meet every condition, the stocked value on the other side is tried
    too and the better by rank() is kept. lo, hi: the ranges of the lengths as the step before drew them in, carried on from step to step.
    Returns the unknowns and the choices [(name, continuous value, value taken)]."""
    x, fixed, log = np.array(x, float), dict(HELD), []
    while len(fixed) < NC:
        c = np.asarray(caps(jnp.asarray(x)))
        dist = lambda j: min(abs(math.log(v / c[j])) for v in STOCK[CAPS[j]])
        i = min((j for j in range(NC) if j not in fixed), key=dist)
        st = STOCK[CAPS[i]]
        pair = {max([v for v in st if v <= c[i]], default=st[0]), min([v for v in st if v >= c[i]], default=st[-1])}
        best = None
        for v in sorted(pair, key=lambda v: abs(math.log(v / c[i]))):        # the nearest stocked value, else its other neighbour as well
            trial, lo_, hi_ = step(z, dz, lo, hi, start=x, fixed={**fixed, i: v})
            r = rank(trial, z, dz)
            if best is None or r < best[0]:
                best = (r, trial, v, lo_, hi_)
            if r[0] == 0.0:
                break
        fixed[i], x, lo, hi = best[2], best[1], best[3], best[4]
        log.append((CAPS[i], float(c[i]), best[2]))
    return x, log


def plan(z, dz, lo, hi):
    """The whole step on a solved Z and its gradient: the step inside the ranges with the capacitors continuous, from the stored design, then the step
    with standard capacitors (snap, from the first). Returns the two unknown vectors and snap's choices."""
    xc, lo_, hi_ = step(z, dz, lo, hi)
    xs, log = snap(z, dz, xc, lo_, hi_)
    return xc, xs, log


def ranges():
    """Least and greatest change of each unknown alone from the start point: the bounds of LO and HI, narrowed by bisection to what passes the
    clearance check and the outline; for the unknowns of W_SLOPE the width of both stages is left to the step's linear condition (width_both)."""
    lo, hi, why = [], [], []
    for i, n in enumerate(NAMES):
        ends = []
        for end, tune in ((-1, LO[n] - BASE[n] - START[i]), (1, HI[n] - START[i])):
            def ok(d):
                _, bad, (s5, sa), fits = geometry(np.eye(N)[i] * d)
                return not bad and inside((s5, sa))
            if ok(tune):
                ends.append((tune, "tuning bound"))
                continue
            a, b = 0.0, tune
            while abs(b - a) > 1e-3:
                c = (a + b) / 2
                a, b = (c, b) if ok(c) else (a, c)
            ends.append((a, "clearance or outline"))
        lo.append(ends[0][0]); hi.append(ends[1][0]); why.append((ends[0][1], ends[1][1]))
    return np.array(lo), np.array(hi), why


@functools.lru_cache(None)
@functools.lru_cache
def width0():
    """Width of both stages at the start point [mm]."""
    return geometry(np.zeros(N))[2][1][0]


W_UNIT = 0.3                                                                      # mm of outline width over 15 mm counted as 1 (clearly wrong)


def inside(size):
    """Stage 05 inside 12 x 12 mm and both stages (with J1) at most 15 mm high; their width is the step's linear condition (width_both)."""
    return max(size[0]) <= net.OUTLINE + 1e-6 and size[1][1] <= inp.OUTLINE + 1e-6


def outline_violation(x):
    """Squared shortfall of the width of both stages (with J1) against 15 mm, in units of W_UNIT."""
    return (max(0.0, width_both(x) - inp.OUTLINE) / W_UNIT) ** 2


def width_both(x):
    """Width of both stages [mm] for the unknowns x: exact for the unknowns of W_SLOPE (rigid moves), the only ones whose ranges leave it open."""
    return width0() + sum(k * x[list(NAMES).index(n)] for n, k in W_SLOPE.items())


def geometry(p):
    """Layout of both stages at the start point moved by p (final_stage.check): clearance violations, outlines [mm] of stage 05 and of both stages,
    whether inside 12 x 12 mm and 15 x 15 mm."""
    lay = g.layout(dict(zip(NAMES, START + p)))
    bad, s5, sa, fits = g.check(lay)
    return lay, bad, (s5, sa), fits


def picture(lay0, lay, p, bad, size, fname):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as Poly
    fig, ax = plt.subplots(figsize=(13, 11))
    for q in lay["copper"].geoms:
        ax.add_patch(Poly(np.array(q.exterior.coords), fc="#c9853a", ec="#6b4415", lw=0.5))
    for q in lay0["copper"].geoms:
        ax.add_patch(Poly(np.array(q.exterior.coords), fc="none", ec="k", ls="--", lw=0.8))
    for x, y in lay["vias"]:
        ax.add_patch(plt.Circle((x, y), g.PAR["via_drill_mm"] / 2, fc="w", ec="k", lw=0.8))
    for i, (nm, n) in enumerate(NAMES.items()):
        if nm in LOOP:
            b = lay["shapes"][LOOP[nm]].bounds
            c = ((b[0] + b[2]) / 2, b[3] + 0.15 if LOOP[nm] == "LF" else b[1] - 0.5)
        elif n == "T1":
            a = lay["shapes"]["node A"].centroid
            c = (a.x - 1.2, a.y + 0.9)
        elif nm == "hD_mm":
            b = lay["input"]["VDD island"][0].bounds
            c = (b[0] - 0.3, b[1] - 0.6)
        elif nm == "lg_mm":
            c = (-3.0, 0.5)
        elif nm == "d1_mm":
            c = (2.0, -2.0)
        else:
            q = lay["shapes"][f"{n} ground land"].centroid
            c = (q.x + 0.8, q.y - 0.1)
        ax.text(*c, f"{n} {p[i]:+.3f} mm", fontsize=9, color="#06c", ha="center" if nm in LOOP else "left")
    for i, (a1, b1, d) in enumerate(bad):
        ax.text(-4, 8.5 + 0.4 * i, f"CLEARANCE: {a1} to {b1}: {d:.3f} mm", color="r")
    ax.set_title(f"Both stages after the step (copper; labels: the step) over the start point (dashed). Clearance: {'no violation' if not bad else 'VIOLATION'}; "
                 f"stage 05 {size[0][0]:.2f} x {size[0][1]:.2f} mm, both stages {size[1][0]:.2f} x {size[1][1]:.2f} mm", fontsize=10)
    ax.set_aspect("equal"); ax.set_xlim(-5, lay["x_edge"] + 0.5); ax.set_ylim(-6, 9 + 0.4 * len(bad)); ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    fig.tight_layout(); fig.savefig(fname, dpi=130); plt.close(fig)


def efficiency_rows(zs):
    """The objective and the drain for each solved or predicted Z with its capacitor values (zs: name, Z, values): power from the cell (mean of the
    channels); per channel battery-to-RF (the condition), drain efficiency, the drive the field's input network takes, power at the load at 6 V gate in
    the sizing case; information: the field's drive and drain_hb's (0.3 dB match loss assumed) against DRIVE_MAX_MW, the drain efficiency against its
    break-even."""
    out = []
    say(f"\nEfficiency (drain_hb.py, typical part, {hb.V_PA_NOM:.2f} V, 25 C, +28.0 dBm at the load), channels " + ", ".join(CH) + f"; condition: battery-to-RF at least "
        f"{eb.SYS3_MIN * 100:.0f} % (SYS-3). Information: drain efficiency break-even {net.ETA_D_MIN*100:.2f} %, the field's drive and drain_hb's (0.3 dB match loss "
        "assumed) against DRIVE_MAX_MW " + ", ".join(f"{float(q)*1e3:.2f}" for q in DRIVE_MAX) + " mW")
    say(f"  {'':34s}  from the cell   battery-to-RF %          drain efficiency %       drive mW (field)       drive mW (drain_hb)    "
        "load power at 6 V gate, sizing case, dB over +28.0 dBm")
    for name, q, cv in zs:
        c = conditions(q, cv)
        if c is None:
            out.append(dict(row=name, cell_mw=float("nan")))
            say(f"  {name:34s}  no harmonic balance there (+28.0 dBm out of reach)")
            continue
        m, cell, op = c
        rail = m[COND.index("gate rating " + CH[0]):][:3] * 0.3
        out.append(dict(row=name, cell_mw=cell, battery_to_rf=op["batt"].tolist(), eta_d=op["eta_d"].tolist(), drive_field_mw=(op["drive_field"] * 1e3).tolist(),
                        drive_hb_mw=(op["drive"] * 1e3).tolist(), rail_db=rail.tolist()))
        say(f"  {name:34s}  {cell:8.1f} mW   " + " ".join(f"{e*100:6.2f}" for e in op["batt"]) + "   " + " ".join(f"{e*100:6.2f}" for e in op["eta_d"])
            + "   " + " ".join(f"{d*1e3:6.2f}" for d in op["drive_field"]) + "   " + " ".join(f"{d*1e3:6.2f}" for d in op["drive"])
            + "   " + " ".join(f"{r:+6.2f}" for r in rail))
    return out


def input_table(zs):
    """The input stage for each solved or predicted Z with its capacitor values (zs: name, Z, values): |Gamma| at RF_OUT and match loss per channel,
    drive margin, the largest loop of the driver's output and the final's input at the 21 frequencies."""
    say(f"\nInput stage (network.input_j; conditions |Gamma| {inp.GAMMA_MAX} (the GRF2013's data are into 50 ohm), drive margin >= 0 dB, loop |S22 S11| < 1; "
        f"information: match loss, {inp.LOSS_LIMIT_DB} dB assumed by drain_hb's drive), channels " + ", ".join(CH))
    say(f"  {'':34s}  |Gamma| at RF_OUT        match loss dB           drive margin dB (design, hot)   largest loop")
    for name, q, cv in zs:
        gam, loss, hot, loop = (np.asarray(v) for v in input_view(jnp.asarray(q), zc_of(jnp.asarray(cv))))
        c = conditions(q, cv)
        drive = [c[2]["drive_field"][0] if c else float("nan"), float(hot)]
        say(f"  {name:34s}  " + " ".join(f"{v:6.3f}" for v in gam) + "    " + " ".join(f"{v:6.3f}" for v in loss) + "    "
            + " ".join(f"{float(o) - 10 * math.log10(d * 1e3):+6.2f}" for o, d in zip(OP1, drive)) + f"            {loop.max():6.3f}")


def adopt(start, new):
    """Adopt the solved step: (violation, power from the cell) of the start point and of the step on the rebuilt mesh. Less violation is better;
    with no violation at either (below ADOPT_TOL), less power from the cell is better. A step with no harmonic balance is not adopted."""
    (v0, p0), (v1, p1) = start, new
    if not np.isfinite(v1) or not np.isfinite(p1):
        return False
    return v1 < v0 - ADOPT_TOL or (v1 <= ADOPT_TOL and v0 <= ADOPT_TOL and p1 < p0)


def table(rows):
    keys = list(rows[0][1])
    say(f"  {'':34s}" + "".join(f"{k:>11s}" for k in keys) + f"{'violation':>11s}")
    for name, r, c in rows:
        say(f"  {name:34s}" + "".join(f"{r[k][0]:11.4g}" for k in keys) + f"{c:11.3f}")
    say(f"  {'limit':34s}" + "".join(f"{rows[0][1][k][1]:11.4g}" for k in keys))


def report(zs):
    """Every condition for each solved or predicted Z with its capacitor values (zs: name, Z, values [pF]): stage 05, efficiency, input stage, and
    the squared violations by group. Returns the rows (name, metrics, violation) and the efficiency rows."""
    say("\nCapacitors (pF): " + ", ".join(CAPS))
    for name, q, cv in zs:
        say(f"  {name:34s}" + "".join(f"{v:8.3g}" for v in cv))
    rows = [(name, met(q, cv), violation(q, cv)[0]) for name, q, cv in zs]
    say("\nStage 05, information rows (not conditions): reflection at the die, |Z| at 2f and 3f in ohm, loss dB at 915 MHz; the mask (conditions): harmonics at "
        "the load dBc, the worst channel, assumed currents; and the sum of squared violations of the conditions")
    table(rows)
    eff = efficiency_rows(zs)
    input_table(zs)
    say("\nSquared violations by condition (1 = clearly wrong: a harmonic 3 dB over, the load power at 6 V gate 0.3 dB short, battery-to-RF 1 point under\n"
        "SYS-3; |Gamma| at RF_OUT 0.1 over, the drive margin 0.3 dB short, the loop 0.2 over 1)")
    say(f"  {'':34s}" + "".join(f"{k[:11]:>12s}" for k in GROUPS))
    for name, q, cv in zs:
        say(f"  {name:34s}" + "".join(f"{v:12.3f}" for v in violation(q, cv)[1].values()))
    return rows, eff


def main():
    t0 = time.time()
    lay0 = g.layout()
    key = field.geometry_key(lay0)
    fr = field.load(lay0)
    z, dz = np.asarray(fr["z_step"]), np.asarray(fr["dz"])
    say("Start point (mm, against the layout programs; the stored field trims): " + ", ".join(f"{n} {v:+.3f}" for n, v in zip(NAMES.values(), START)))
    say(f"Field result of its geometry {key}: {fr['tets']} tetrahedra, {fr['ndof']} unknowns, order {field.ORDER}, adaption "
        f"{'converged' if fr['converged'] else 'NOT converged'}; gradient check at {fr['f_check']:.3f} GHz, largest error {max(fr['gradient_check']):.1e}")
    if max(fr["gradient_check"]) >= 0.01:
        sys.exit("GRADIENT CHECK FAIL in the stored field result: no step on it")
    c_start = conditions(z)
    if c_start is None:
        sys.exit("harmonic balance has no solution at the start point: +28.0 dBm is out of reach of the solved network")
    r0, (c0, _), cell0 = met(z), violation(z), c_start[1]
    c0 += outline_violation(np.zeros(N + NC))                            # the outline width counts in the violation (both stages with J1)
    caps_of = lambda c: {n: float(v) for n, v in zip(CAPS, c)}
    last = json.load(open(OUT)) if os.path.isfile(OUT) else {}
    if "rejected" in last and last["start"]["geometry"] == key and all(abs(last["start"]["capacitors_pf"][n] - v) < 1e-9 for n, v in caps_of(C_START).items()):
        sys.exit("The step from this start point was solved and rejected (results/lengths.json): the same field result would give the same step. "
                 "No step until the start point, its field result or the step's model changes.")
    if last.get("point", {}).get("geometry") == key and all(abs(last["point"]["capacitors_pf"][n] - v) < 1e-9 for n, v in caps_of(C_START).items()):
        s0, pr = last["start"], last["predicted"]
        better = adopt((s0["violation"], s0["cell_mw"]), (c0, cell0))
        say(f"\nCheck of the last step on the field solved at its geometry: violation {c0:.3f} (predicted {pr['violation']:.3f}, start {s0['violation']:.3f}), "
            f"power from the cell {cell0:.1f} mW (predicted {pr['cell_mw']:.1f}, start {s0['cell_mw']:.1f})")
        if not better:
            write_design(s0["trims_mm"], s0["capacitors_pf"])
            json.dump(dict(last, rejected=dict(violation=c0, cell_mw=cell0)), open(OUT, "w"), indent=1)
            say("STEP REJECTED: not better than its start point (violation first, then power from the cell); the start point's trims and capacitors are "
                f"the stored design again (its field result: geometry {s0['geometry']})")
            open(os.path.join(HERE, "results/lengths.txt"), "w").write("\n".join(LINES) + "\n")
            sys.exit(2)
        say("STEP CONFIRMED: the step is the stored design")

    say("\nEffect of +0.1 mm on each unknown alone, from the gradient")
    sens = {}
    for i, n in enumerate(NAMES.values()):
        q = met(z + 0.1 * dz[:, i])
        cq = conditions(z + 0.1 * dz[:, i])
        sens[n] = {**{k: q[k][0] - r0[k][0] for k in r0}, "cell mW": cq[1] - cell0 if cq else float("nan")}
        say(f"  {n}: " + "  ".join(f"{k} {v:+.3g}" for k, v in sens[n].items()))

    lo, hi, why = ranges()
    say("\nRange of each length (mm, change from the start point), and what ends it")
    for n, a, b, (wa, wb) in zip(NAMES.values(), lo, hi, why):
        say(f"  {n}: {a:+.3f} ({wa}) to {b:+.3f} ({wb})")
    say("Capacitors (pF): " + ", ".join(f"{n} {c:g} ({a:g} to {b:g}; stock {', '.join(f'{v:g}' for v in STOCK[n])})" for n, c, a, b in zip(CAPS, C_START, C_LO, C_HI)))
    xc, xs, log = plan(z, dz, lo, hi)
    p, cs = xs[:N], np.asarray(caps(jnp.asarray(xs)))
    lin_ = lambda q: np.asarray(lin(jnp.asarray(z), jnp.asarray(dz), jnp.asarray(q)))
    say("Step inside the ranges, capacitors continuous: " + steps_line(xc))
    say("Standard capacitors, one at a time: " + "; ".join(f"{n} {a:.3f} -> {b:g} pF" for n, a, b in log))
    at = [n for n, v, a, b in zip(NAMES.values(), p, lo, hi) if min(v - a, b - v) < 2e-3]
    say("Step taken: " + steps_line(xs) + "; length at the end of its range: " + (", ".join(at) or "none"))
    lay, bad, size, fits = geometry(p)
    say(f"Geometry at the step: clearance at {net.MIN} mm " + ("no violation" if not bad else "VIOLATION: " + "; ".join(f"{a} -- {b} {d:.3f} mm" for a, b, d in bad))
        + f"; stage 05 {size[0][0]:.2f} x {size[0][1]:.2f} mm, both stages with J1 {size[1][0]:.2f} x {size[1][1]:.2f} mm (start {width0():.2f} mm wide) "
        + ("inside 12 x 12 and 15 x 15 mm" if fits else "OUTSIDE 12 x 12 or 15 x 15 mm"))
    picture(lay0, lay, p, bad, size, os.path.join(HERE, "results/lengths_step.png"))
    say("Picture: results/lengths_step.png")
    if bad or not inside(size):
        sys.exit(2)
    zs = [("start point (field)", z, C_START), ("step, predicted", lin_(p), cs), ("step, capacitors continuous, predicted", lin_(xc[:N]), np.asarray(caps(jnp.asarray(xc))))]
    rows, eff = report(zs)
    trims = dict(zip(NAMES, (START + p).tolist()))
    moves = np.abs(p).max() > 1e-6 or np.abs(cs - C_START).max() > 1e-9
    if moves:
        write_design(trims, caps_of(cs))
        say(f"\nThe step is the stored design now (data/stage05_field_trim.json, data/input_stage_field_trim.json, data/final_stage_field_parts.json), geometry "
            f"{field.geometry_key(lay)}: solve its field (field.py), then run this program again: the field there checks the step and starts the next one")
    else:
        say("\nNO STEP: the start point is where the step ends")
    say(f"\nWhole run {time.time() - t0:.0f} s")
    open(os.path.join(HERE, "results/lengths.txt"), "w").write("\n".join(LINES) + "\n")
    json.dump(dict(design_mm={n: BASE[k] for k, n in NAMES.items()},
                   start=dict(trims_mm=dict(zip(NAMES, START.tolist())), capacitors_pf=caps_of(C_START), geometry=key, violation=c0, cell_mw=cell0),
                   **(dict(point=dict(trims_mm=trims, capacitors_pf=caps_of(cs), geometry=field.geometry_key(lay)), predicted=dict(violation=rows[1][2] + outline_violation(xs), cell_mw=eff[1]["cell_mw"]))
                      if moves else {}),
                   range_mm={n: [a, b] for n, a, b in zip(NAMES.values(), lo.tolist(), hi.tolist())}, step_mm=dict(zip(NAMES.values(), p.tolist())),
                   capacitors_pf=dict(continuous=caps_of(np.asarray(caps(jnp.asarray(xc)))), step=caps_of(cs), order_of_rounding=log),
                   effect_of_plus_0p1_mm=sens, metrics={nm: {k: v[0] for k, v in r.items()} for nm, r, c in rows}, violation={nm: c for nm, r, c in rows},
                   efficiency=eff, clearance_violations=bad, outline_mm=size, field=dict(geometry=key, tets=fr["tets"], unknowns=fr["ndof"], gradient_check=fr["gradient_check"])),
              open(OUT, "w"), indent=1)


def write_design(trims, caps_pf):
    """Write the trims [mm] (field.NAMES) and the capacitor values [pF] (CAPS) as the stored design."""
    for path in set(TRIM.values()):
        json.dump({n: float(v) for n, v in trims.items() if TRIM[n] == path}, open(path, "w"), indent=1)
    json.dump({n: float(caps_pf[n]) for n in CAPS}, open(g.FIELD_PARTS, "w"), indent=1)


def steps_line(x):
    """The unknowns x as one line: the change of each length [mm], each capacitor's value [pF]."""
    return (", ".join(f"{n} {v:+.3f}" for n, v in zip(NAMES.values(), x[:N])) + "; "
            + ", ".join(f"{n} {v:.3f}" for n, v in zip(CAPS, np.asarray(caps(jnp.asarray(x))))) + " pF")


if __name__ == "__main__":
    main()
