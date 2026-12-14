"""Stage 05: which trace length is off, and by how much, from exact shape gradients of the field solution.

Unknowns: the five tuning lengths of PRD 05 section 4.6. For each, a velocity field moves the mesh: the end of a tuning trace with its ground
land and vias, or, for T1, everything from node A to the board edge. dZ/dp of the 8 ports comes from fem.shape_gradient (no further solution).
1. Gradient check: a moved mesh against the linear prediction.
2. Gauss-Newton: Z is taken linear in the lengths, the circuit on top of it is exact; the step is the smallest change of length that
   meets the conditions as far as the lengths can. The layout is then rebuilt, meshed and adapted again at the new lengths, and so on.
The stored design is not changed by this program. Run after em.py: python3 lengths.py      Writes results/lengths.json
"""
import json, math, os, sys, time
import numpy as np
import ngsolve as ng
from scipy.optimize import least_squares
import em, fem
import network as nw
from network import HERE
NAMES = {"lH_mm": "CH", "l1_mm": "T1", "l2_mm": "C2", "l3_mm": "C3", "l4_mm": "C4"}
KS = [1, 2, 3, 4, 5, 6, 7]
FREQ = [k * nw.F0 / 1e9 for k in KS]
LO, HI = {"lH_mm": 0.3, "l1_mm": 2.0, "l2_mm": 0.3, "l3_mm": 0.3, "l4_mm": 0.3}, {"lH_mm": 2.0, "l1_mm": 0.1, "l2_mm": 2.0, "l3_mm": 2.0, "l4_mm": 2.0}      # least length; greatest increase (PRD 05 section 4.6)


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


def solve_all(m, vel):
    """Z and dZ/dp at every frequency."""
    z, dz = [], []
    for f in FREQ:
        s = fem.solve(m, [f], order=em.ORDER)
        z.append(s.z[0]); dz.append(fem.shape_gradient(s, vel))
    return np.array(z), np.array(dz)


def met(z):
    return nw.metrics({k: nw.quantities(nw.two_port(q, f * 1e9), f * 1e9) for k, q, f in zip(KS, z, FREQ)})


def residual(z):
    """Violations only, scaled so that 1 is clearly wrong: reflection 0.1, |Z| at 2f 0.1 R_L, |Z| at 3f a factor 2, harmonics 3 dB."""
    r = met(z)
    h = lambda v: max(0.0, v)
    out = [h(r["reflection"][0] - r["reflection"][1]) / 0.1, h(r["Z2f"][0] - r["Z2f"][1]) / r["Z2f"][1], h(math.log2(r["Z3f"][1] / r["Z3f"][0]))]
    return np.array(out + [h(r[f"{k}f"][0] - r[f"{k}f"][1]) / 3 for k in KS[1:]])


def step(z, dz, now):
    """Smallest change of the lengths that removes the violations, Z linear in the lengths, at most 0.4 mm a step."""
    lo = np.array([max(-0.4, LO[n] - nw.VAL[n] - d) for n, d in zip(NAMES, now)])
    hi = np.array([min(0.4, HI[n] - d) for n, d in zip(NAMES, now)])
    f = lambda p: np.r_[residual(z + np.einsum("p,kpij->kij", p, dz)), 0.03 * (p + now)]
    return least_squares(f, np.clip(np.zeros(5), lo + 1e-9, hi - 1e-9), bounds=(lo, hi), x_scale=0.1, diff_step=1e-4, xtol=1e-10, ftol=1e-10).x


def show(r):
    return "  ".join(f"{k} {v[0]:.3g}" for k, v in r.items())


if __name__ == "__main__":
    t0, d, hist = time.time(), np.zeros(5), []
    for it in range(6):
        print(f"\nLengths against the design (mm): " + ", ".join(f"{n} {v:+.3f}" for n, v in zip(NAMES.values(), d)), flush=True)
        m, lay, info = em.start_model(dict(zip(NAMES, d)))
        em.adapt(m, lay)
        vel = velocities(m, lay, info)
        z, dz = solve_all(m, vel)
        r = met(z)
        print("  " + show(r), flush=True)
        if it == 0:
            print("\nGradient check at 1.83 GHz, each length moved by +0.02 and -0.02 mm: largest error of dZ against its size")
            worst = 0
            for i, n in enumerate(NAMES.values()):
                q = []
                for h in (0.02, -0.02):
                    fem.morph(m.mesh, [vel[i]], h)
                    q.append(fem.solve(m, [FREQ[1]], order=em.ORDER).z[0])
                cd = (q[0] - q[1]) / 0.04
                e = np.abs(cd - dz[1][i]).max() / np.abs(cd).max()
                worst = max(worst, e)
                print(f"  {n}: {e:.1e}")
            m.mesh.UnsetDeformation()
            print("GRADIENT CHECK " + ("PASS" if worst < 0.01 else "FAIL"))
            if worst >= 0.01:
                sys.exit(1)
            print("\nEffect of +0.1 mm on each length alone, from the gradient")
            sens = {}
            for i, n in enumerate(NAMES.values()):
                q = met(z + 0.1 * dz[:, i])
                sens[n] = {k: q[k][0] - r[k][0] for k in r}
                print(f"  {n}: " + "  ".join(f"{k} {v:+.3g}" for k, v in sens[n].items()))
        p = step(z, dz, d)
        pred = met(z + np.einsum("p,kpij->kij", p, dz))
        hist.append(dict(delta_mm=dict(zip(NAMES.values(), d.tolist())), metrics={k: v[0] for k, v in r.items()}, cost=float((residual(z) ** 2).sum())))
        print("  violation measure {:.3f}; next step (mm): ".format(hist[-1]["cost"]) + ", ".join(f"{n} {v:+.3f}" for n, v in zip(NAMES.values(), p)) + f"\n  predicted: {show(pred)}", flush=True)
        if np.abs(p).max() < 0.01:
            break
        d = d + p
    json.dump(dict(design_mm={n: nw.VAL[k] for k, n in NAMES.items()}, effect_of_plus_0p1_mm=sens, steps=hist, seconds=time.time() - t0), open(os.path.join(HERE, "results/lengths.json"), "w"), indent=1)
    print(f"whole run {time.time()-t0:.0f} s")
