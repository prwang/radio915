"""Fit the 0402 body to Murata's data on Murata's fixture (task 05-EM-1 b).

Part alone = shunt inductance of the fixture with the part (slit shorted) minus that of the lands and via without the part, both from
Z21 between the two ends of the through line. One unknown per part: the width of the electrode bar, which
stays at mid height because the part can be mounted either way up. Newton with the exact shape gradient on
one adapted mesh that is moved, not rebuilt. First the gradient is checked: Taylor remainders must fall as h^2.
Run: python3 cap0402_fit.py [taylor]      look at the pictures of cap0402_geometry.py first
"""
import json, math, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "../geometry")]
import fem
import runs
import ngsolve as ng
import cap0402 as c
from cap0402_geometry import start
from ngsolve import CF
ORDER = 3
F = 1.83                                                                  # GHz: second harmonic, where the branches are tuned
W = 2 * math.pi * F * 1e9
MUR = json.load(open(os.path.join(HERE, "../prototypes/data/murata_gjm1555.json")))["parts"]


WIDTH = ng.Parameter(c.PAR["electrode_mm"][0])                             # present width of the bar and of the slit port


def model(kind):
    mesh, info = start(kind)
    up = CF((0, 0, 1 / info["w"]))
    ports = {"IN": up, "OUT": up}
    if kind == "part":
        ports["CAP"] = CF((0, 1 / WIDTH, 0))
    er = c.FIX["er"]
    return fem.Model(mesh, {"air": 1.0, "sub": er * (1 - 1j * c.FIX["tand"])}, {"abc_air": 1.0, "abc_sub": er}, "cu|gnd|elec|slide" if kind == "part" else "cu|gnd", ports)


def goals(sol):
    """One goal: the impedance between the line ends with the slit shorted, to 0.001 nH. Currents into all ports for 1 A at either end."""
    z, out = sol.z[0], []
    for e in (0, 1):
        i = np.zeros(len(z), complex); i[e] = 1
        if len(z) > 2:
            i[2] = -z[2, e] / z[2, 2]
        out.append(i)
    return [(0, out[0], out[1], 1e-3 * W * 1e-9)]


def shunt(z, dz=None):
    """Z21 [ohm] between the line ends with the slit shorted, and its derivative."""
    y = np.linalg.inv(z)
    z2 = np.linalg.inv(y[:2, :2])
    if dz is None:
        return z2[1, 0]
    return z2[1, 0], (z2 @ (y @ dz @ y)[:2, :2] @ z2)[1, 0]


nh = lambda z: z.imag / W * 1e9
t0 = time.time()
print(f"Fixture at {F} GHz; limit of the remaining error 0.003 nH")
RUN = runs.Run("cap0402_fit")
CODE = [os.path.abspath(__file__), c.__file__, os.path.join(HERE, "cap0402_geometry.py")]
ms = model("short")
sol, _, ok1 = fem.adapt(ms, [F], lambda s: nh(shunt(s.z[0])), 3e-3, RUN, dict(kind="short", fix=c.FIX, par=c.PAR), CODE, order=ORDER, goals=goals, circles=c.vias())
ref = shunt(sol.z[0])
mp = model("part")
sol, hist, ok2 = fem.adapt(mp, [F], lambda s: nh(shunt(s.z[0])), 3e-3, RUN, dict(kind="part", fix=c.FIX, par=c.PAR), CODE, order=ORDER, goals=goals, circles=c.vias())
h0 = c.PAR["electrode_mm"][0]
vel = fem.velocity(mp.mesh, (1, 0, 0), "elec|CAP", free="slide", amount=ng.x / h0)
print(f"lands and via alone {nh(ref):.4f} nH; with the part {nh(shunt(sol.z[0])):.4f} nH; part alone with a {h0} mm bar: {nh(shunt(sol.z[0])-ref):.4f} nH")


def at(width, slope=True):
    fem.morph(mp.mesh, [vel], width - h0)
    WIDTH.Set(width)
    s = fem.solve(mp, [F], order=ORDER)
    if not slope:
        return shunt(s.z[0]) - ref
    z, d = shunt(s.z[0], fem.shape_gradient(s, [vel])[0, 0])
    return z - ref, d


z0, d0 = at(h0)
print(f"\nGradient check at {h0} mm: dL/dw = {nh(d0):.5f} nH/mm, dR/dw = {d0.real*1e3:.4f} mohm/mm\n   h mm      |L(h)-L(0)-h L'|  order    central difference nH/mm")
last, orders = None, []
for h in (0.02, 0.01, 0.005, 0.0025):
    a, b = at(h0 + h, False), at(h0 - h, False)
    r = abs(nh(a) - nh(z0) - h * nh(d0))
    if last:
        orders.append(math.log2(last / r))
    print(f"   {h:6.3f}    {r:.3e}        {orders[-1] if last else float('nan'):5.2f}    {(nh(a)-nh(b))/(2*h):.5f}")
    last, cd = r, (nh(a) - nh(b)) / (2 * h)
good = abs(cd / nh(d0) - 1) < 0.02 and min(orders) > 1.8
print("GRADIENT CHECK " + ("PASS" if good else "FAIL"))
if "taylor" in sys.argv or not good:
    sys.exit(0 if good else 1)

print("\nNewton on the width of the bar, one part at a time:")
out, p = {}, h0
for val, m in MUR.items():
    i = lambda q: float(np.interp(F * 1e9, m["f_hz"], m[q]))
    target = (i("x_ohm") + 1 / (W * m["c_pf"] * 1e-12)) / W * 1e9
    print(f"  {m['part']}: Murata {target:.4f} nH")
    keep = {}

    def f(q):
        z, d = at(q)
        keep["r"] = z.real
        return nh(z), nh(d)
    try:
        p, l, steps = fem.newton(f, target, p, 0.04, 0.45, 2e-4)
        out[val] = dict(part=m["part"], target_nh=target, width_mm=p, l_nh=l, r_body_ohm=keep["r"], r_murata_ohm=i("r_ohm"), steps=len(steps))
    except RuntimeError as err:
        print("    " + str(err))
        out[val], p = dict(part=m["part"], target_nh=target, error=str(err)), h0
json.dump(dict(f_ghz=F, converged=bool(ok1 and ok2), ref_nh=nh(ref), slope_nh_per_mm=nh(d0), taylor_orders=orders, adaption=hist, parts=out, seconds=time.time() - t0), open(os.path.join(HERE, "cap0402/fit.json"), "w"), indent=1)
print(f"whole run {time.time()-t0:.0f} s")
