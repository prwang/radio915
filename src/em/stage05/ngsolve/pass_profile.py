"""Where the assembly and the error indicators of one refinement pass spend their time, on the adapted mesh of the stored field result (field.py):
wall and CPU time of each kind of operation (CPU over wall: the cores that work). Run: python3 pass_profile.py    (FEM, outside the 45 s limit)
Writes results/pass_profile.txt"""
import os, resource, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "../..")]
import numpy as np
import ngsolve as ng
import fem
import field
S, PHASE = {}, ["set-up"]


def cpu():
    r = resource.getrusage(resource.RUSAGE_SELF); return r.ru_utime + r.ru_stime


def wrap(owner, name, label):
    f = getattr(owner, name)
    def w(*a, **k):
        t, c = time.time(), cpu(); r = f(*a, **k)
        q = S.setdefault((PHASE[0], label), [0.0, 0.0, 0]); q[0] += time.time() - t; q[1] += cpu() - c; q[2] += 1
        return r
    setattr(owner, name, w)


def phase(name, f):
    def w(*a, **k):
        PHASE[0] = name; t, c = time.time(), cpu(); r = f(*a, **k)
        S[(name, "WHOLE")] = [time.time() - t, cpu() - c, 1]; PHASE[0] = "other"; return r
    return w


for owner, name, label in ((ng.BilinearForm, "Assemble", "BilinearForm.Assemble"), (ng.LinearForm, "Assemble", "LinearForm.Assemble"), (np, "argsort", "numpy argsort"),
                           (np, "searchsorted", "numpy searchsorted"), (ng, "Integrate", "Integrate"), (ng.GridFunction, "Set", "GridFunction.Set"),
                           (fem, "thickness", "thickness (Python loop over elements)")):
    wrap(owner, name, label)
lay = field.g.layout()
m = field.start_model(lay)
m.mesh = field.load(lay)["mesh"]
fem.assemble = phase("assembly", fem.assemble)
sol = fem.solve(m, field.F_ADAPT, order=field.ORDER)
err, tensor = phase("indicators", fem.indicators)(sol, field.goals(sol, field.feed_z0(lay)))
out = [f"{m.mesh.ne} tetrahedra, {sol.fes.ndof} unknowns; seconds of wall time, CPU time and the cores that work (CPU / wall)"]
for ph in ("assembly", "indicators"):
    w, c, _ = S[(ph, "WHOLE")]
    out.append(f"{ph}: {w:.1f} s wall, {c:.1f} s CPU, {c / w:.1f} cores")
    rest_w, rest_c = w, c
    for (p, label), (ww, cc, n) in sorted(S.items(), key=lambda x: -x[1][0]):
        if p == ph and label != "WHOLE":
            out.append(f"  {label:40s} {n:4d} calls {ww:6.1f} s wall {cc:6.1f} s CPU {cc / max(ww, 1e-9):5.1f} cores")
            rest_w -= ww; rest_c -= cc
    out.append(f"  {'everything else (Python, numpy, files)':40s}            {rest_w:6.1f} s wall {rest_c:6.1f} s CPU {rest_c / max(rest_w, 1e-9):5.1f} cores")
print("\n".join(out))
open(os.path.join(HERE, "results/pass_profile.txt"), "w").write("\n".join(out) + "\n")
