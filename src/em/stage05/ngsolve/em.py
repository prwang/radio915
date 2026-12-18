"""Stage 05 output network, 3D field solution (PRD 05 task 05-EM-2) with the common blocks of src/em/fem.py.

Ports: P1 drain land to both source lands (two sheets in parallel), P2 vertical sheet on the board edge from the ground plane to the 50 ohm line,
and one port per capacitor site, where the capacitor is attached afterwards (network.py). The mesh is refined for what the stage is designed on: Z at the
intrinsic drain and the transfer from there to the load at 915, 1830 and 2745 MHz, with the capacitors attached, each to its tolerance (network.TOL).
It stops when the estimated remaining error of all six is within tolerance in two passes running; a frequency sweep on the final mesh follows.
Look at the pictures of render.py first. Run: python3 em.py        (FEM: outside the 45 s limit of src/CLAUDE.md rule 1)
"""
import json, math, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "../..")]
import fem
import runs
import network as nw
g = nw.g
F_ADAPT, ORDER = [0.915, 1.83, 2.745], 3
F_SWEEP = sorted({0.5, 0.7, 0.85, 1.0, 1.2, 1.5, 1.6, 1.7, 1.95, 2.1, 2.3, 2.5, 2.9, 3.2, 4.1, 5.0, 6.0} | {round(c * k / 1e9, 6) for c in nw.CHANNELS for k in range(1, 8)})     # f0 to 7f0 of the three channels exactly: the traps are too sharp to interpolate


def start_model(lengths=None):
    """Start mesh with no size limit except what the geometry forces, with area checks, as a fem.Model; and the layout."""
    import ngsolve as ng
    from netgen.occ import OCCGeometry
    lay = g.layout(lengths)
    shape, info = g.solid(lay)
    with ng.TaskManager():
        mesh = ng.Mesh(OCCGeometry(shape).GenerateMesh(maxh=15, grading=0.9, curvaturesafety=1.0, segmentsperedge=0.3))
    mesh.Curve(2)
    want = {n: sum(p.area for p, *_ in v) for n, v in lay["ports"].items()}
    w2, h2 = g.p2_sheet(lay)
    want["P2"] = w2 * h2
    got = {n: ng.Integrate(1, mesh, ng.BND, definedon=mesh.Boundaries(n)) for n in want}
    # bare laminate surface: everything at z = 0 that is neither copper nor a port sheet
    want["bare laminate"] = (lay["x_edge"] - info["x0"]) * (info["y1"] - info["y0"]) - lay["copper"].area - sum(p.area for v in lay["ports"].values() for p, *_ in v)
    got["bare laminate"] = ng.Integrate(ng.IfPos(1e-6 - ng.z * ng.z, 1, 0), mesh, ng.BND, definedon=mesh.Boundaries("interface"))
    bad = [n for n in want if abs(got[n] - want[n]) > (0.01 if n == "bare laminate" else 0.02 * want[n])]
    print(f"start mesh: {mesh.ne} tetrahedra; port and laminate areas " + ("PASS" if not bad else f"FAIL {bad}"), flush=True)
    if bad:
        sys.exit(1)
    ports = {}
    for n, parts in lay["ports"].items():
        wt = sum(w for _, _, w, _ in parts)
        (dx, d0), d1 = parts[0][1], parts[-1][1][1]
        ports[n] = ng.CF((dx / wt, (ng.IfPos(ng.y, d0, d1) if len(parts) > 1 else d0) / wt, 0))
        if n == "P1":
            ports["P2"] = ng.CF((0, 0, 1 / w2))
    assert list(ports) == nw.PORTS
    return fem.Model(mesh, {"air": 1.0, "sub": g.ER * (1 - 1j * g.TAND)}, {"abc_air": 1.0, "abc_sub": g.ER}, "cu|gnd", ports), lay, info


def goals(sol):
    out = []
    for q, f in enumerate(F_ADAPT):
        i, j, zi, t = nw.loaded(sol.z[q], f * 1e9)
        ti, tt = nw.tolerances(f * 1e9, zi, t)
        out += [(q, i, i, ti), (q, i, j, tt)]
    return out


def model_code():
    """What the model and the goals are made of, for the keys of the checkpoints (runs.py)."""
    root = g.ROOT
    return [os.path.join(HERE, f) for f in ("em.py", "network.py")] + [os.path.join(root, f) for f in ("geometry/stage05.py", "params/stage05.yaml", g.PAR["network"],
            "prototypes/output_network_printed.py", "prototypes/epc2038_sizing.py", "prototypes/data/murata_gjm1555.json", "em/cap0402/sheet.json")]


def adapt(m, lay, run, lengths=None):
    """Adaption for the six goals; the values are in units of their tolerances. Each pass is a checkpoint of run."""
    z_all, unit = [], []

    def quantity(sol):
        z_all.append(sol.z.copy())
        v = [nw.loaded(z, f * 1e9)[2:] for z, f in zip(sol.z, F_ADAPT)]
        u = np.ravel([nw.tolerances(f * 1e9, *q) for f, q in zip(F_ADAPT, v)])
        unit.append(u)
        return np.ravel(v) / unit[0]
    sol, hist, ok = fem.adapt(m, F_ADAPT, quantity, 1.0, run, dict(lengths=lengths or g.trim()), model_code(), keep=dict(z_all=z_all, unit=unit), order=ORDER, goals=goals, max_unknowns=2.5e6,
                              circles=[(x, y, g.PAR["via_drill_mm"] / 2) for x, y in lay["vias"]])
    for h, z in zip(hist, z_all):
        h["z"] = [[[c.real, c.imag] for c in q.ravel()] for q in z]
    return sol, hist, ok


def main():
    t0 = time.time()
    out = os.path.join(HERE, "results")
    os.makedirs(os.path.join(HERE, "cache"), exist_ok=True)
    m, lay, _ = start_model()
    m.mesh.ngmesh.Save(os.path.join(HERE, "cache/start.vol"))
    run = runs.Run("em")
    _, hist, ok = adapt(m, lay, run)
    m.mesh.ngmesh.Save(os.path.join(HERE, "cache/converged.vol"))
    sol = fem.stored_solve(run, "frequency sweep", m, F_SWEEP, None, model_code(), order=ORDER)
    np.savez_compressed(os.path.join(out, "stage05_8port_Y.npz"), f=np.array(F_SWEEP) * 1e9, Y=np.linalg.inv(sol["z"]), ports=m.names, ndof=sol["ndof"], tets=m.mesh.ne, recip=sol["recip"])
    json.dump(dict(f_adapt_ghz=F_ADAPT, tolerances=nw.TOL, converged=ok, passes=hist, seconds=time.time() - t0), open(os.path.join(out, "adaption.json"), "w"), indent=1)
    run.finish()
    print(f"whole run {time.time()-t0:.0f} s")


if __name__ == "__main__":
    main()
