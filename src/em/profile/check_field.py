"""End-to-end check of a solver build through the field solver: Murata's fixture with a 2.4 pF part (start mesh, order 3) at 0.915, 1.83 and
2.745 GHz. Prints unknowns, the reciprocity error of Z and Z itself; with two drivers it prints the largest relative difference of Z.
python3 check_field.py [driver ...]      (default: the current build, cache/mumps_ports)"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "../../geometry")]
import numpy as np
from ngsolve import CF
import fem
import cap0402 as c
from cap0402_geometry import start
FIT = json.load(open(os.path.join(HERE, "../cap0402/fit.json")))["parts"]
c.PAR["electrode_mm"][0] = FIT["2.4"]["width_mm"]
mesh, info = start("part")
up = CF((0, 0, 1 / info["w"]))
m = fem.Model(mesh, {"air": 1.0, "sub": c.FIX["er"] * (1 - 1j * c.FIX["tand"])}, {"abc_air": 1.0, "abc_sub": c.FIX["er"]}, "cu|gnd|elec|slide",
              {"IN": up, "OUT": up, "CAP": CF((0, 1 / FIT["2.4"]["width_mm"], 0))})
zs = []
for exe in sys.argv[1:] or [None]:
    if exe:
        fem.build_driver = lambda exe=exe: exe
    sol = fem.solve(m, [0.915, 1.83, 2.745], order=3)
    zs.append(sol.z)
    print(f"{exe or 'current build'}: {sol.fes.ndof} unknowns, reciprocity {sol.recip:.1e}, Z11 at 0.915 GHz {sol.z[0][0, 0]:.6f}")
for z in zs[1:]:
    print(f"largest difference of Z against the first driver: {np.abs(z - zs[0]).max() / np.abs(zs[0]).max():.1e}")
