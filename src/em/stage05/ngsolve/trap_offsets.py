"""First estimate, without a new field solution, of how far each capacitor branch is off: a change of a tuning length is taken as a change of the
series inductance at its port, with the inductance per length of the trace over our ground. T1 is not covered (lengths.py covers all five).
Uses the stored 8-port result of em.py. Run: timeout 45 python3 trap_offsets.py      Writes results/trap_offsets.txt"""
import math, os
import numpy as np
from scipy.optimize import brentq, least_squares
import network as nw
from network import HERE
run = np.load(os.path.join(HERE, "results/stage05_8port_Y.npz"))
Z = {round(f / nw.F0): np.linalg.inv(y) for f, y in zip(run["f"], run["Y"]) if abs(f / nw.F0 - round(f / nw.F0)) < 1e-6}
B = ["CH", "C2", "C3", "C4"]
NH_MM = float(nw.net.per_length(nw.net.STUB_W)[0]) * 1e6                  # nH per mm


def metrics(mm):
    q = {}
    for k, z in Z.items():
        f, z = k * nw.F0, z.copy()
        for n, d in zip(B, mm):
            i = nw.PORTS.index(n)
            z[i, i] += 2j * math.pi * f * d * NH_MM * 1e-9
        q[k] = nw.quantities(nw.two_port(z, f), f)
    return nw.metrics(q)


def violations(mm):
    r, h = metrics(mm), lambda v: max(0.0, v)
    out = [h(r["reflection"][0] - r["reflection"][1]) / 0.1, h(r["Z2f"][0] / r["Z2f"][1] - 1), h(math.log2(r["Z3f"][1] / r["Z3f"][0]))]
    return np.array(out + [h(r[f"{k}f"][0] - r[f"{k}f"][1]) / 3 for k in range(2, 8)])


lines = [f"Inductance of the tuning trace: {NH_MM:.3f} nH/mm", "", "Effect of one length alone, 0.10 mm shorter / longer (from the stored design)"]
keys = ["reflection", "Z2f", "Z3f", "loss", "2f", "3f", "4f", "5f"]
lines.append(f"{'':14s}" + "".join(f"{k:>11s}" for k in keys))
show = lambda n, r: lines.append(f"{n:14s}" + "".join(f"{r[k][0]:11.3f}" for k in keys))
show("as drawn", metrics(np.zeros(4)))
for i, n in enumerate(B):
    for d in (-0.1, 0.1):
        show(f"{n} {d:+.2f} mm", metrics(d * np.eye(4)[i]))
len0 = np.array([nw.VAL[k] for k in ("lH_mm", "l2_mm", "l3_mm", "l4_mm")])
s = least_squares(lambda p: np.r_[violations(p), 0.03 * p], np.zeros(4), bounds=(0.3 - len0, 2.0), x_scale=0.1, diff_step=1e-5, xtol=1e-12, ftol=1e-12)
lines += ["", "Smallest changes of the four lengths that remove the violations as far as they can (T1 and the loops as drawn)",
          "  " + ", ".join(f"{n} {d:+.3f} mm ({100*d/l:+.0f} %)" for n, d, l in zip(B, s.x, len0)), f"  sum of squared violations {sum(violations(np.zeros(4))**2):.1f} -> {sum(violations(s.x)**2):.3f}"]
show("after", metrics(s.x))
open(os.path.join(HERE, "results/trap_offsets.txt"), "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
