"""Stage 05: one step of the printed lengths toward the least power from the cell, from exact shape gradients of the field solution.

Unknowns: the five tuning lengths of PRD 05 section 4.6 (CH, T1, C2, C3, C4) and the heights of the three loops LF, L2, L3 away from the axis (a loop
keeps its side along the axis and becomes a rectangle). For each, a velocity field moves the mesh: the end of a tuning trace with its ground land and
vias; for T1 the bottom of its hairpin by half the change, the legs stretching; for a loop height the far side of the loop and everything beyond it.
Frequencies: f0 to 7f0 of the 902, 915 and 928 MHz channels; the harmonics are judged at their worst channel.
Start point: the stored design, that is the network program plus the field trim (src/prototypes/data/stage05_field_trim.json); each run makes one step
from there. The step:
1. Build and adapt the mesh at the start point as em.py does; solve the 8-port field problem at the 21 frequencies on it, keeping the fields.
2. dZ/dp of all 8 ports at all 21 frequencies for all unknowns by the adjoint method (fem.shape_gradient): the port solutions are their own adjoints,
   so the gradient needs no solution beyond step 1, whatever the number of unknowns. Checked against a moved mesh at 1.83 GHz, +-0.0002 mm.
3. Range of each unknown: the tuning bounds of PRD 05 section 4.6 for the lengths, an opening of at least 0.7 mm for a loop (section 4.3),
   narrowed to what the layout allows (clearance check and 12 x 12 mm outline).
4. Step: Z linear in the unknowns, the circuit on top exact (network.two_port), the drain on top of that by drain_hb.py: the least power from the cell
   for +28.0 dBm at the load (typical part, 8.28 V, 25 C board, mean of the three channels), the objective of output_network_printed.py, subject to
   its conditions: reflection <= 0.10 on each channel, |Z(2f)| <= 0.1 R_L and |Z(3f)| >= 3 R_L (PRD 05, 05-4 and 05-5), 2f to 7f against the mask with
   0.3 dB of margin both with the assumed harmonic currents and with the balance's own, the RDS(on)-maximum part at the lowest V_PA and a 60 C board
   inside the 6 V gate rating, the drive at or below the design program's limit, the drain efficiency at or above the budget's break-even. SLSQP with
   the exact gradient and Jacobian (JAX through the 8 x 8 inversion, the circuit and the harmonic balance). Computed inside +-2 mm only (where the
   optimum lies) and inside the ranges (the step taken: a length that wants to go further stops at the end of its range; if all unknowns together fail
   the clearance check or the outline, the ranges are drawn in and the step made again). Geometry checked again at the step, picture results/lengths_step.png.
   The step logic is tested without a field solution on a synthetic 8-port built from the circuit model: test_step.py.
5. Solve again, twice. (a) The same mesh moved along the step as far as every element keeps half of its volume: prediction against result on one
   mesh, a test of the gradient. (b) A mesh built and adapted at the full step as em.py does: the conditions there are the result of the step.
If the solved step has less violation than the start point, or both have none and the step needs less power from the cell, it becomes the stored
design: the field trim is rewritten. Run: python3 lengths.py   (FEM: outside the 45 s limit of src/CLAUDE.md rule 1)
Every computation longer than a pass of the solver is a checkpoint (runs.py, src/CLAUDE.md rule 10): a run that stopped resumes after its last
good step. Writes results/lengths.json and results/lengths.txt."""
import json, math, os, sys, time
import numpy as np
import ngsolve as ng
import jax
import jax.numpy as jnp
from scipy.optimize import minimize
import em, fem, runs
import network as nw
from network import HERE
import drain_hb as hb
g, net = nw.g, nw.net
NAMES = {"lH_mm": "CH", "l1_mm": "T1", "l2_mm": "C2", "l3_mm": "C3", "l4_mm": "C4", "hF_mm": "LF height", "h2_mm": "L2 height", "h3_mm": "L3 height"}
LOOP = {v: k for k, v in net.HEIGHT.items()}                                       # height name -> loop
KS = [1, 2, 3, 4, 5, 6, 7]
FREQ = [c * k / 1e9 for c in nw.CHANNELS for k in KS]                                # channel by channel; FREQ[1] is 1.83 GHz
OPENING = 0.7                                                                     # least opening of a loop [mm], PRD 05 section 4.3
WIDTH = {"LF": nw.VAL["wF_mm"], "L2": nw.VAL["w2_mm"], "L3": nw.VAL["w3_mm"]}
BASE = {**{n: nw.VAL[n] for n in list(NAMES)[:5]}, **{h: nw.RES["inductors"][k]["side_mm"] for h, k in LOOP.items()}}       # stored design [mm]
LO = {"lH_mm": 0.3, "l1_mm": nw.VAL["l1_mm"] - 2 * (net.T1_DEPTH - net.T1_DEPTH_MIN), "l2_mm": 0.3, "l3_mm": 0.3, "l4_mm": 0.3, **{h: OPENING + 2 * WIDTH[k] for h, k in LOOP.items()}}      # least length or height
HI = {"lH_mm": 2.0, "l1_mm": 2.0, "l2_mm": 2.0, "l3_mm": 2.0, "l4_mm": 2.0, **{h: 4.0 for h in LOOP}}   # greatest increase: section 4.6; loops: the layout decides
TRIM = os.path.join(g.ROOT, "prototypes/data/stage05_field_trim.json")
START = np.array([g.trim()[n] for n in NAMES])                                    # the stored design: where the last adopted step ended
MARGIN = 0.3                                                                      # dB on every harmonic that a step aims at: the error of the linear model and of the mesh
N = len(NAMES)
H = 0.0002                                                                        # mm, the moves of the gradient check: the adapted mesh has slivers a micrometre thin far from the copper; this keeps them above 0.8 of their volume
LINES = []


def say(s=""):
    print(s, flush=True)
    LINES.append(s)


def velocities(m, lay, info):
    """One VectorH1 field per length. Straight edges stay straight: each ramp depends on one coordinate inside the copper it stretches."""
    p = np.array([q.p for q in m.mesh.ngmesh.Points()])
    x, y, z = p.T
    ramp = lambda q, a, b: np.clip((q - a) / (b - a), 0, 1)
    up = 1 - ramp(z, 0.1, info["top"])                                  # dies out in the air above
    s, xe = lay["shapes"], lay["x_edge"]
    pts, w = lay["paths"]["T1"]                                         # the hairpin's bottom moves down by half the change of length, its legs stretch
    x1, x2, dep = pts[1][0], pts[3][0], -pts[2][1]
    fan = net.T1_FAN - 0.03                                             # the window ends at the drain pad and at node A
    win = ramp(x, x1 - w / 2 - 0.03 - fan, x1 - w / 2 - 0.03) * (1 - ramp(x, x2 + w / 2 + 0.03, x2 + w / 2 + 0.03 + fan))
    field = {"l1_mm": (1, -0.5 * ramp(-y, w / 2 + 0.03, dep - w / 2 - 0.03) * (1 - ramp(-y, dep + w / 2 + 0.03, dep + w / 2 + 1.0)) * win * up)}
    below_t1 = dep + w / 2 + 0.2                                        # CH's motion starts below the hairpin
    side = {"CH": (-3.0, 5.2), "C2": (1.65, 7.2), "C3": (5.7, 9.7), "C4": (8.6, 20.0)}                         # where the window is zero again
    for h, k in LOOP.items():                                           # the far side of the loop moves away from the axis, the loop's sides stretch
        pts, w = lay["paths"][k]
        loop = pts[1:-1] if k == "LF" else pts[2:-2]
        xs, ys = [q[0] for q in loop], [q[1] for q in loop]
        near, sg = loop[0][1], (1 if k == "LF" else -1)
        far = max(ys) if k == "LF" else min(ys)
        u, length = sg * (y - near), abs(far - near)
        beyond = 1 - (ramp(y, far + w / 2 + 0.03, info["y1"]) if k == "LF" else ramp(-y, -far + w / 2 + 0.03, -info["y0"]))
        xl, xr = min(xs) - w / 2 - 0.03, max(xs) + w / 2 + 0.03
        fan = 0.4 + np.maximum(0, u - length)                           # 0.4 mm beside the loop (L2 to L3 0.53 mm); wider beyond it, where the board is empty
        start = xl - fan
        if k == "LF":                                                   # the V_PA feed rises 0.43 mm left of LF to its top: the window stops 0.03 mm short of it
            start = np.maximum(start, s["V_PA feed"].bounds[0] + net.VPA_W + 0.03)
        win = ramp(x, start, xl) * (1 - ramp(x, xr, xr + fan))
        field[h] = (1, sg * ramp(u, w / 2 + 0.03, length - w / 2 - 0.03) * beyond * win * up)
    for nm, n in list(NAMES.items())[:5]:
        if n == "T1":
            continue
        a, b, c, d = s[f"{n} ground land"].bounds
        win = ramp(x, side[n][0], a - 0.03) * (1 - ramp(x, c + 0.03, side[n][1]))
        v = (ramp(y, 1.05, b - 0.03) * (1 - ramp(y, d + 0.03, info["y1"]))) if n != "CH" else -(ramp(-y, max(net.VIA_Y2 + 0.3, below_t1), -d - 0.03) * (1 - ramp(-y, -b + 0.03, -info["y0"])))
        field[nm] = (1, v * win * up)
    out = []
    for nm in NAMES:
        ax, val = field[nm]
        v = ng.GridFunction(ng.VectorH1(m.mesh, order=1, autoupdate=False), autoupdate=False)
        v.vec[:] = 0
        v.components[ax].vec.FV().NumPy()[:] = val
        out.append(v)
    return out


def met(z):
    q = [nw.quantities(nw.two_port(zz, f * 1e9), f * 1e9) for zz, f in zip(z, FREQ)]
    return nw.band_metrics({c: dict(zip(KS, q[7 * i:7 * i + 7])) for i, c in enumerate(nw.CHANNELS)})


# ---------------------------------------------------------------- the step's model, in JAX: Z linear in the unknowns, the circuit on top exact, the drain by drain_hb
FJ = jnp.asarray(FREQ) * 1e9
ZC = jnp.asarray([[nw.z_cap(n, f * 1e9) for n in nw.PORTS[2:]] for f in FREQ])           # the capacitors attached, at the 21 frequencies
LIMS, IK = jnp.asarray([lim for k, r, lim in net.LIMITS]), jnp.asarray([r for k, r, lim in net.LIMITS])
DRIVE_MAX = jnp.asarray(nw.RES["drive_max_mw"]) * 1e-3                             # the design program's drive limit [W], 915, 902, 928 MHz
CH = [f"{c / 1e6:.0f} MHz" for c in nw.CHANNELS]
COND = (["reflection " + c for c in CH] + ["Z2f", "Z3f"] + [f"{k}f {c}" for c in CH for k in KS[1:]] + [f"{k}f balance {c}" for c in CH for k in KS[1:]]
        + ["gate rating " + c for c in CH] + ["drive " + c for c in CH] + ["efficiency floor " + c for c in CH])
GROUPS = ["reflection", "Z2f", "Z3f"] + [f"{k}f" for k in KS[1:]] + [f"{k}f balance" for k in KS[1:]] + ["gate rating", "drive", "efficiency floor"]
TRUST = 2.0                                                                       # mm: the step without bounds is still held inside +-2 mm, the largest tuning increase


def view(zz):
    """From the 8-port Z at the 21 frequencies: Z at the intrinsic drain and power at the load per A^2 (channels x f0..7f0), loss at f0 per channel."""
    m = jax.vmap(nw.two_port)(zz, FJ, ZC)
    zp, vi, loss, pl = jax.vmap(nw.quantities_j)(m, FJ)
    return vi.reshape(3, 7), pl.reshape(3, 7), loss.reshape(3, 7)[:, 0]


def evaluate(zz, margin):
    """Conditions as margins (>= 0 when met; 1 = clearly wrong, as in the violation measure), the objective [mW] and the drain's operating points.
    The conditions are those of output_network_printed.py: guard rails (reflection 0.10 on each channel, |Z(2f)| 0.1 R_L and |Z(3f)| 3 R_L at 915 MHz),
    the mask with the assumed harmonic currents and with the balance's own, the sizing case inside the 6 V gate rating, the drive at or below the
    design program's limit, the drain efficiency at or above the budget's break-even. margin [dB] is asked of every harmonic."""
    vi, pl, loss = view(zz)
    op = jax.vmap(hb._point, in_axes=(0, 0, 0, None))(vi, pl, net._HB_P, hb.U0)
    n = len(net.SIZING_CASES)
    rail = jax.vmap(hb._point, in_axes=(0, 0, 0, None))(jnp.tile(vi, (n, 1)), jnp.tile(pl, (n, 1)), net._RAIL_P, hb.U0)
    refl = jnp.abs((vi[:, 0] - net.R_L) / (vi[:, 0] + net.R_L))
    clamp = jnp.minimum(1.0, (jnp.abs(vi[:, :1]) / 3) / (IK * jnp.abs(vi[:, 1:])))
    hd = 20 * jnp.log10(IK * clamp) + 10 * jnp.log10(pl[:, 1:] / pl[:, :1])
    z2, z3 = net.Z2_MAX * net.R_L, net.Z3_MIN * net.R_L
    m = jnp.concatenate([(net.G_MAX - refl) / 0.1, jnp.stack([(z2 - jnp.abs(vi[0, 1])) / z2, jnp.log2(jnp.abs(vi[0, 2]) / z3)]),
                         ((LIMS - margin - hd) / 3).ravel(), ((LIMS - margin - op["hd"]) / 3).ravel(), 10 * jnp.log10(rail["p_load"] / net.P_ANT_MIN) / 0.3,
                         10 * jnp.log10(DRIVE_MAX / op["drive"]) / 0.3, (op["eta_d"] - net.ETA_D_MIN) / 0.01])
    return m, jnp.mean(op["cell_mw"]), op, jnp.maximum(op["residual"].max(), rail["residual"].max())


_evaluate = jax.jit(evaluate)
lin = lambda z, dz, p: z + jnp.einsum("p,kpij->kij", p, dz)
_obj = jax.jit(jax.value_and_grad(lambda p, z, dz: evaluate(lin(z, dz, p), MARGIN)[1]))
_con = jax.jit(lambda p, z, dz: evaluate(lin(z, dz, p), MARGIN)[0])
_conj = jax.jit(jax.jacfwd(lambda p, z, dz: evaluate(lin(z, dz, p), MARGIN)[0]))


ADOPT_TOL = 1e-4                                                                  # violation counted as none: 0.003 dB of drive or of load power, 0.01 point of efficiency


def conditions(z, margin=0.0):
    """Margins, power from the cell [mW] and operating points for the 8-port Z (21 frequencies); None if the harmonic balance has no solution there
    (+28.0 dBm out of reach of the network: a linear model far from its start can give such a Z)."""
    m, cell, op, res = _evaluate(jnp.asarray(z), margin)
    if not float(res) < hb.TOL_A:
        return None
    return np.asarray(m), float(cell), jax.tree_util.tree_map(np.asarray, op)


def violation(z):
    """Sum of squared violations of the conditions (no margin), and by group; nan if the balance has no solution there."""
    c = conditions(z)
    if c is None:
        return float("nan"), {gr: float("nan") for gr in GROUPS}
    v = np.minimum(c[0], 0.0) ** 2
    return float(v.sum()), {gr: float(sum(q for c_, q in zip(COND, v) if c_.rsplit(" ", 2)[0] == gr or c_ == gr)) for gr in GROUPS}


def step(z, dz, lo=None, hi=None, start=None):
    """The step: least power from the cell (the design program's objective), Z linear in the unknowns, subject to the conditions with MARGIN on every
    harmonic; SLSQP with the exact gradient and Jacobian through the circuit and the harmonic balance (JAX). Without lo, hi: inside +-TRUST only
    (where the optimum lies). With them: inside the ranges, and with all unknowns together inside the clearance check and the outline; the ranges hold
    for one unknown alone, so if the step fails that check the ranges on the side it moved are drawn in to 0.8 of it and the step is made again.
    start: the start of the optimiser (the step without bounds moved into the ranges)."""
    z, dz = jnp.asarray(z), jnp.asarray(dz)
    bounded = lo is not None
    lo_, hi_ = (np.array(lo, float), np.array(hi, float)) if bounded else (np.full(N, -TRUST), np.full(N, TRUST))
    x0 = np.zeros(N) if start is None else np.array(start, float)

    def f(p):
        v, g = _obj(jnp.asarray(p), z, dz)
        return float(v) * 1e-3, np.asarray(g) * 1e-3                     # in W: steps of the size of the conditions
    con = lambda p: np.asarray(_con(jnp.asarray(p), z, dz))
    conj = lambda p: np.asarray(_conj(jnp.asarray(p), z, dz))

    def short(p):                                                         # squared shortfall of the conditions with MARGIN, and its exact gradient
        c = np.minimum(con(p), 0.0)
        return float(c @ c), 2 * c @ conj(p)
    for _ in range(8):
        x0 = np.clip(x0, lo_ + 1e-9, hi_ - 1e-9)
        r = minimize(f, x0, jac=True, method="SLSQP", bounds=list(zip(lo_, hi_)), options=dict(maxiter=300, ftol=1e-9),
                     constraints=[dict(type="ineq", fun=con, jac=conj)])
        p = r.x
        if not np.all(np.isfinite(con(p))) or short(p)[0] > ADOPT_TOL:
            # no point that meets every condition was found: take the least shortfall inside the same bounds, then the least power from there
            q = minimize(short, x0, jac=True, method="L-BFGS-B", bounds=list(zip(lo_, hi_)), options=dict(maxiter=500)).x
            r2 = minimize(f, q, jac=True, method="SLSQP", bounds=list(zip(lo_, hi_)), options=dict(maxiter=300, ftol=1e-9),
                          constraints=[dict(type="ineq", fun=con, jac=conj)])
            p = r2.x if np.all(np.isfinite(con(r2.x))) and short(r2.x)[0] <= short(q)[0] else q
        if not bounded:
            return p
        _, bad, _, fits = geometry(p)
        if not bad and fits:
            return p
        hi_, lo_ = np.where(p > 0, np.minimum(hi_, 0.8 * p), hi_), np.where(p < 0, np.maximum(lo_, 0.8 * p), lo_)
        x0 = 0.8 * p
    return p


def ranges():
    """Least and greatest change of each unknown alone from the start point: the bounds of LO and HI, narrowed by bisection to what passes the
    clearance check and the outline."""
    lo, hi, why = [], [], []
    for i, n in enumerate(NAMES):
        ends = []
        for end, tune in ((-1, LO[n] - BASE[n] - START[i]), (1, HI[n] - START[i])):
            ok = lambda d: (lambda r: not r[1] and r[3])(geometry(np.eye(N)[i] * d))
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


def geometry(p):
    """Layout at the start point moved by p: clearance violations, outline [mm], whether inside 12 x 12 mm."""
    lay = g.layout(dict(zip(NAMES, START + p)))
    bad = net.clearances(lay["shapes"], lay["touch"], lay["paths"])
    bx = net.stage_box(lay["shapes"])
    size = (bx[2] - bx[0], bx[3] - bx[1])
    return lay, bad, size, max(size) <= net.OUTLINE + 1e-6


def picture(lay0, lay, p, bad, size, fname):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as Poly
    fig, ax = plt.subplots(figsize=(13, 9))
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
        else:
            q = lay["shapes"][f"{n} ground land"].centroid
            c = (q.x + 0.8, q.y - 0.1)
        ax.text(*c, f"{n} {p[i]:+.3f} mm", fontsize=9, color="#06c", ha="center" if nm in LOOP else "left")
    for a1, b1, d in bad:
        ax.text(0, 5.2, f"CLEARANCE: {a1} to {b1}: {d:.3f} mm", color="r")
    ax.set_title(f"Stage 05 after the step (copper; labels: the step) over the start point (dashed). Clearance: {'no violation' if not bad else 'VIOLATION'}; "
                 f"outline {size[0]:.2f} x {size[1]:.2f} mm", fontsize=10)
    ax.set_aspect("equal"); ax.autoscale_view(); ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    fig.tight_layout(); fig.savefig(fname, dpi=130); plt.close(fig)


def efficiency_rows(zs):
    """The objective and the drain for each solved or predicted Z: power from the cell (mean of the channels), and per channel drain efficiency,
    drive, power at the load at 6 V gate in the sizing case."""
    out = []
    say(f"\nEfficiency (drain_hb.py, typical part, 8.28 V, 25 C, +28.0 dBm at the load; floor {net.ETA_D_MIN*100:.2f} %, drive limit "
        + ", ".join(f"{float(q)*1e3:.2f}" for q in DRIVE_MAX) + " mW), channels " + ", ".join(CH))
    say(f"  {'':34s}  from the cell   drain efficiency %       drive mW               load power at 6 V gate, sizing case, dB over +28.0 dBm")
    for name, q in zs:
        c = conditions(q)
        if c is None:
            out.append(dict(row=name, cell_mw=float("nan")))
            say(f"  {name:34s}  no harmonic balance there (+28.0 dBm out of reach)")
            continue
        m, cell, op = c
        rail = m[COND.index("gate rating " + CH[0]):][:3] * 0.3
        out.append(dict(row=name, cell_mw=cell, eta_d=op["eta_d"].tolist(), drive_mw=(op["drive"] * 1e3).tolist(), rail_db=rail.tolist()))
        say(f"  {name:34s}  {cell:8.1f} mW   " + " ".join(f"{e*100:6.2f}" for e in op["eta_d"]) + "   " + " ".join(f"{d*1e3:6.2f}" for d in op["drive"])
            + "   " + " ".join(f"{r:+6.2f}" for r in rail))
    return out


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


def main():
    t0, run = time.time(), runs.Run("lengths")
    say("Start point (mm, against the network program; the stored field trim): " + ", ".join(f"{n} {v:+.3f}" for n, v in zip(NAMES.values(), START)))
    point = dict(zip(NAMES, START.tolist()))
    m, lay0, info = em.start_model(point)
    em.adapt(m, lay0, run, point)
    vel = velocities(m, lay0, info)
    code = em.model_code() + fem.solver_code() + [fem.shape_gradient, fem.volume_ratio, fem.morph, fem.displacement, velocities, (NAMES, FREQ)]
    base = dict(mesh=fem.mesh_arrays(m.mesh), order=em.ORDER)

    def solution_and_gradient(f):
        t = time.time(); sol = fem.solve(m, f, order=em.ORDER); ts = time.time() - t
        t = time.time(); fem.shape_gradient(sol, vel[:1]); t1 = time.time() - t
        t = time.time(); dz = fem.shape_gradient(sol, vel); ta = time.time() - t
        return dict(z=sol.z, dz=dz, ndof=sol.fes.ndof, seconds=dict(solve=ts, grad1=t1, grad_all=ta))
    parts = [run.step(f"solution and adjoint gradient, f0 to 7f0 of {c / 1e6:.0f} MHz", code, dict(base, freqs=FREQ[7 * i:7 * i + 7]),
                      lambda: solution_and_gradient(FREQ[7 * i:7 * i + 7])) for i, c in enumerate(nw.CHANNELS)]
    r = parts[0]
    z, dz, T = np.concatenate([q["z"] for q in parts]), np.concatenate([q["dz"] for q in parts]), r["seconds"]
    say(f"Mesh adapted at the start point: {m.mesh.ne} tetrahedra, {r['ndof']} unknowns, order {em.ORDER}; frequencies {', '.join(f'{f:.3f}' for f in FREQ)} GHz")
    say(f"Solution, 8 ports at the 7 frequencies of one channel (assembly, ordering, 7 factorisations): {T['solve']:.0f} s")
    say(f"Adjoint gradient, dZ of 8 x 8 ports at the 7 frequencies of one channel: one unknown {T['grad1']:.1f} s, all {N} {T['grad_all']:.1f} s "
        f"({T['grad_all'] / N:.1f} s an unknown, no solution; one more solution would cost {T['solve']:.0f} s)")
    c_start = conditions(z)
    if c_start is None:
        sys.exit("harmonic balance has no solution at the start point: +28.0 dBm is out of reach of the solved network")
    r0, (c0, _), cell0 = met(z), violation(z), c_start[1]

    say(f"\nGradient check at 1.83 GHz, the mesh moved by +{H} and -{H} mm for each unknown: largest error of dZ against its size")
    def moved_solutions(i):
        q = []
        for h in (H, -H):
            fem.morph(m.mesh, [vel[i]], h)
            q.append(fem.solve(m, [FREQ[1]], order=em.ORDER, keep=False).z[0])
        m.mesh.UnsetDeformation()
        return dict(z=np.array(q))
    worst = 0
    for i, n in enumerate(NAMES.values()):
        q = run.step(f"gradient check: {n} moved by +-{H} mm at 1.83 GHz", code, dict(base, length=i, h=H), lambda: moved_solutions(i))["z"]
        cd = (q[0] - q[1]) / (2 * H)
        e = np.abs(cd - dz[1, i]).max() / np.abs(cd).max()
        worst = max(worst, e)
        say(f"  {n}: {e:.1e}")
    say("GRADIENT CHECK " + ("PASS" if worst < 0.01 else "FAIL"))
    if worst >= 0.01:
        run.finish(False)
        sys.exit(1)

    say("\nEffect of +0.1 mm on each unknown alone, from the gradient")
    sens = {}
    for i, n in enumerate(NAMES.values()):
        q = met(z + 0.1 * dz[:, i])
        cq = conditions(z + 0.1 * dz[:, i])
        sens[n] = {**{k: q[k][0] - r0[k][0] for k in r0}, "cell mW": cq[1] - cell0 if cq else float("nan")}
        say(f"  {n}: " + "  ".join(f"{k} {v:+.3g}" for k, v in sens[n].items()))

    lo, hi, why = ranges()
    say("\nRange of each unknown (mm, change from the start point), and what ends it")
    for n, a, b, (wa, wb) in zip(NAMES.values(), lo, hi, why):
        say(f"  {n}: {a:+.3f} ({wa}) to {b:+.3f} ({wb})")
    lin_ = lambda p: np.asarray(lin(jnp.asarray(z), jnp.asarray(dz), jnp.asarray(p)))
    pu = step(z, dz)
    cu = conditions(lin_(pu))
    say(f"\nStep without bounds (inside +-{TRUST} mm): " + ", ".join(f"{n} {v:+.3f}" for n, v in zip(NAMES.values(), pu))
        + (f"; predicted {cu[1]:.1f} mW from the cell (start {cell0:.1f} mW), violation {violation(lin_(pu))[0]:.3f}" if cu else "; no harmonic balance there")
        + " (linear model, far from the design an extrapolation)")
    p = step(z, dz, lo, hi, start=pu)
    zp = lin_(p)
    at = [n for n, v, a, b in zip(NAMES.values(), p, lo, hi) if min(v - a, b - v) < 2e-3]
    say("Step taken, inside the ranges (mm): " + ", ".join(f"{n} {v:+.3f}" for n, v in zip(NAMES.values(), p)) + "; at the end of its range: " + (", ".join(at) or "none"))
    lay, bad, size, fits = geometry(p)
    say(f"Geometry at the step: clearance at {net.MIN} mm " + ("no violation" if not bad else "VIOLATION: " + "; ".join(f"{a} -- {b} {d:.3f} mm" for a, b, d in bad))
        + f"; outline {size[0]:.2f} x {size[1]:.2f} mm " + ("inside 12 x 12 mm" if fits else "OUTSIDE 12 x 12 mm"))
    picture(lay0, lay, p, bad, size, os.path.join(HERE, "results/lengths_step.png"))
    say("Picture: results/lengths_step.png")
    if bad or not fits:
        run.finish(False)
        sys.exit(2)

    a, b = 0.0, 1.0                                                   # the largest part of the step the mesh can follow
    if fem.volume_ratio(m.mesh, vel, p) < 0.5:
        while b - a > 0.01:
            c = (a + b) / 2
            a, b = (c, b) if fem.volume_ratio(m.mesh, vel, c * p) >= 0.5 else (a, c)
        b = a
    frac = b
    ratio = fem.volume_ratio(m.mesh, vel, frac * p)
    say(f"\nSame mesh moved by {frac:.2f} of the step (the most it can follow with every element keeping half its volume; smallest ratio {ratio:.2f})")

    def moved(f):
        fem.morph(m.mesh, vel, frac * p)
        out = dict(z=fem.solve(m, f, order=em.ORDER, keep=False).z)
        m.mesh.UnsetDeformation()
        return out
    zm = np.concatenate([run.step(f"solution on the mesh moved along the step, {c / 1e6:.0f} MHz", code, dict(base, move=frac * p, freqs=FREQ[7 * i:7 * i + 7]),
                                  lambda: moved(FREQ[7 * i:7 * i + 7]))["z"] for i, c in enumerate(nw.CHANNELS)])
    say(f"Mesh built and adapted after the step (em.py's adaption):")
    lengths = dict(zip(NAMES, (START + p).tolist()))
    m2, lay2, _ = em.start_model(lengths)
    em.adapt(m2, lay2, run, lengths)
    s2 = fem.stored_solve(run, "solution at the step, 21 frequencies", m2, FREQ, lengths, em.model_code(), order=em.ORDER)
    say(f"  {m2.mesh.ne} tetrahedra, {s2['ndof']} unknowns")
    zs = [("start point", z), (f"{frac:.2f} of the step, predicted", lin_(frac * p)), (f"{frac:.2f} of the step, moved mesh", zm), ("step, predicted", zp),
          ("step, mesh built and adapted", s2["z"]), ("step without bounds, predicted", lin_(pu))]
    rows = [(name, met(q), violation(q)[0]) for name, q in zs]
    say("\nConditions (reflection at the die, |Z| at 2f and 3f in ohm, loss dB, harmonics at the load dBc; harmonics the worst channel, assumed currents) and the sum of squared violations")
    table(rows)
    eff = efficiency_rows(zs)
    say("\nSquared violations by condition (1 = clearly wrong: reflection 0.1 over, |Z(2f)| 10 % over, |Z(3f)| a factor 2 short, a harmonic 3 dB over, the load power at 6 V gate\n"
        "or the drive 0.3 dB off, the drain efficiency 1 point under its floor)")
    say(f"  {'':34s}" + "".join(f"{k[:11]:>12s}" for k in GROUPS))
    for name, q in zs:
        say(f"  {name:34s}" + "".join(f"{v:12.3f}" for v in violation(q)[1].values()))
    better = adopt((c0, cell0), (rows[4][2], eff[4]["cell_mw"]))
    if better:
        json.dump(lengths, open(TRIM, "w"), indent=1)
    say("\n" + ("ADOPTED: the step is the stored design now (data/stage05_field_trim.json)" if better else "NOT ADOPTED: the solved step is not better than the start point (violation first, then power from the cell)"))
    say(f"\nWhole run {time.time() - t0:.0f} s")
    run.finish()
    open(os.path.join(HERE, "results/lengths.txt"), "w").write("\n".join(LINES) + "\n")
    json.dump(dict(design_mm={n: BASE[k] for k, n in NAMES.items()}, start_mm=dict(zip(NAMES.values(), START.tolist())), point_mm=dict(zip(NAMES.values(), (START + p).tolist())),
                   range_mm={n: [a, b] for n, a, b in zip(NAMES.values(), lo.tolist(), hi.tolist())},
                   step_without_bounds_mm=dict(zip(NAMES.values(), pu.tolist())), step_mm=dict(zip(NAMES.values(), p.tolist())), moved_fraction=frac, gradient_check=worst,
                   effect_of_plus_0p1_mm=sens, metrics={nm: {k: v[0] for k, v in r.items()} for nm, r, c in rows}, violation={nm: c for nm, r, c in rows}, efficiency=eff,
                   clearance_violations=bad, outline_mm=size, min_volume_ratio=ratio, seconds=T), open(os.path.join(HERE, "results/lengths.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
