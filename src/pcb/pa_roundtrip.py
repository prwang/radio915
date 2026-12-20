"""Round-trip check of the PA block's KiCad unit (BACKLOG #28): read the board back with pcbnew, rebuild the field model's geometry from it and compare
with layout() of the stored design (src/geometry/final_stage.py), computed here afresh; nothing is taken from the exporter's tables except the
reference designators of the model's parts and the unit's frame (pa_unit.TWO_TERMINAL, ORIGIN).

Compared, in integer nanometres of the model frame, each within 1 um (TOL):
  1. copper: the board's F.Cu polygons of the unit against layout()["copper"] clipped to the block's box (the region less its margins on -x, +-y;
     the copper's +x end on +x); every polygon matched one to one, vertex for vertex after normalisation
  2. vias: centres against layout()["vias"]; the via pad inside its copper land
  3. pads: Q5 against the bump lands (final_stage.diamond), U8's pads 1, 3, 4 against the model's pin lands and 2, 5, 6, 7 inside its paddle shape,
     each 0402 part's pads against the model's copper under the 0.3 mm ends of its body, J1's pads against connector_j1() (centre and extent)
  4. every pad inside the model's copper, on a polygon of its own net
  5. each two-terminal part's pads on either side of the model's port sheet of that part, the sheet touching the copper under both pads
  6. kicad-cli DRC of the unit board: no shorts, no unconnected items
Ends with RESULT: PASS or RESULT: FAIL.
Run: timeout 45 ~/opt/ngsolve-venv/bin/python src/pcb/pa_roundtrip.py [board.kicad_pcb origin_x_mm origin_y_mm rotation_deg]
  (default: units/pa_block.kicad_pcb, origin (100, 100), rotation 0; on the front-end board give PA's origin and its rotation, for example 270, and
  step 6 is skipped: that board has its own DRC)
"""
import json
import math
import os
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pa_unit as u                                                     # noqa: E402  (frame and reference designators only)
g = u.g
import pcbnew                                                           # noqa: E402
import shapely                                                          # noqa: E402
from shapely.geometry import Point, Polygon, box                        # noqa: E402
from shapely.ops import unary_union                                     # noqa: E402

TOL = 1000                                                              # nm
PORT = {"CH capacitor": "CH", "C2 capacitor": "C2", "C3 capacitor": "C3", "C4 capacitor": "C4", "CB capacitor": "CB",
        "V_PA bypass capacitor": "CBY", "C_BLK capacitor": "C_BLK", "C_BYP capacitor": "C_BYP", "C_DEC capacitor": "C_DEC",
        "C_IN capacitor": "C_IN", "R_BIAS resistor": "R_BIAS", "R_EN resistor": "R_EN"}


def frame(origin_mm, rot):
    """Board nm -> model mm."""
    ox, oy = (round(v * 1e6) for v in origin_mm)
    c, s = round(math.cos(math.radians(rot)), 12), round(math.sin(math.radians(rot)), 12)

    def f(X, Y):
        dx, dy = X - ox, Y - oy
        ux, uy = round(dx * c - dy * s), round(dx * s + dy * c)
        return (ux + u.ORIGIN[0]) / 1e6, (u.ORIGIN[1] - uy) / 1e6
    return f


def chain(lc, f):
    return [f(lc.CPoint(i).x, lc.CPoint(i).y) for i in range(lc.PointCount())]


def polyset(ps, f):
    out = []
    for k in range(ps.OutlineCount()):
        out.append(Polygon(chain(ps.Outline(k), f), [chain(ps.Hole(k, h), f) for h in range(ps.HoleCount(k))]))
    return unary_union(out)


def nm_rings(p):
    p = shapely.normalize(p)
    return [np.rint(np.asarray(r.coords) * 1e6).astype(np.int64) for r in [p.exterior, *p.interiors]]


def hd(a, b):
    """Hausdorff distance [nm]."""
    return a.hausdorff_distance(b) * 1e6


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else u.UNIT
    origin = (float(sys.argv[2]), float(sys.argv[3])) if len(sys.argv) > 3 else (100.0, 100.0)
    rot = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
    f = frame(origin, rot)
    lay = g.layout()
    rg, m = lay["region"], g.PAR["air_side_mm"]
    bx = (rg["x0"] + m, rg["y0"] + m, lay["x_cu"], rg["y1"] - m)
    want_cu = lay["copper"].intersection(box(*bx))
    inside = box(*bx).buffer(1e-3)
    b = pcbnew.LoadBoard(path)
    bad = []

    # 1. copper
    got = []
    for d in b.GetDrawings():
        if d.GetClass() == "PCB_SHAPE" and d.GetLayer() == pcbnew.F_Cu and d.GetShape() == pcbnew.SHAPE_T_POLY:
            p = polyset(d.GetPolyShape(), f)
            if inside.contains(p):
                got.append((d.GetNetname(), p))
    want = list(want_cu.geoms)
    key = lambda rings: tuple(r.tobytes() for r in rings)
    wk = {key(nm_rings(p)): p for p in want}
    gk = {key(nm_rings(p)): (n, p) for n, p in got}
    exact = len(set(wk) & set(gk))
    worst = 0.0
    for p in want:
        near = [q for _, q in got if q.intersects(p)]
        if len(near) != 1:
            bad.append(f"copper polygon at {p.representative_point()}: {len(near)} board polygons on it")
            continue
        worst = max(worst, hd(p, near[0]))
    if len(got) != len(want) or worst > TOL:
        bad.append(f"copper: {len(got)} board polygons for {len(want)} model polygons, worst Hausdorff distance {worst:.0f} nm")
    print(f"1. copper: {len(want)} model polygons, {len(got)} on the board, {exact} identical in nm vertex for vertex, worst Hausdorff distance "
          f"{worst:.0f} nm; area {want_cu.area:.6f} / {unary_union([p for _, p in got]).area:.6f} mm2")
    net_of = lambda geom: [n for n, p in got if p.intersection(geom).area > 0.999 * geom.area]

    # 2. vias
    gv = []
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            x, y = f(t.GetPosition().x, t.GetPosition().y)
            if inside.contains(Point(x, y)):
                gv.append((x, y, pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)), t.GetNetname()))
    worst = 0.0
    for x, y in lay["vias"]:
        d = [math.hypot(x - a, y - c) * 1e6 for a, c, *_ in gv]
        worst = max(worst, min(d) if d else math.inf)
    pad_out = [(round(x, 3), round(y, 3), w) for x, y, w, n in gv if not want_cu.buffer(1e-6).contains(Point(x, y).buffer(w / 2, 64))]
    if len(gv) != len(lay["vias"]) or worst > TOL or pad_out or any(n != "GND" for *_, n in gv):
        bad.append(f"vias: {len(gv)} for {len(lay['vias'])}, worst {worst:.0f} nm, pads outside their land {pad_out}")
    dia = sorted({w for _, _, w, _ in gv})
    print(f"2. vias: {len(lay['vias'])} in the model, {len(gv)} on the board, worst centre distance {worst:.0f} nm; diameters {dia} mm "
          f"(drill {g.PAR['via_drill_mm']} mm), pads inside their land: {not pad_out}")

    # 3. - 5. footprints and pads
    fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
    named = {**lay["shapes"], **{n: p for n, (p, nt) in lay["input"].items()}}
    cu_all = unary_union(want)

    def pads(ref):
        out = []
        for pd in fps[ref].Pads():
            ps = pcbnew.SHAPE_POLY_SET()
            pd.TransformShapeToPolygon(ps, pcbnew.F_Cu, 0, 100, pcbnew.ERROR_INSIDE)
            out.append((pd.GetNumber(), pd.GetNetname(), polyset(ps, f), f(pd.GetPosition().x, pd.GetPosition().y)))
        return out

    worst3, n3, notes = 0.0, 0, []
    expect = {}                                                          # ref -> [(number, model polygon, exact?)]
    for name, (ref, _) in u.TWO_TERMINAL.items():
        bb, e = named[name].bounds, g.net.OVL
        horiz = bb[2] - bb[0] > bb[3] - bb[1]
        ends = [box(bb[0], bb[1], bb[0] + e, bb[3]), box(bb[2] - e, bb[1], bb[2], bb[3])] if horiz else \
               [box(bb[0], bb[1], bb[2], bb[1] + e), box(bb[0], bb[3] - e, bb[2], bb[3])]
        expect[ref] = [(str(k + 1), cu_all.intersection(t), True) for k, t in enumerate(ends)]
    expect["Q5"] = [("G", g.diamond(-g.B, 0), True), ("D", g.diamond(g.B, 0), True), ("S", g.diamond(0, g.B), True), ("S", g.diamond(0, -g.B), True)]
    expect["U8"] = [("1", named["U8 pin 1 VENABLE"], True), ("3", named["U8 pin 3 RF_IN"], True), ("4", named["U8 pin 4 RF_OUT"], True)] + \
                   [(n, named["U8 paddle and pins 2, 5, 6"], False) for n in ("2", "5", "6", "7")]
    expect["J1"] = [("1", lay["j1"]["J1 signal pad"], True), ("2", lay["j1"]["J1 ground pad +y"], True), ("2", lay["j1"]["J1 ground pad -y"], True)]
    for ref, items in expect.items():
        if ref not in fps:
            bad.append(f"{ref}: not on the board")
            continue
        gp = pads(ref)
        if len(gp) != len(items):
            bad.append(f"{ref}: {len(gp)} pads, the model has {len(items)}")
            continue
        used = set()
        for num, wp, exact in items:
            cand = [(k, p) for k, (n, net, p, at) in enumerate(gp) if n == num and k not in used and p.intersects(wp)]
            if len(cand) != 1:
                bad.append(f"{ref} pad {num}: {len(cand)} board pads on the model's land")
                continue
            k, p = cand[0]
            used.add(k)
            n3 += 1
            if ref == "J1":                                              # roundrect pads: centre and extent of the model's square
                pb, wb = p.bounds, wp.bounds
                err = max(abs(a - c) for a, c in zip(pb, wb)) * 1e6
                c_err = math.hypot((pb[0] + pb[2] - wb[0] - wb[2]) / 2, (pb[1] + pb[3] - wb[1] - wb[3]) / 2) * 1e6
                worst3 = max(worst3, c_err, err)
                if not wp.buffer(1e-6).contains(p):
                    bad.append(f"J1 pad {num} outside the model's pad")
            elif exact:
                worst3 = max(worst3, hd(p, wp))
            elif not wp.buffer(1e-6).contains(p):
                bad.append(f"{ref} pad {num}: outside the model's '{'U8 paddle and pins 2, 5, 6'}'")
            # 4. inside the copper, on its own net
            if not cu_all.buffer(1e-6).contains(p):
                bad.append(f"{ref} pad {num}: {p.difference(cu_all).area * 1e6:.0f} um2 outside the model's copper")
            nets = net_of(p.buffer(-1e-6))
            if nets != [gp[k][1]]:
                bad.append(f"{ref} pad {num}: net {gp[k][1]}, on copper of {nets}")
    if worst3 > TOL:
        bad.append(f"pads: worst distance {worst3:.0f} nm")
    print(f"3./4. pads: {n3} compared on {len(expect)} footprints, worst distance {worst3:.0f} nm; every pad inside the copper on its own net: "
          f"{not any('outside' in x or 'net' in x for x in bad)}")

    # 5. port sheets between the pads: the sheet spans the gap between the copper polygons that carry the part's two pads
    n5 = 0
    for name, (ref, _) in u.TWO_TERMINAL.items():
        sheet, uvec = lay["ports"][PORT[name]][0][0], np.array(lay["ports"][PORT[name]][0][1][:2])
        s0 = np.array(sheet.centroid.coords[0])
        ok = True
        sides = []
        for num, net, p, at in sorted(pads(ref)):
            land = [q for n, q in got if q.intersection(p).area > 0.999 * p.area]
            sides.append(float(np.dot(np.array(p.centroid.coords[0]) - s0, uvec)))
            ok &= len(land) == 1 and land[0].distance(sheet) * 1e6 <= TOL and p.intersection(sheet).area < 1e-6
        ok &= sides[0] * sides[1] < 0
        if not ok:
            bad.append(f"{ref}: port sheet {PORT[name]} not between the copper of its two pads (pad offsets along the sheet {sides})")
        n5 += 1
    print(f"5. port sheets: {n5} two-terminal parts, each sheet between its two pads and touching the copper of both: "
          f"{not any('port sheet' in x for x in bad)}")

    # 6. DRC of the unit board alone
    if len(sys.argv) <= 1:
        with tempfile.TemporaryDirectory() as td:
            rep = os.path.join(td, "drc.json")
            subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "--refill-zones", "-o", rep, path], check=True, capture_output=True)
            d = json.load(open(rep))
        kinds = {}
        for v in d.get("violations", []):
            kinds[v["type"]] = kinds.get(v["type"], 0) + 1
        unc = len(d.get("unconnected_items", []))
        shorts = kinds.get("shorting_items", 0)
        if shorts or unc:
            bad.append(f"DRC: {shorts} shorts, {unc} unconnected")
        print(f"6. DRC of the unit board: {shorts} shorts, {unc} unconnected; other violations by type {kinds}")

    for x in bad:
        print("   FAIL:", x)
    print("RESULT:", "PASS" if not bad else "FAIL")
    return not bad


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
