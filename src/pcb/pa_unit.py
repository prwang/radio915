"""The PA block as a KiCad unit (BACKLOG #28): an exact copy of the field model of record (stage 05 field solve 2, geometry 40d83d41;
src/geometry/final_stage.py layout(), with src/prototypes/input_stage.py drawn_b) for the front-end board (src/pcb/, item 6).

What is written (units/pa_block.kicad_pcb, units/pa_block.json):
- F.Cu copper as it is drawn: every polygon of layout()["copper"], clipped to the block's box (the copper of both stages with J1, 17.66 x 11.91 mm;
  the field model continues the DC feeds 10.4 mm further to its region edge, the board routes them from the box edge), as filled copper polygons
  (gr_poly, stroke 0) with their net. One net per connected polygon: the printed inductors (LF, T1, L2, L3, L_D) and the tuning traces are copper
  of the polygon they belong to, so a polygon is one DC node (LF joins the drain to V_PA, L_D the driver output to +3.3 V, the tuning traces are
  ground through their vias).
- The model's vias to the ground plane on L2 (B.Cu), drill 0.30 mm (params/stage05.yaml), each as wide as its copper land allows (up to 0.60 mm).
- Every part as a footprint at the model's position and rotation, reference designators below (Q5 and U8 as in 00_system/BOM_verified.md; C501 ..,
  R501 .. for the passives, free in src/pcb/design.py): the pads are the model's copper under each termination, so no pad adds copper to the model:
  0402 capacitors and resistors: the copper under the 0.30 mm end of the 1.0 x 0.5 mm body (output_network_printed CAP, OVL); U8 (GRF2013, DFN-6
  1.5 x 1.5 mm): the land pattern of input_stage.build_b, turned 90 degrees; Q5 (EPC2038): the four bump lands (params bump_pad_mm), the die turned
  45 degrees; J1: KiCad's Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical as it is (the model draws its pads from that file).
- For the unit board alone (not part of the unit, not copied by place()): an Edge.Cuts rectangle 1 mm outside the box and a ground zone on B.Cu,
  so that the unit can be checked by DRC on its own.
Interface nets are those of PA1 in src/pcb/design.py: SAW_OUT (RF in from FL2), V_PA, +3V3_PA, VG_PA, DRV_TRIM; ANT on J1's signal pad.
Frame: the unit's origin is the box centre of today's PA_BLOCK footprint, model (4.311, 1.175) mm; unit x = model x - 4.311, unit y = 1.175 - model y
(KiCad's y down), in integer nanometres. In the unit file the origin sits at (100, 100) mm, rotation 0.
Check: pa_roundtrip.py. Picture: pa_picture.py.
Run: timeout 45 ~/opt/ngsolve-venv/bin/python src/pcb/pa_unit.py
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SRC, "geometry"))
sys.path.append("/usr/lib/python3/dist-packages")                       # pcbnew (KiCad 10) for the system python of the same version
import final_stage as g                                                 # noqa: E402
from shapely.geometry import Point, Polygon, box                        # noqa: E402
from shapely.ops import unary_union                                     # noqa: E402

UNIT = os.path.join(HERE, "units", "pa_block.kicad_pcb")
TABLE = os.path.join(HERE, "units", "pa_block.json")
ORIGIN = (4_311_000, 1_175_000)       # nm, model frame: the unit's origin (box centre of PA_BLOCK)
AT = (100_000_000, 100_000_000)       # nm: where the unit's origin sits in the unit file
VIA_MAX = 0.60                        # mm, the board's via diameter (tx915_frontend.kicad_pro)
J1_LIB = ("/usr/share/kicad/footprints/Connector_Coaxial.pretty", "U.FL_Hirose_U.FL-R-SMT-1_Vertical")

# DC feeds of the model (final_stage.FEEDS) -> the nets of PA1's pins in design.py
FEED_NET = {"SAW": "SAW_OUT", "VPA": "V_PA", "VDD": "+3V3_PA", "VG": "VG_PA", "TRIM": "DRV_TRIM"}
# copper polygons with no feed, no via and no J1 pad: named by the model shape they carry
INNER_NET = {"gate trace": "PA_GATE", "U8 pin 1 VENABLE": "PA_VENABLE", "U8 pin 3 RF_IN": "PA_RFIN"}
# model part (body shape name) -> reference designator, value
TWO_TERMINAL = {
    "CH capacitor": ("C501", "C"), "C2 capacitor": ("C502", "C"), "C3 capacitor": ("C503", "C"), "C4 capacitor": ("C504", "C"),
    "CB capacitor": ("C505", "C"), "V_PA bypass capacitor": ("C506", "C"), "C_BLK capacitor": ("C507", "C"),
    "C_BYP capacitor": ("C508", "C"), "C_DEC capacitor": ("C509", "C"), "C_IN capacitor": ("C510", "C"),
    "R_BIAS resistor": ("R501", "R"), "R_EN resistor": ("R502", "R")}
# GRF2013 DFN-6 land pattern of input_stage.build_b, unturned, model frame (y up): pad -> (x, y, w, h) [mm]; 7 is the paddle
U8_PADS = {"1": (-0.75, 0.5, 0.4, 0.2), "2": (-0.75, 0.0, 0.4, 0.2), "3": (-0.75, -0.5, 0.4, 0.2),
           "4": (0.75, -0.5, 0.4, 0.2), "5": (0.75, 0.0, 0.4, 0.2), "6": (0.75, 0.5, 0.4, 0.2), "7": (0.0, 0.0, 0.6, 1.1)}
U8_NAMED = {"1": "U8 pin 1 VENABLE", "3": "U8 pin 3 RF_IN", "4": "U8 pin 4 RF_OUT"}   # pads drawn on their own in the model


def nm(v):
    return int(np.rint(v * 1e6))


def to_unit(x, y):
    """Model point [mm] -> unit frame [nm], KiCad's y down."""
    return nm(x) - ORIGIN[0], ORIGIN[1] - nm(y)


def values():
    """Part values of the design of record: field_parts() (the field step's capacitors), params/stage05.yaml (V_PA bypass, C_IN, R_EN),
    input_stage (C_DEC, R_BIAS)."""
    fp = g.field_parts()
    pf = lambda v: f"{v:g}p"
    return {"CH capacitor": pf(fp["CH"]), "C2 capacitor": pf(fp["C2"]), "C3 capacitor": pf(fp["C3"]), "C4 capacitor": pf(fp["C4"]),
            "CB capacitor": pf(fp["CB"]), "V_PA bypass capacitor": pf(g.PAR["bypass_pF"]), "C_BLK capacitor": pf(fp["C_BLK"]),
            "C_BYP capacitor": pf(fp["C_BYP"]), "C_DEC capacitor": f"{g.inp.C_DEC_PF / 1e3:g}n", "C_IN capacitor": pf(g.PAR["c_in_pF"]),
            "R_BIAS resistor": f"{g.inp.R_BIAS:g}", "R_EN resistor": f"{g.PAR['r_en_ohm']:g}"}


def block_box(lay):
    """The block's box [mm, model frame]: copper of both stages with J1, without the feeds' continuation to the region edge."""
    s, mine = lay["shapes"], lay["input"]
    cu = [p for n, p in s.items() if "capacitor" not in n and n != "50 ohm line"] + list(lay["j1"].values())
    cu += [p for n, (p, nt) in mine.items() if "capacitor" not in n and "resistor" not in n]
    return unary_union(cu).bounds


def copper(lay):
    """[(net, polygon)] of the copper clipped to the box, one net per polygon (checked)."""
    bx = box(*block_box(lay))
    clipped = lay["copper"].intersection(bx)
    named = {**lay["shapes"], **{n: p for n, (p, nt) in lay["input"].items()}}
    out = []
    for p in clipped.geoms:
        rules = [FEED_NET[f] for f, shape, *_ in g.FEEDS if p.intersection(named[shape]).area > 1e-9]
        rules += ["ANT"] if p.intersection(lay["j1"]["J1 signal pad"]).area > 1e-9 else []
        rules += ["GND"] if any(p.contains(Point(v)) for v in lay["vias"]) else []
        rules += [net for n, net in INNER_NET.items() if p.intersection(named[n]).area > 1e-9]
        if len(rules) != 1:
            sys.exit(f"copper polygon at {p.representative_point()}: nets {rules}, expected one")
        out.append((rules[0], p))
    return out


def net_at(cu, poly):
    """Net of the one copper polygon that holds poly."""
    hit = [n for n, p in cu if p.intersection(poly).area > 0.999 * poly.area]
    if len(hit) != 1:
        sys.exit(f"pad at {poly.centroid}: on copper of nets {hit}, expected one")
    return hit[0]


def parts(lay, cu):
    """Footprints: list of dict(ref, value, lib, at (model mm), angle (deg, KiCad), pads [(number, net, polygon in model mm)], body (polygon))."""
    named = {**lay["shapes"], **{n: p for n, (p, nt) in lay["input"].items()}}
    cuu = unary_union([p for _, p in cu])
    val, out = values(), []
    for name, (ref, kind) in TWO_TERMINAL.items():
        b = named[name].bounds
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        horiz = b[2] - b[0] > b[3] - b[1]
        e = g.net.OVL
        ends = [box(b[0], b[1], b[0] + e, b[3]), box(b[2] - e, b[1], b[2], b[3])] if horiz else \
               [box(b[0], b[1], b[2], b[1] + e), box(b[0], b[3] - e, b[2], b[3])]
        pads = []
        for k, t in enumerate(ends):
            q = cuu.intersection(t)
            if q.geom_type != "Polygon" or q.area < 1e-6:
                sys.exit(f"{ref} ({name}) pad {k + 1}: copper under the termination is {q.geom_type}, area {q.area:.4f}")
            pads.append((str(k + 1), net_at(cu, q), q))
        lib = "tx915:PA_C0402" if kind == "C" else "tx915:PA_R0402"
        out.append(dict(ref=ref, value=val[name], lib=lib, at=(cx, cy), angle=0 if horiz else 90, pads=pads, body=named[name], model=name))
    # U8: the pattern turned 90 degrees counter-clockwise about its centre (input_stage.build_b u()); pads 1, 3, 4 must be the model's own
    xu, yu = lay["q"]["xu"], lay["q"]["yu"]
    rot = lambda x, y: (xu - y, yu + x)
    pads = []
    for num, (x, y, w, h) in U8_PADS.items():
        (ax, ay), (bx_, by) = rot(x - w / 2, y - h / 2), rot(x + w / 2, y + h / 2)
        q = box(min(ax, bx_), min(ay, by), max(ax, bx_), max(ay, by))
        if num in U8_NAMED and q.symmetric_difference(named[U8_NAMED[num]]).area > 1e-9:
            sys.exit(f"U8 pad {num}: pattern does not match the model's '{U8_NAMED[num]}'")
        pads.append((num, net_at(cu, q), q))
    out.append(dict(ref="U8", value="GRF2013", lib="tx915:GRF2013_DFN6", at=(xu, yu), angle=90, pads=pads,
                    body=box(xu - 0.75, yu - 0.75, xu + 0.75, yu + 0.75), model="GRF2013"))
    # Q5: bump lands (final_stage.diamond), the die turned 45 degrees: G at -x, D at +x, S at +-y
    pads = []
    for num, (x, y) in (("G", (-g.B, 0.0)), ("D", (g.B, 0.0)), ("S", (0.0, g.B)), ("S", (0.0, -g.B))):
        q = g.diamond(x, y)
        pads.append((num, net_at(cu, q), q))
    out.append(dict(ref="Q5", value="EPC2038", lib="tx915:EPC2038_45", at=(0.0, 0.0), angle=45, pads=pads, body=g.net.DIE, model="EPC2038"))
    return out


def vias(lay, cu):
    """[(x, y, diameter)] [mm]: each via as wide as its land allows, up to VIA_MAX, rounded down to 0.01 mm."""
    out = []
    for x, y in lay["vias"]:
        p = [q for n, q in cu if q.contains(Point(x, y))]
        if len(p) != 1:
            sys.exit(f"via ({x:.3f}, {y:.3f}) not on one copper polygon")
        d = min(VIA_MAX, math.floor(200 * p[0].exterior.distance(Point(x, y)) + 1e-9) / 100)
        out.append((x, y, d))
    return out


def interfaces(lay):
    """Where each DC feed and the RF input leave the box: net -> (x, y, width) [mm, model frame], the centre of the feed on the box edge."""
    bx = block_box(lay)
    out = {}
    for name, (side, c, w) in lay["feeds"].items():
        at = {"+y": (c, bx[3]), "-y": (c, bx[1]), "-x": (bx[0], c)}[side]
        out[FEED_NET[name]] = (*at, w)
    return out


def model():
    """Everything the unit is made of, from layout() of the stored design."""
    lay = g.layout()
    cu = copper(lay)
    return dict(lay=lay, box=block_box(lay), copper=cu, parts=parts(lay, cu), vias=vias(lay, cu), interfaces=interfaces(lay))


# ------------------------------------------------------------------ writing the KiCad file
def mm(v):
    s = "-" if v < 0 else ""
    v = abs(int(v))
    return f"{s}{v // 1_000_000}.{v % 1_000_000:06d}".rstrip("0").rstrip(".")


def ang(a):
    return f"{a:g}"


def local(fp_at, a, X, Y):
    """Board point [nm] -> footprint-local [nm] for a footprint at fp_at turned by a degrees (KiCad: counter-clockwise on screen)."""
    dx, dy = X - fp_at[0], Y - fp_at[1]
    if a % 90 == 0:
        c, s = [(1, 0), (0, 1), (-1, 0), (0, -1)][(a // 90) % 4]
    else:
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return int(round(dx * c - dy * s)), int(round(dx * s + dy * c))


def board_pt(x, y):
    ux, uy = to_unit(x, y)
    return AT[0] + ux, AT[1] + uy


def poly_pts(pts):
    return "(pts " + " ".join(f"(xy {mm(x)} {mm(y)})" for x, y in pts) + ")"


def fp_text(p):
    X, Y = board_pt(*p["at"])
    a = p["angle"]
    o = [f'\t(footprint "{p["lib"]}" (layer "F.Cu") (at {mm(X)} {mm(Y)} {ang(a)})',
         f'\t\t(property "Reference" "{p["ref"]}" (at 0 0 {ang(a)}) (layer "F.Fab") (effects (font (size 0.25 0.25) (thickness 0.04))))',
         f'\t\t(property "Value" "{p["value"]}" (at 0 0 {ang(a)}) (layer "F.Fab") (hide yes) (effects (font (size 0.25 0.25) (thickness 0.04))))',
         f'\t\t(property "Description" "PA block ({p["model"]}), field model 40d83d41" (at 0 0 0) (layer "F.Fab") (hide yes) '
         '(effects (font (size 0.25 0.25) (thickness 0.04))))',
         "\t\t(attr smd)"]
    body = [local((X, Y), a, *board_pt(x, y)) for x, y in list(p["body"].exterior.coords)[:-1]]
    for layer in ("F.Fab", "F.CrtYd"):
        o.append(f'\t\t(fp_poly {poly_pts(body)} (stroke (width 0.02) (type solid)) (fill no) (layer "{layer}"))')
    for num, net, q in p["pads"]:
        pts = [local((X, Y), a, *board_pt(x, y)) for x, y in list(q.exterior.coords)[:-1]]
        xs, ys = [u for u, _ in pts], [v for _, v in pts]
        cx, cy = (min(xs) + max(xs)) // 2, (min(ys) + max(ys)) // 2
        rect = len(pts) == 4 and abs(q.area - q.minimum_rotated_rectangle.area) < 1e-9 and len(set(xs)) == 2 and len(set(ys)) == 2
        head = f'\t\t(pad "{num}" smd'
        lay = '(layers "F.Cu" "F.Paste" "F.Mask")'
        if a == 45:                                                      # Q5: square bump lands, the die turned 45 degrees
            r = round(g.PAR["bump_pad_mm"] * 1e6)
            o.append(f'{head} rect (at {mm(cx)} {mm(cy)} {ang(a)}) (size {mm(r)} {mm(r)}) {lay} (net "{net}"))')
        elif rect:
            o.append(f'{head} rect (at {mm(cx)} {mm(cy)} {ang(a)}) (size {mm(max(xs) - min(xs))} {mm(max(ys) - min(ys))}) {lay} (net "{net}"))')
        else:                                                            # custom: the copper under the termination, about the pad's centre
            rel = [(u - cx, v - cy) for u, v in pts]
            o.append(f'{head} custom (at {mm(cx)} {mm(cy)} {ang(a)}) (size 0.05 0.05) {lay} (net "{net}") '
                     f'(options (clearance outline) (anchor rect)) (primitives (gr_poly {poly_pts(rel)} (width 0) (fill yes))))')
    o.append("\t)")
    return "\n".join(o)


def write(m):
    bx = m["box"]
    x0, y0 = board_pt(bx[0], bx[3])
    x1, y1 = board_pt(bx[2], bx[1])
    e = 1_000_000
    o = ["(kicad_pcb", "\t(version 20260206)", '\t(generator "tx915_pa_unit")', '\t(generator_version "10.0")',
         "\t(general (thickness 0.832) (legacy_teardrops no))", '\t(paper "A4")',
         '\t(layers (0 "F.Cu" signal) (2 "B.Cu" signal) (13 "F.Paste" user) (15 "B.Paste" user) (5 "F.SilkS" user "F.Silkscreen") '
         '(7 "B.SilkS" user "B.Silkscreen") (1 "F.Mask" user) (3 "B.Mask" user) (17 "Dwgs.User" user "User.Drawings") '
         '(19 "Cmts.User" user "User.Comments") (25 "Edge.Cuts" user) (31 "F.CrtYd" user "F.Courtyard") (29 "B.CrtYd" user "B.Courtyard") '
         '(35 "F.Fab" user) (33 "B.Fab" user))',
         "\t(setup (pad_to_mask_clearance 0))"]
    for net, p in m["copper"]:
        pts = [board_pt(x, y) for x, y in list(p.exterior.coords)[:-1]]
        o.append(f'\t(gr_poly {poly_pts(pts)} (stroke (width 0) (type solid)) (fill yes) (layer "F.Cu") (net "{net}"))')
    for x, y, d in m["vias"]:
        X, Y = board_pt(x, y)
        o.append(f'\t(via (at {mm(X)} {mm(Y)}) (size {d:g}) (drill {g.PAR["via_drill_mm"]:g}) (layers "F.Cu" "B.Cu") (net "GND"))')
    for p in m["parts"]:
        o.append(fp_text(p))
    # the unit board alone: outline and ground plane (not part of the unit)
    o.append(f'\t(gr_rect (start {mm(x0 - e)} {mm(y0 - e)}) (end {mm(x1 + e)} {mm(y1 + e)}) (stroke (width 0.05) (type solid)) (fill no) '
             '(layer "Edge.Cuts"))')
    o.append(f'\t(zone (net "GND") (layer "B.Cu") (name "L2 ground (unit board alone)") (hatch edge 0.5) (connect_pads yes (clearance 0)) '
             '(min_thickness 0.2) (fill yes (thermal_gap 0.3) (thermal_bridge_width 0.3)) '
             f'(polygon {poly_pts([(x0 - e, y0 - e), (x1 + e, y0 - e), (x1 + e, y1 + e), (x0 - e, y1 + e)])}))')
    o.append(")")
    os.makedirs(os.path.dirname(UNIT), exist_ok=True)
    open(UNIT, "w").write("\n".join(o) + "\n")
    # J1 from KiCad's library, as it is, at the model's position; then pcbnew writes the file in its own form
    import pcbnew
    b = pcbnew.LoadBoard(UNIT)
    j = pcbnew.FootprintLoad(*J1_LIB)
    j.SetFPID(pcbnew.LIB_ID("Connector_Coaxial", J1_LIB[1]))
    j.SetReference("J1")
    j.SetValue("U.FL")
    ox = m["lay"]["j1"]["J1 signal pad"].bounds[0] - g.j1_pads()["1"][0][0] + g.j1_pads()["1"][0][2] / 2
    j.SetPosition(pcbnew.VECTOR2I(*board_pt(ox, 0.0)))
    b.Add(j)
    nets = {n.GetNetname(): n for n in b.GetNetsByName().values()}
    for pad in j.Pads():
        pad.SetNet(nets["ANT" if pad.GetNumber() == "1" else "GND"])
    pcbnew.SaveBoard(UNIT, b)
    pro = {"board": {"design_settings": {"rules": {"min_clearance": 0.1524, "min_track_width": 0.1524, "min_connection": 0.1524,
                                                   "min_via_diameter": 0.6, "min_via_annular_width": 0.15, "min_through_hole_diameter": 0.3,
                                                   "min_hole_to_hole": 0.25, "min_hole_clearance": 0.25, "min_copper_edge_clearance": 0.3}}},
           "net_settings": {"classes": [{"name": "Default", "clearance": 0.1524, "track_width": 0.2, "via_diameter": 0.6, "via_drill": 0.3}]},
           "meta": {"filename": "pa_block.kicad_pro", "version": 3}}
    json.dump(pro, open(UNIT.replace(".kicad_pcb", ".kicad_pro"), "w"), indent=1)
    return ox


def table(m, j1_x):
    """units/pa_block.json: parts with their pads' nets, the interface points and the frame, in the unit frame [mm] (KiCad's y down)."""
    u = lambda x, y: [round(v / 1e6, 6) for v in to_unit(x, y)]
    t = {"frame": "unit x = model x - 4.311 mm, unit y = 1.175 mm - model y; on the board the unit turns as one rigid body",
         "box_mm": [u(m["box"][0], m["box"][3]), u(m["box"][2], m["box"][1])],
         "parts": [dict(ref=p["ref"], value=p["value"], footprint=p["lib"], at=u(*p["at"]), angle=p["angle"], model=p["model"],
                        pads={n: net for n, net, _ in p["pads"]}) for p in m["parts"]]
                  + [dict(ref="J1", value="U.FL", footprint="Connector_Coaxial:" + J1_LIB[1], at=u(j1_x, 0.0), angle=0, model="J1",
                          pads={"1": "ANT", "2": "GND"})],
         "interfaces": {n: dict(at=u(x, y), width_mm=round(w, 4)) for n, (x, y, w) in m["interfaces"].items()},
         "nets": sorted({n for n, _ in m["copper"]}), "vias": len(m["vias"])}
    t["interfaces"]["ANT"] = dict(at=u(*m["lay"]["j1"]["J1 signal pad"].centroid.coords[0]), width_mm=None, note="J1 signal pad (inside the unit)")
    return t


def place(board, origin_mm, rot):
    """Copy the unit (footprints, F.Cu polygons, vias; not the unit board's outline and ground zone) into a pcbnew board as one rigid body: its
    origin at origin_mm [mm], turned by rot degrees (KiCad's sense, counter-clockwise on screen; PA1 today: (72, 94.3), 270). Nets are created on
    the board where missing. Check afterwards: pa_roundtrip.py <board> <x> <y> <rot>."""
    import pcbnew
    unit = pcbnew.LoadBoard(UNIT)
    o = pcbnew.VECTOR2I(*AT)
    to = pcbnew.VECTOR2I(round(origin_mm[0] * 1e6), round(origin_mm[1] * 1e6))
    nets = board.GetNetsByName()
    items = list(unit.GetFootprints()) + [d for d in unit.GetDrawings() if d.GetClass() == "PCB_SHAPE" and d.GetLayer() == pcbnew.F_Cu] + \
        [t for t in unit.GetTracks() if t.GetClass() == "PCB_VIA"]
    for it in items:
        c = (it.Duplicate(False) if it.GetClass() == "FOOTPRINT" else it.Duplicate()).Cast()
        c.SetParent(board)
        c.Rotate(o, pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
        c.Move(to - o)
        board.Add(c)
        for obj in (list(c.Pads()) if c.GetClass() == "FOOTPRINT" else [c]):
            name = obj.GetNetname()
            if name not in nets:
                ni = pcbnew.NETINFO_ITEM(board, name)
                board.Add(ni)
                nets = board.GetNetsByName()
            obj.SetNet(nets[name])
    return len(items)


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(SRC, "em", "stage05", "ngsolve"))
    import field
    m = model()
    j1_x = write(m)
    t = table(m, j1_x)
    t["source"] = f"src/geometry/final_stage.py layout(), field geometry key {field.geometry_key(m['lay'])}"
    json.dump(t, open(TABLE, "w"), indent=1)
    print(f"{UNIT}: {len(m['copper'])} copper polygons, {len(m['vias'])} vias, {len(m['parts']) + 1} footprints; geometry key "
          f"{field.geometry_key(m['lay'])}")
    for p in t["parts"]:
        print(f"  {p['ref']:5s} {p['value']:8s} {p['footprint']:52s} at {p['at']} {p['angle']:>3} pads {p['pads']}")
