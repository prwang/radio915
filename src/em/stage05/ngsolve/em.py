"""Final stage, 3D field solution of both stages in one model (PRD 05 task 05-EM-2; input stage INPUT_STAGE.md) with the common blocks of src/em/fem.py.

Model: src/geometry/final_stage.py, 21 lumped ports (P1 drain, G gate, P2 50 ohm edge, RF_OUT the GRF2013's output, one per part, one per DC feed at the
edge of the board region). The parts and terminations are attached afterwards (network.py). The mesh is refined for what is judged: Z at the
intrinsic drain and the transfer from there to the load at 915, 1830 and 2745 MHz, and at 915 MHz also Z at the intrinsic gate, Z at RF_OUT and the
transfer from the intrinsic drain to the intrinsic gate (network.loaded), each to its tolerance (network.TOL, TOL_IN, TOL_GD). It stops when the
estimated remaining error of all twelve is within tolerance in two passes running; a frequency sweep on the final mesh follows (F_SWEEP: the
lowest points carry the quasi-static extension of the stability check below them, the log grid the stability check itself, f0 to 7f0 of the
three channels the harmonics).
Look at the pictures of render.py first. Run: nice -n 19 python3 em.py        (FEM: outside the 45 s limit of src/CLAUDE.md rule 1)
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
F_LOW = [0.1, 0.2, 0.3]                                                # GHz: the quasi-static extension below 0.1 GHz is fitted through these (network.quasi_static)
F_CHECK = 0.4                                                          # GHz: solved, and predicted by that extension: how far it holds
F_GRID = [round(0.5 * 10 ** (k / 24), 4) for k in range(28)]           # 0.5 to 6.5 GHz, 24 points a decade: the stability check (network.stability_j)
F_SWEEP = sorted(set(F_LOW + [F_CHECK] + F_GRID) | {round(c * k / 1e9, 6) for c in nw.CHANNELS for k in range(1, 8)})     # f0 to 7f0 of the three channels exactly: the traps are too sharp to interpolate
MAX_UNKNOWNS = 2.5e6                                                   # no further pass above this: a pass grows the mesh by up to 1.53 times, and MUMPS' own estimate
                                                                       # reaches fem.MEM_MB (45 GB) near 3.85 M unknowns (results/start_mesh.txt)


def start_model(lengths=None):
    """Start mesh with no size limit except what the geometry forces, with area checks, as a fem.Model; and the layout."""
    import ngsolve as ng
    from netgen.occ import OCCGeometry
    lay = g.layout(lengths)
    shape, info = g.solid(lay)
    with ng.TaskManager():
        mesh = ng.Mesh(OCCGeometry(shape).GenerateMesh(maxh=15, grading=0.9, curvaturesafety=1.0, segmentsperedge=0.3))
    mesh.Curve(2)
    want = {n: sum(p.area if len(u) == 2 else w * l for p, u, w, l in v) for n, v in lay["ports"].items()}
    got = {n: ng.Integrate(1, mesh, ng.BND, definedon=mesh.Boundaries(n)) for n in want}
    # bare laminate surface: everything at z = 0 that is neither copper nor a port sheet
    flat = sum(p.area for v in lay["ports"].values() for p, u, *_ in v if len(u) == 2)
    want["bare laminate"] = (lay["x_edge"] - info["x0"]) * (info["y1"] - info["y0"]) - lay["copper"].area - flat
    got["bare laminate"] = ng.Integrate(ng.IfPos(1e-6 - ng.z * ng.z, 1, 0), mesh, ng.BND, definedon=mesh.Boundaries("interface"))
    bad = [n for n in want if abs(got[n] - want[n]) > (0.01 if n == "bare laminate" else 0.02 * want[n])]
    print(f"start mesh: {mesh.ne} tetrahedra; port and laminate areas " + ("PASS" if not bad else f"FAIL {[(n, got[n], want[n]) for n in bad]}"), flush=True)
    if bad:
        sys.exit(1)
    ports = {}
    for n, parts in lay["ports"].items():
        wt = sum(w for _, _, w, _ in parts)
        u0, u1 = parts[0][1], parts[-1][1]
        if len(u0) == 3:
            ports[n] = ng.CF((0, 0, 1 / wt))
        else:                                                         # P1 and G: two sheets mirrored in y, the first at y > 0
            ports[n] = ng.CF((u0[0] / wt, (ng.IfPos(ng.y, u0[1], u1[1]) if len(parts) > 1 else u0[1]) / wt, 0))
    assert list(ports) == nw.PORTS
    return fem.Model(mesh, {"air": 1.0, "sub": g.ER * (1 - 1j * g.TAND)}, {"abc_air": 1.0, "abc_sub": g.ER}, "cu|gnd", ports), lay, info


def goals(sol):
    out = []
    for q, f in enumerate(F_ADAPT):
        ld = nw.loaded(sol.z[q], f * 1e9)
        out += [(q, i, j, t) for (i, j), t in zip(nw.goal_pairs(ld, f * 1e9), nw.tolerances(f * 1e9, ld))]
    return out


def model_code():
    """What the model and the goals are made of, for the keys of the checkpoints (runs.py)."""
    root, p = g.ROOT, "prototypes/"
    return [os.path.join(HERE, f) for f in ("em.py", "network.py")] + [os.path.join(root, f) for f in (
        "geometry/final_stage.py", "params/stage05.yaml", g.PAR["network"], p + "output_network_printed.py", p + "input_stage.py", p + "results/input_stage.json",
        p + "results/final_stage_drive.json", p + "data/stage05_field_trim.json", p + "data/input_stage_field_trim.json", p + "epc2038_sizing.py",
        p + "drain_hb.py", p + "data/murata_gjm1555.json", "em/cap0402/sheet.json")]


def adapt(m, lay, run, lengths=None):
    """Adaption for the twelve goals; the values are in units of their tolerances. Each pass is a checkpoint of run."""
    z_all, unit = [], []

    def quantity(sol):
        z_all.append(sol.z.copy())
        ld = [nw.loaded(z, f * 1e9) for z, f in zip(sol.z, F_ADAPT)]
        v = np.concatenate([nw.goal_values(q, f * 1e9) for q, f in zip(ld, F_ADAPT)])
        unit.append(np.concatenate([nw.tolerances(f * 1e9, q) for q, f in zip(ld, F_ADAPT)]))
        return v / unit[0]
    sol, hist, ok = fem.adapt(m, F_ADAPT, quantity, 1.0, run, dict(lengths=lengths or g.trim()), model_code(), keep=dict(z_all=z_all, unit=unit), order=ORDER, goals=goals,
                              max_unknowns=MAX_UNKNOWNS, circles=[(x, y, g.PAR["via_drill_mm"] / 2) for x, y in lay["vias"]])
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
    np.savez_compressed(os.path.join(out, "final_stage_Y.npz"), f=np.array(F_SWEEP) * 1e9, Y=np.linalg.inv(sol["z"]), ports=m.names, ndof=sol["ndof"], tets=m.mesh.ne, recip=sol["recip"])
    json.dump(dict(f_adapt_ghz=F_ADAPT, tolerances=dict(drain=nw.TOL, input=nw.TOL_IN, drain_to_gate=nw.TOL_GD), converged=ok, passes=hist, seconds=time.time() - t0),
              open(os.path.join(out, "adaption.json"), "w"), indent=1)
    run.finish()
    print(f"whole run {time.time()-t0:.0f} s")


if __name__ == "__main__":
    main()
