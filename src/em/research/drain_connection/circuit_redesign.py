import sys, os
os.chdir("/home/ubuntu/tx915_stage_PRDs/src/prototypes"); sys.path.insert(0, ".")
neck = float(sys.argv[1]); sys.argv = ["x"]
import numpy as np, json, time, epc2038_sizing as e
e.L_PKG = e.L_DIE + neck * 1e-9
import output_network_printed as n
R = json.load(open("results/output_network_printed.json"))
n.CAL["v"] = n.jnp.array(R["calibration"]); n.HI[0] = 10.0; n.LO[1] = 0.3; n.LO[4] = 0.3; n.LO[6] = 0.3; n.LO[8] = 1.5; n.LO[9] = 2.0
x0 = [R["values"][k] for k in n.NAMES]
def rep(lab, x):
    r, h, l = n._evaluate(n.jnp.asarray(x), n.CAL["v"], n.KL0, n.TOL0)
    print(f"neck {neck} {lab}: refl {float(r[0]):.3f} Z2f {float(r[1])*n.R_L:.1f} Z3f {n.R_L/float(r[2]):.0f} loss {float(l[0]):.3f} worst margin {n.margins(x).min():.4f} hd " + " ".join(f"{float(v):.1f}" for v in h), flush=True)
rep("stored values", x0)
n.BUDGET["left"] = 15
for lab, free in (("caps continuous", n.CAPS + n.PRINTED), ("printed only", n.PRINTED)):
    r = n.optimise(x0, sorted(free), maxiter=150)
    if r: rep(lab, r[1]); print("   ", {k: round(v, 2) for k, v in zip(n.NAMES, r[1])})
    else: print(f"neck {neck} {lab}: no point meets the conditions")
