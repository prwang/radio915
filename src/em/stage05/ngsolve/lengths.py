"""Stage 05: one Gauss-Newton step of the five tuning lengths (PRD 05 section 4.6) from exact shape gradients of the field solution.

Unknowns: ch_len, t1_len, c2_len, c3_len, c4_len. For each, a velocity field moves the mesh: the end of a tuning trace with its ground land and vias, or,
for T1, everything from node A to the board edge. The step:
1. Solve the 8-port field problem at f0 to 7f0 on the converged mesh of em.py (cache/converged.vol), keeping the fields.
2. dZ/dp of all 8 ports at all 7 frequencies for all five lengths by the adjoint method (fem.shape_gradient): the port solutions are their own adjoints,
   so the gradient needs no solution beyond step 1, whatever the number of lengths. Checked against a moved mesh at 1.83 GHz, +-0.02 mm.
3. Range of each length: the tuning bounds of PRD 05 section 4.6, narrowed to what the layout allows (clearance check and 12 x 12 mm outline).
4. Step: Z linear in the lengths, the circuit on top of it exact; the smallest change of length that removes the violations of the conditions
   (reflection, |Z(2f)|, |Z(3f)|, 2f to 7f against the mask). Computed without bounds (where the optimum lies) and inside the ranges (the step taken:
   a length that wants to go further stops at the end of its range). Geometry checked again at the step, picture results/lengths_step.png.
5. Solve again, twice. (a) The same mesh moved along the step as far as every element keeps half of its volume: prediction against result on one
   mesh, a test of the gradient. (b) A mesh built and adapted at the full step as em.py does: the conditions there are the result of the step.
The stored design is not changed by this program. Run after em.py: python3 lengths.py   (FEM: outside the 45 s limit of src/CLAUDE.md rule 1)
Every computation longer than a pass of the solver is a checkpoint (runs.py, src/CLAUDE.md rule 10): a run that stopped resumes after its last
good step. Writes results/lengths.json and results/lengths.txt."""
import json, math, os, sys, time
import numpy as np
import ngsolve as ng
from scipy.optimize import least_squares
import em, fem, runs
import network as nw
from network import HERE
g, net = nw.g, nw.net
NAMES = {"lH_mm": "CH", "l1_mm": "T1", "l2_mm": "C2", "l3_mm": "C3", "l4_mm": "C4"}
KS = [1, 2, 3, 4, 5, 6, 7]
FREQ = [k * nw.F0 / 1e9 for k in KS]
LO, HI = {"lH_mm": 0.3, "l1_mm": 2.0, "l2_mm": 0.3, "l3_mm": 0.3, "l4_mm": 0.3}, {"lH_mm": 2.0, "l1_mm": 0.1, "l2_mm": 2.0, "l3_mm": 2.0, "l4_mm": 2.0}      # least length; greatest increase (PRD 05 section 4.6)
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
    field = {"l1_mm": (0, ramp(x, 1.8, s["C2 ground land"].bounds[0] - 0.05) * (1 - ramp(x, xe, info["x1"])))}       # the whole height moves
    side = {"CH": (-3.0, 5.2), "C2": (1.65, 7.2), "C3": (5.7, 9.7), "C4": (8.6, 20.0)}                         # where the window is zero again
    for nm, n in NAMES.items():
        if n == "T1":
            continue
        a, b, c, d = s[f"{n} ground land"].bounds
        win = ramp(x, side[n][0], a - 0.03) * (1 - ramp(x, c + 0.03, side[n][1]))
        v = (ramp(y, 1.05, b - 0.03) * (1 - ramp(y, d + 0.03, info["y1"]))) if n != "CH" else -(ramp(-y, 1.55, -d - 0.03) * (1 - ramp(-y, -b + 0.03, -info["y0"])))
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
    return nw.metrics({k: nw.quantities(nw.two_port(q, f * 1e9), f * 1e9) for k, q, f in zip(KS, z, FREQ)})


def residual(z):
    """Violations only, scaled so that 1 is clearly wrong: reflection 0.1, |Z| at 2f 0.1 R_L, |Z| at 3f a factor 2, harmonics 3 dB."""
    r = met(z)
    h = lambda v: max(0.0, v)
    out = [h(r["reflection"][0] - r["reflection"][1]) / 0.1, h(r["Z2f"][0] - r["Z2f"][1]) / r["Z2f"][1], h(math.log2(r["Z3f"][1] / r["Z3f"][0]))]
    return np.array(out + [h(r[f"{k}f"][0] - r[f"{k}f"][1]) / 3 for k in KS[1:]])


TERMS = ["reflection", "Z2f", "Z3f"] + [f"{k}f" for k in KS[1:]]


def step(z, dz, lo=-np.inf, hi=np.inf, start=None):
    """Smallest change of the lengths that removes the violations, Z linear in the lengths, inside [lo, hi]; with bounds also with the lengths
    together inside the outline and the clearance (the ranges hold for one length alone). start: the step without bounds moved into the ranges, so
    that a length that wants to go further starts at the end of its range."""
    def layout_misfit(p):
        _, bad, size, _ = geometry(p)
        return 100 * (max(0.0, max(size) - net.OUTLINE) + sum(net.MIN - d for _, _, d in bad))
    bounded = np.all(np.isfinite(lo))
    f = lambda p: np.r_[residual(z + np.einsum("p,kpij->kij", p, dz)), 0.03 * p, layout_misfit(p) if bounded else 0.0]
    x0 = np.zeros(5) if start is None else np.clip(start, lo + 1e-9, hi - 1e-9)
    return least_squares(f, x0, bounds=(lo, hi), x_scale=0.1, diff_step=1e-4, xtol=1e-10, ftol=1e-10).x


def ranges():
    """Least and greatest change of each length alone: the tuning bounds, narrowed by bisection to what passes the clearance check and the outline."""
    lo, hi, why = [], [], []
    for i, n in enumerate(NAMES):
        ends = []
        for end, tune in ((-1, LO[n] - nw.VAL[n]), (1, HI[n])):
            ok = lambda d: (lambda r: not r[1] and r[3])(geometry(np.eye(5)[i] * d))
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
    """Layout at the stepped lengths: clearance violations, outline [mm], whether inside 12 x 12 mm."""
    lay = g.layout(dict(zip(NAMES, p)))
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
    for nm, n in NAMES.items():
        if n != "T1":
            c = lay["shapes"][f"{n} ground land"].centroid
            ax.annotate(f"{n} {p[list(NAMES).index(nm)]:+.3f} mm", (c.x, c.y), (c.x + 0.8, c.y - 0.1), ha="left", fontsize=10, color="#06c")
    a = lay["shapes"]["node A"].centroid
    ax.annotate(f"T1 {p[1]:+.3f} mm", (a.x, a.y), (a.x - 0.5, a.y - 2.4), ha="center", fontsize=10, color="#06c")
    for a1, b1, d in bad:
        ax.text(0, 5.2, f"CLEARANCE: {a1} to {b1}: {d:.3f} mm", color="r")
    ax.set_title(f"Stage 05 at the stepped lengths (copper) over the stored design (dashed). Clearance: {'no violation' if not bad else 'VIOLATION'}; "
                 f"outline {size[0]:.2f} x {size[1]:.2f} mm", fontsize=10)
    ax.set_aspect("equal"); ax.autoscale_view(); ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    fig.tight_layout(); fig.savefig(fname, dpi=130); plt.close(fig)


def table(rows):
    keys = list(rows[0][1])
    say(f"  {'':34s}" + "".join(f"{k:>11s}" for k in keys) + f"{'violation':>11s}")
    for name, r, c in rows:
        say(f"  {name:34s}" + "".join(f"{r[k][0]:11.4g}" for k in keys) + f"{c:11.3f}")
    say(f"  {'limit':34s}" + "".join(f"{rows[0][1][k][1]:11.4g}" for k in keys))


def main():
    t0, run = time.time(), runs.Run("lengths")
    m, lay0, info = em.start_model()
    m.mesh = ng.Mesh(os.path.join(HERE, "cache/converged.vol"))
    vel = velocities(m, lay0, info)
    code = em.model_code() + fem.solver_code() + [fem.shape_gradient, fem.volume_ratio, fem.morph, fem.displacement, velocities, (NAMES, FREQ)]
    base = dict(mesh=fem.mesh_arrays(m.mesh), order=em.ORDER)

    def solution_and_gradient():
        t = time.time(); sol = fem.solve(m, FREQ, order=em.ORDER); ts = time.time() - t
        t = time.time(); fem.shape_gradient(sol, vel[:1]); t1 = time.time() - t
        t = time.time(); dz = fem.shape_gradient(sol, vel); t5 = time.time() - t
        return dict(z=sol.z, dz=dz, ndof=sol.fes.ndof, seconds=dict(solve=ts, grad1=t1, grad5=t5))
    r = run.step("solution and adjoint gradient at f0 to 7f0", code, base, solution_and_gradient)
    z, dz, T = r["z"], r["dz"], r["seconds"]
    say(f"Mesh of em.py: {m.mesh.ne} tetrahedra, {r['ndof']} unknowns, order {em.ORDER}; frequencies {', '.join(f'{f:.3f}' for f in FREQ)} GHz")
    say(f"Solution, 8 ports at 7 frequencies (assembly, ordering, 7 factorisations): {T['solve']:.0f} s")
    say(f"Adjoint gradient, dZ of 8 x 8 ports at 7 frequencies: one length {T['grad1']:.1f} s, all five {T['grad5']:.1f} s "
        f"({T['grad5'] / 5:.1f} s a length, no solution; one more solution would cost {T['solve']:.0f} s)")
    r0, c0 = met(z), float((residual(z) ** 2).sum())

    say("\nGradient check at 1.83 GHz, the mesh moved by +0.02 and -0.02 mm for each length: largest error of dZ against its size")
    def moved_solutions(i):
        q = []
        for h in (0.02, -0.02):
            fem.morph(m.mesh, [vel[i]], h)
            q.append(fem.solve(m, [FREQ[1]], order=em.ORDER, keep=False).z[0])
        m.mesh.UnsetDeformation()
        return dict(z=np.array(q))
    worst = 0
    for i, n in enumerate(NAMES.values()):
        q = run.step(f"gradient check: {n} moved by +-0.02 mm at 1.83 GHz", code, dict(base, length=i), lambda: moved_solutions(i))["z"]
        cd = (q[0] - q[1]) / 0.04
        e = np.abs(cd - dz[1, i]).max() / np.abs(cd).max()
        worst = max(worst, e)
        say(f"  {n}: {e:.1e}")
    say("GRADIENT CHECK " + ("PASS" if worst < 0.01 else "FAIL"))
    if worst >= 0.01:
        run.finish(False)
        sys.exit(1)

    say("\nEffect of +0.1 mm on each length alone, from the gradient")
    sens = {}
    for i, n in enumerate(NAMES.values()):
        q = met(z + 0.1 * dz[:, i])
        sens[n] = {k: q[k][0] - r0[k][0] for k in r0}
        say(f"  {n}: " + "  ".join(f"{k} {v:+.3g}" for k, v in sens[n].items()))

    lo, hi, why = ranges()
    say("\nRange of each length (mm, change against the design), and what ends it")
    for n, a, b, (wa, wb) in zip(NAMES.values(), lo, hi, why):
        say(f"  {n}: {a:+.3f} ({wa}) to {b:+.3f} ({wb})")
    lin = lambda p: z + np.einsum("p,kpij->kij", p, dz)
    pu = step(z, dz)
    say("\nStep without bounds (mm): " + ", ".join(f"{n} {v:+.3f}" for n, v in zip(NAMES.values(), pu))
        + f"; predicted violation {float((residual(lin(pu)) ** 2).sum()):.3f} (linear model, far from the design an extrapolation)")
    p = step(z, dz, lo, hi, start=pu)
    zp = lin(p)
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

    def moved():
        fem.morph(m.mesh, vel, frac * p)
        out = dict(z=fem.solve(m, FREQ, order=em.ORDER, keep=False).z)
        m.mesh.UnsetDeformation()
        return out
    zm = run.step("solution on the mesh moved along the step", code, dict(base, move=frac * p), moved)["z"]
    say(f"Mesh built and adapted at the stepped lengths (em.py's adaption):")
    lengths = dict(zip(NAMES, p.tolist()))
    m2, lay2, _ = em.start_model(lengths)
    em.adapt(m2, lay2, run, lengths)
    s2 = fem.stored_solve(run, "solution at the step, f0 to 7f0", m2, FREQ, lengths, em.model_code(), order=em.ORDER)
    say(f"  {m2.mesh.ne} tetrahedra, {s2['ndof']} unknowns")
    v = lambda q: float((residual(q) ** 2).sum())
    rows = [("stored design", r0, c0), (f"{frac:.2f} of the step, predicted", met(lin(frac * p)), v(lin(frac * p))), (f"{frac:.2f} of the step, moved mesh", met(zm), v(zm)),
            ("step, predicted", met(zp), v(zp)), ("step, mesh built and adapted", met(s2["z"]), v(s2["z"])), ("step without bounds, predicted", met(lin(pu)), v(lin(pu)))]
    say("\nConditions (reflection at the die, |Z| at 2f and 3f in ohm, loss dB, harmonics at the load dBc) and the sum of squared violations")
    table(rows)
    say("\nSquared violations by condition (1 = clearly wrong: reflection 0.1 over, |Z(2f)| 10 % over, |Z(3f)| a factor 2 short, a harmonic 3 dB over)")
    say(f"  {'':34s}" + "".join(f"{k:>11s}" for k in TERMS))
    for name, q in (("stored design", z), ("step, predicted", zp), ("step, mesh built and adapted", s2["z"]), ("step without bounds, predicted", lin(pu))):
        say(f"  {name:34s}" + "".join(f"{v * v:11.3f}" for v in residual(q)))
    say(f"\nWhole run {time.time() - t0:.0f} s")
    run.finish()
    open(os.path.join(HERE, "results/lengths.txt"), "w").write("\n".join(LINES) + "\n")
    json.dump(dict(design_mm={n: nw.VAL[k] for k, n in NAMES.items()}, range_mm={n: [a, b] for n, a, b in zip(NAMES.values(), lo.tolist(), hi.tolist())},
                   step_without_bounds_mm=dict(zip(NAMES.values(), pu.tolist())), step_mm=dict(zip(NAMES.values(), p.tolist())), moved_fraction=frac, gradient_check=worst,
                   effect_of_plus_0p1_mm=sens, metrics={nm: {k: v[0] for k, v in r.items()} for nm, r, c in rows}, violation={nm: c for nm, r, c in rows},
                   clearance_violations=bad, outline_mm=size, min_volume_ratio=ratio, seconds=T), open(os.path.join(HERE, "results/lengths.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
