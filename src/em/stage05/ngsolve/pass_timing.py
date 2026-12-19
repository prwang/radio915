"""Wall-clock time of each step of one refinement pass on the adapted mesh of the stored field result of the final stage (field.py), with the current solver:
assembly, the solver (analysis, factorisation and solution at the three adaption frequencies), error indicators, edge splits, new mesh.
Run: python3 pass_timing.py        (FEM: outside the 45 s limit of src/CLAUDE.md rule 1). Writes results/pass_timing.txt"""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "../..")]
import ngsolve as ng
import fem
import field
from edgesplit import Tets
T, lines = {}, []


def timed(name, f):
    def w(*a, **k):
        t = time.time(); r = f(*a, **k); T[name] = T.get(name, 0) + time.time() - t; return r
    return w


t0 = time.time()
lay = field.g.layout()
m = field.start_model(lay)
T["start model (geometry, area checks)"] = time.time() - t0
t = time.time(); m.mesh = field.load(lay)["mesh"]; T["read adapted mesh"] = time.time() - t
fem.assemble = timed("assembly of K, M, S, B and port vectors", fem.assemble)
t = time.time(); sol = fem.solve(m, field.F_ADAPT, quiet=False, order=field.ORDER); T["solve (all)"] = time.time() - t
t = time.time(); cells = Tets(m.mesh); cells.round_walls([(x, y, field.g.PAR["via_drill_mm"] / 2) for x, y in lay["vias"]]); T["edge-split structure of the mesh"] = time.time() - t
t = time.time(); err, tensor = fem.indicators(sol, field.goals(sol, field.feed_z0(lay))); T["error indicators (the goals of field.py)"] = time.time() - t
t = time.time(); cells.split((err / err.sum(axis=1)[:, None]).sum(axis=0), tensor, 0.6, 20.0, 0.2); T["edge splits"] = time.time() - t
t = time.time(); new = cells.mesh(); T["new mesh"] = time.time() - t
T["solver: analysis, factorisations, solutions, reading"] = T["solve (all)"] - T["assembly of K, M, S, B and port vectors"]
lines.append(f"{m.mesh.ne} tetrahedra, {sol.fes.ndof} unknowns -> {new.ne} tetrahedra; frequencies {field.F_ADAPT} GHz")
for k in ("start model (geometry, area checks)", "read converged mesh", "assembly of K, M, S, B and port vectors", "solver: analysis, factorisations, solutions, reading",
          "error indicators (the goals of field.py)", "edge-split structure of the mesh", "edge splits", "new mesh"):
    lines.append(f"  {k:55s} {T[k]:7.1f} s")
p = sum(T[k] for k in ("assembly of K, M, S, B and port vectors", "solver: analysis, factorisations, solutions, reading", "error indicators (the goals of field.py)", "edge splits", "new mesh"))
lines.append(f"  {'one pass (assembly to new mesh)':55s} {p:7.1f} s")
print("\n".join(lines))
open(os.path.join(HERE, "results/pass_timing.txt"), "w").write("\n".join(lines) + "\n")
