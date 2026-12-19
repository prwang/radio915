"""Series inductance to attach to the flat port sheet of each capacitor site of the final stage, both stages (task 05-EM-1 b).

The stage model holds no capacitor body: each site is a flat port sheet across the gap between the lands, and the capacitor is an
equivalent circuit attached to it. The attached series inductance is L(body) - L(sheet), both solved on our laminate across the gap of that site:
the body is the one fitted to Murata's data on Murata's fixture (cap0402_fit.py), the sheet has the size of the site in the stage layout.
For comparison the value that the sheet model would need on Murata's fixture is given; the difference is what the height of the
current in the part (about 0.3 mm above the lands) adds on Murata's board, with its ground 0.10 mm below, and not on ours.
Run after cap0402_fit.py: python3 cap0402_sheet.py      Writes cap0402/sheet.json, read by stage05/ngsolve/network.py
"""
import functools, json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "../geometry")]
from ngsolve import CF
import numpy as np
import fem
import runs
import cap0402 as c
import final_stage as g
from cap0402_geometry import start
F = 1.83
W = 2 * math.pi * F * 1e9
RUN = runs.Run("cap0402_sheet")
CODE = [os.path.abspath(__file__), c.__file__, os.path.join(HERE, "cap0402_geometry.py")]
FIT = json.load(open(os.path.join(HERE, "cap0402/fit.json")))["parts"]
VAL = g.field_parts()
PART = {**{n: f"{VAL[n]:g}" for n in ("CH", "C2", "C3", "C4", "CB")}, **{n: "47" for n in ("CBY", "C_BLK", "C_BYP", "C_DEC", "C_IN")}}
# the field model's values (final_stage.field_parts, chosen by the field step); CBY (no part number yet), the input stage's C_BLK, C_BYP, C_IN and its
# 100 nF: no Murata data, the 47 pF body (the same 0402 case)
BOARD = {"Murata": dict(c.FIX), "ours": dict(c.FIX, h_mm=g.H_SUB, er=g.ER, tand=g.TAND, z0_ohm=50.0)}


def goals(sol):
    """One goal: the impedance between the line ends with the slit shorted, to 0.001 nH. Currents into all ports for 1 A at either end."""
    z, out = sol.z[0], []
    for e in (0, 1):
        i = np.zeros(len(z), complex); i[e] = 1
        if len(z) > 2:
            i[2] = -z[2, e] / z[2, 2]
        out.append(i)
    return [(0, out[0], out[1], 1e-3 * W * 1e-9)]


@functools.lru_cache(None)
def shunt_nh(board, kind, gap=None, width=None):
    """Shunt inductance of the fixture. width: of the electrode bar (part) or of the port sheet (sheet)."""
    c.FIX.clear(); c.FIX.update(BOARD[board])
    if gap:
        c.FIX["gap_a_mm"] = gap
    if kind == "part":
        c.PAR["electrode_mm"][0] = width
    mesh, info = start(kind, sheet_w=width if kind == "sheet" else None)
    up = CF((0, 0, 1 / info["w"]))
    ports = {"IN": up, "OUT": up}
    if kind != "short":
        ports["CAP"] = CF((0, 1 / width, 0))
    er = c.FIX["er"]
    m = fem.Model(mesh, {"air": 1.0, "sub": er * (1 - 1j * c.FIX["tand"])}, {"abc_air": 1.0, "abc_sub": er}, "cu|gnd|elec|slide" if kind == "part" else "cu|gnd", ports)

    def l(s):
        return np.linalg.inv(np.linalg.inv(s.z[0])[:2, :2])[1, 0].imag / W * 1e9
    sol, _, ok = fem.adapt(m, [F], l, 3e-3, RUN, dict(kind=kind, width=width, fix=c.FIX, par=c.PAR), CODE, order=3, goals=goals, circles=c.vias())
    assert ok
    return float(l(sol))


sites, ref = g.layout()["ports"], shunt_nh("Murata", "short")
out, txt = dict(f_ghz=F, sites={}), []
for s, v in PART.items():
    _, _, w, gap = sites[s][0]
    w, gap = round(w, 4), round(gap, 4)
    body, sheet = shunt_nh("ours", "part", gap, FIT[v]["width_mm"]), shunt_nh("ours", "sheet", gap, w)
    fix = FIT[v]["target_nh"] - (shunt_nh("Murata", "sheet", None, w) - ref)
    out["sites"][s] = dict(part=FIT[v]["part"], sheet_mm=[w, gap], murata_nh=FIT[v]["target_nh"], series_nh=body - sheet, series_on_murata_fixture_nh=fix)
    txt.append(f"{s:4s} {v:>4s} pF   sheet {w:.3f} x {gap:.3f} mm   Murata {FIT[v]['target_nh']:.3f}   sheet model on Murata's fixture {fix:.3f}   to attach on our board {body-sheet:.3f}   (taken off {fix-body+sheet:.3f}) nH")
json.dump(out, open(os.path.join(HERE, "cap0402/sheet.json"), "w"), indent=1)
print("\n" + "\n".join(txt))
