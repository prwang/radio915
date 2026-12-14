"""Flat port sheet plus a series inductance, against the 3D body, when both are calibrated on Murata's fixture and then used on our board.

Sheet model: the port sheet lies across the gap at z = 0 as in the stage model; the series inductance L_s attached to it is what makes the fixture
give Murata's value. Both models are then put on the same lands and via on our laminate (0.762 mm, er 2.65) and their shunt
inductances are compared. Run after cap0402_fit.py: python3 cap0402_sheet.py
"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "../geometry")]
from ngsolve import CF
import numpy as np
import fem
import cap0402 as c
from cap0402_geometry import start
F = 1.83
W = 2 * math.pi * F * 1e9
FIT = json.load(open(os.path.join(HERE, "cap0402/fit.json")))["parts"]


def shunt_nh(kind, bar=None):
    if bar:
        c.PAR["electrode_mm"][0] = bar
    mesh, info = start(kind)
    up = CF((0, 0, 1 / info["w"]))
    ports = {"IN": up, "OUT": up}
    if kind != "short":
        ports["CAP"] = CF((0, 1 / (bar if kind == "part" else c.PAR["body_mm"][1]), 0))
    er = c.FIX["er"]
    m = fem.Model(mesh, {"air": 1.0, "sub": er * (1 - 1j * c.FIX["tand"])}, {"abc_air": 1.0, "abc_sub": er}, "cu|gnd|elec|slide" if kind == "part" else "cu|gnd", ports)

    def l(s):
        y = np.linalg.inv(s.z[0])[:2, :2]
        return np.linalg.inv(y)[1, 0].imag / W * 1e9
    sol, _, ok = fem.adapt(m, [F], l, 1e-3)
    assert ok
    return l(sol)


boards = {"Murata": {}, "ours": dict(h_mm=0.762, er=2.65, tand=0.003, z0_ohm=50.0)}
r = {}
for b, change in boards.items():
    c.FIX.update(change)
    r[b] = {"short": shunt_nh("short"), "sheet": shunt_nh("sheet"), **{v: shunt_nh("part", FIT[v]["width_mm"]) for v in ("2.4", "3.9")}}
out = dict(f_ghz=F, shunt_nh=r, parts={})
print("\nShunt inductance (nH), lands and via included: " + json.dumps({b: {k: round(v, 4) for k, v in q.items()} for b, q in r.items()}))
for v in ("2.4", "3.9"):
    ls = FIT[v]["target_nh"] - (r["Murata"]["sheet"] - r["Murata"]["short"])
    sheet, body = r["ours"]["sheet"] + ls, r["ours"][v]
    out["parts"][v] = dict(series_nh=ls, sheet_on_our_board_nh=sheet, body_on_our_board_nh=body)
    print(f"{v} pF: L_s = {ls:.3f} nH. On our board: sheet model {sheet:.3f} nH, 3D body {body:.3f} nH, sheet - body = {sheet-body:+.3f} nH")
json.dump(out, open(os.path.join(HERE, "cap0402/sheet.json"), "w"), indent=1)
