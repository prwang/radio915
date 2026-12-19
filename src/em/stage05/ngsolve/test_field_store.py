"""Test of the field layer's storage (field.result) on a toy geometry, with a small field solution (about 20 s): a microstrip line 3 mm long on a 0.5 mm
laminate, a port sheet under each end (A, B), one geometric unknown: the line's length (the middle of the line stretches, its far end with port B moves
to +x). The runs database and the solver's scratch (fem.CACHE, with its own build of the solver driver) of this test lie in a temporary folder.
  1. The first call computes: adaption (two passes, the port goals of fem.port_goals), Z and the adjoint dZ/dp at the step frequencies, the gradient
     check by the moved mesh, the sweep at the rest of the frequencies; the record holds Z at every sweep frequency, dZ/dp at the step frequencies (one
     unknown, 2 x 2 ports), and the check (largest error below 0.01).
  2. The second call with the same geometry key and code reads the record back (no step computed) with the same Z and dZ/dp; runs.stored finds it, and
     a geometry key that was not solved is not found.
Run: timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python test_field_store.py
"""
import os, sqlite3, sys, tempfile, time
import numpy as np
import field, fem, runs
import ngsolve as ng
t0 = time.time()
TMP = tempfile.mkdtemp(prefix="field_store_")
runs.DIR, runs.DB, fem.CACHE = os.path.join(TMP, "runs"), os.path.join(TMP, "runs.sqlite"), TMP        # the solver's scratch too: a field.py run is not disturbed
LENGTH, ER, F_STEP, F_SWEEP = 3.0, 3.0, [1.0, 2.0], [0.5, 1.0, 2.0]


def build():
    """Toy geometry: laminate 4 x 2 x 0.5 mm, air to 1.5 mm above, a 0.5 mm wide line of 0.035 mm copper from x 0.5 mm, port sheets A and B under its ends."""
    from netgen.occ import Box, Pnt, Face, Wire, Segment, Glue, OCCGeometry
    x0, x1 = 0.5, 0.5 + LENGTH
    sub = Box(Pnt(0, -1, -0.5), Pnt(4.5, 1, 0))
    air = Box(Pnt(0, -1, -0.5), Pnt(4.5, 1, 1.5)) - sub
    line = Box(Pnt(x0, -0.25, 0), Pnt(x1, 0.25, 0.035))
    line.faces.name = "cu"
    air.faces.name = sub.faces.name = "interface"
    air = air - line
    air.mat("air"); sub.mat("sub")
    sheets = []
    for n, x in (("A", x0), ("B", x1)):
        q = [Pnt(x, -0.25, -0.5), Pnt(x, 0.25, -0.5), Pnt(x, 0.25, 0), Pnt(x, -0.25, 0)]
        f = Face(Wire([Segment(a, b) for a, b in zip(q, q[1:] + q[:1])]))
        f.faces.name = n
        sheets.append(f)
    shape = Glue([air, sub] + sheets)
    for f in shape.faces:
        (ax, ay, az), (cx, cy, cz) = f.bounding_box
        c, near = f.center, lambda a, b: abs(a - b) < 1e-6
        if f.name in ("A", "B"):
            continue
        if near(az, -0.5) and near(cz, -0.5):
            f.name = "gnd"
        elif near(ax, cx) and (near(ax, 0) or near(ax, 4.5)) or near(ay, cy) and (near(ay, -1) or near(ay, 1)) or near(az, 1.5) and near(cz, 1.5):
            f.name = "abc_sub" if cz < 1e-6 else "abc_air"
        elif near(az, 0) and near(cz, 0):
            f.name = "cu" if x0 < c.x < x1 and abs(c.y) < 0.25 else "interface"
    with ng.TaskManager():
        mesh = ng.Mesh(OCCGeometry(shape).GenerateMesh(maxh=0.6))
    up = ng.CF((0, 0, 1 / 0.5))
    return fem.Model(mesh, {"air": 1.0, "sub": ER * (1 - 0.002j)}, {"abc_air": 1.0, "abc_sub": ER}, "cu|gnd", {"A": up, "B": up})


def adapt_mesh(m, run):
    _, hist, ok = fem.adapt(m, [2.0], lambda s: np.abs(s.z[0]).ravel(), 1e-9, run, INPUTS, CODE, order=2, max_pass=2)
    return hist, ok


def motion_at(p):
    x = p[:, 0]
    ramp = lambda q, a, b: np.clip((q - a) / (b - a), 0, 1)
    return {"length_mm": {0: ramp(x, 1.5, 2.5) * (1 - ramp(x, 4.2, 4.5))}}


CODE = [build, adapt_mesh, motion_at, (LENGTH, ER)] + field.FIELD_CODE
INPUTS = dict(geometry=f"toy line {LENGTH} mm")


def uses(name):
    with sqlite3.connect(runs.DB) as c:
        return [q[0] for q in c.execute("select u.computed from uses u join steps s on s.key = u.key where s.name = ? order by u.at", (name,))]


args = ("toy", CODE, INPUTS, build, adapt_mesh, motion_at, F_STEP, F_SWEEP, 2.0)
r1 = field.result(*args, order=2, h=1e-3)
t1 = time.time() - t0
r2 = field.result(*args, order=2, h=1e-3)
ok1 = (r1["z_sweep"].shape == (3, 2, 2) and r1["dz"].shape == (2, 1, 2, 2) and np.allclose(r1["f_sweep"], F_SWEEP) and max(r1["gradient_check"]) < 0.01
       and np.abs(r1["dz"]).max() > 0)
print(f"1. computed in {t1:.0f} s: {r1['tets']} tetrahedra, {r1['ndof']} unknowns; Z at {[float(f) for f in r1['f_sweep']]} GHz, dZ/dp {r1['dz'].shape} (frequency, unknown, port, port), "
      f"largest |dZ/dp| {np.abs(r1['dz']).max():.3g} ohm/mm; gradient check {max(r1['gradient_check']):.1e}")
found = runs.stored("field result", CODE, INPUTS)
missing = runs.stored("field result", CODE, dict(geometry="toy line 3.01 mm"))
ok2 = (uses("field result") == [1, 0] and np.array_equal(r1["z_sweep"], r2["z_sweep"]) and np.array_equal(r1["dz"], r2["dz"]) and found is not None
       and np.array_equal(found["dz"], r1["dz"]) and missing is None)
print(f"2. 'field result' computed / read back over the two calls: {uses('field result')}; second call the same Z and dZ/dp: "
      f"{np.array_equal(r1['z_sweep'], r2['z_sweep']) and np.array_equal(r1['dz'], r2['dz'])}; runs.stored finds it: {found is not None}, an unsolved geometry: {missing}")
print(f"Whole test {time.time() - t0:.0f} s")
ok = ok1 and ok2
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 2)
