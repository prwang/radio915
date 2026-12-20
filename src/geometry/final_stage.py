"""The final stage as one 3D solid model with ports: the EPC2038 die, its input stage (GRF2013 driver, printed match L_D, bias) and the stage-05 output
network (PRD 05 task 05-EM-2; input stage: src/prototypes/INPUT_STAGE.md).

Copper: the two drawings of the layout programs, each with its field trim, at the stored design: output_network_printed.drawn() (stage 05, without its
gate trace) and input_stage.drawn_b() (the input stage, with its gate trace from C_BLK to the gate bump). This file adds what the drawings do not
contain: the lands under the four bumps, the tabs that join the source bumps to their ground pads, the vias, and the DC feeds continued straight to the
edge of the board region.
Ports, all from the descriptors of the layout programs (output_network_printed.ports, input_stage.ports_b), all lumped:
  P1      drain land to both source lands, G gate land to both source lands: two sheets each, one along each die edge, driven in parallel
  P2      J1, the U.FL output connector (KiCad's Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical, pads read from that file), in place of a 50 ohm
          line: its signal pad on the right end of node C, ground pads above and below with two vias each to the ground plane; a same-plane lumped
          port, one sheet from each ground pad (-) to the signal pad (+), driven in parallel
  RF_OUT  GRF2013 pin 4 to its paddle: the driver's output
  CH C2 C3 C4 CB CBY C_BLK C_BYP C_DEC C_IN   the gap under each capacitor;   R_BIAS R_EN   the gap under each resistor
  VPA VDD VG SAW TRIM   vertical sheets on the edge of the board region at the end of each DC feed, ground plane (-) to the feed (+): V_PA (up),
          +3.3 V RF (left), VG_FINAL, from SAW, DRV_TRIM (down; DRV_TRIM continues from the far land of R_EN as a 0.2 mm trace, the width of VENABLE's)
Every port stays open in the field solution; parts and terminations are attached afterwards (src/em/stage05/ngsolve/network.py), the capacitor values
from field_parts() (data/final_stage_field_parts.json, chosen by the field step src/em/stage05/ngsolve/lengths.py).
Units mm; origin at the die centre, +x toward the antenna; z = 0 is the top of the laminate. The board region covers both stages (copper without the
continued feeds) with the margins of params/stage05.yaml on every side (on +x beyond J1).
"""
import json
import math
import os
import sys
import yaml
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # src/
PAR = yaml.safe_load(open(os.path.join(ROOT, "params/stage05.yaml")))
H_SUB, ER, TAND, B = 0.762, 2.65, 0.003, 0.45 / math.sqrt(2)          # PRD 00 section 2; bump offset of the die rotated by 45 degrees
sys.path.insert(0, os.path.join(ROOT, "prototypes"))
import output_network_printed as net                                  # noqa: E402
import input_stage as inp                                              # noqa: E402
S05_NAMES = ("lH_mm", "l1_mm", "l2_mm", "l3_mm", "l4_mm", "hF_mm", "h2_mm", "h3_mm", "d1_mm")   # field trim of stage 05 (output_network_printed.drawn)
INP_NAMES = ("hD_mm", "lg_mm")                                                              # field trim of the input stage (input_stage.drawn_b)
# DC feeds that leave the footprint: port, shape (of the input stage, or of stage 05 for V_PA), side of the board region it runs to, width [mm] (None: as drawn)
FEEDS = [("VPA", "V_PA feed", "+y", None), ("VDD", "+3.3 V RF feed", "-x", None), ("VG", "VG_FINAL feed", "-y", None),
         ("SAW", "from SAW", "-y", None), ("TRIM", "R_EN land TRIM", "-y", 0.2)]
PART_PORTS = ["CH", "C2", "C3", "C4", "CB", "CBY", "C_BLK", "C_BYP", "C_DEC", "C_IN", "R_BIAS", "R_EN"]
PORTS = ["P1", "P2", "G", "RF_OUT"] + PART_PORTS + [f[0] for f in FEEDS]


def diamond(x, y):
    r = PAR["bump_pad_mm"] / math.sqrt(2)
    return Polygon([(x + r, y), (x, y + r), (x - r, y), (x, y - r)])


def trim():
    """The stored field trims [mm]: stage 05 (data/stage05_field_trim.json) and input stage (data/input_stage_field_trim.json), one dict."""
    d = os.path.join(ROOT, "prototypes/data")
    return {**json.load(open(os.path.join(d, "stage05_field_trim.json"))), **json.load(open(inp.TRIM_B))}


FIELD_PARTS = os.path.join(ROOT, "prototypes/data/final_stage_field_parts.json")


def field_parts():
    """The capacitor values [pF] of the field model at the stored design (data/final_stage_field_parts.json, written by the field step lengths.py):
    CH C2 C3 C4 CB of stage 05, C_BLK C_BYP of the input stage."""
    return json.load(open(FIELD_PARTS))


J1_FOOTPRINT = "/usr/share/kicad/footprints/Connector_Coaxial.pretty/U.FL_Hirose_U.FL-R-SMT-1_Vertical.kicad_mod"


def j1_pads():
    """J1's pads from KiCad's footprint file (Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical): number -> list of (x, y, w, h) [mm] about the
    footprint origin, KiCad's y down (the footprint is symmetric in y). The pads' rounded corners are drawn square."""
    import re
    txt = open(J1_FOOTPRINT).read()
    out = {}
    for num, x, y, w, h in re.findall(r'\(pad "(\d)" smd \w+\s*\(at ([-\d.]+) ([-\d.]+)\)\s*\(size ([-\d.]+) ([-\d.]+)\)', txt):
        out.setdefault(num, []).append(tuple(float(q) for q in (x, y, w, h)))
    if set(out) != {"1", "2"} or len(out["1"]) != 1 or len(out["2"]) != 2:
        sys.exit(f"{J1_FOOTPRINT}: expected one signal pad and two ground pads, read {out}")
    return out


def connector_j1(x_node):
    """J1, the output connector and the load port of the field model (owner, 19 December 2026), in place of the 50 ohm line: its signal pad toward -x,
    its left edge on the right end of node C (x_node), the ground pads above and below. Returns the pads {name: polygon} and the ground vias to the
    ground plane, two in each ground pad."""
    pads = j1_pads()
    x1, y1, w1, h1 = pads["1"][0]
    ox = x_node - (x1 - w1 / 2)                                        # footprint origin
    rect = lambda x, y, w, h: box(ox + x - w / 2, y - h / 2, ox + x + w / 2, y + h / 2)
    out = {"J1 signal pad": rect(x1, y1, w1, h1)}
    vias = []
    for x, y, w, h in pads["2"]:
        out[f"J1 ground pad {'+y' if y > 0 else '-y'}"] = rect(x, y, w, h)
        vias += [(ox + x + d, y) for d in (-0.55, 0.55)]
    return out, vias


def j1_port(j1):
    """P2: a same-plane lumped port from J1's signal pad to its two ground pads, one sheet to each, driven in parallel (as G and P1): a rectangle
    across the gap where the signal pad and the ground pad face each other (in KiCad's footprint they overlap by 0.1 mm in x), ground (-) to signal
    pad (+). fem's port current density runs along u over the sheet, so the sheet's ends lie on the two pads' edges, at right angles to u; a sheet
    slanted across the gap (u along its slanted sides, the ends along the pad edges) gives a different voltage path than its computed length, and
    Z(P2, P2) did not converge with it (the field solve of geometry ff03deac, 19 December 2026)."""
    sp = j1["J1 signal pad"].bounds
    out = []
    for side, sg in (("+y", 1), ("-y", -1)):
        gp = j1[f"J1 ground pad {side}"].bounds
        x0, x1 = max(sp[0], gp[0]), min(sp[2], gp[2])
        if x1 - x0 < 0.05:
            sys.exit(f"J1: the signal pad and the {side} ground pad face each other over {x1 - x0:.3f} mm only: no port sheet")
        ya, yb = (sp[3], gp[1]) if sg > 0 else (sp[1], gp[3])
        out.append((box(x0, min(ya, yb), x1, max(ya, yb)), (0.0, -float(sg))))
    return out


def sheet(poly, u):
    """(polygon, unit vector, width, length) of a port sheet: length along u, width across. A vertical sheet (u = (0, 0, 1)) is given by its trace on
    the board edge, a line of zero area: width its length, length the laminate thickness."""
    if len(u) == 3:
        b = poly.bounds
        return poly, tuple(u), math.hypot(b[2] - b[0], b[3] - b[1]), H_SUB
    proj = [x * u[0] + y * u[1] for x, y in poly.exterior.coords]
    length = max(proj) - min(proj)
    return poly, tuple(u), poly.area / length, length


def layout(lengths=None):
    """Copper, ports, vias and board region of the stored design (layout programs plus field trims). lengths: changes [mm] by name in place of the stored
    trims (S05_NAMES and INP_NAMES; a name left out is no change). Ports: name -> list of (polygon, unit vector, width, length), in the order PORTS."""
    t = trim() if lengths is None else {**{n: 0.0 for n in S05_NAMES + INP_NAMES}, **lengths}
    res = json.load(open(os.path.join(ROOT, PAR["network"])))
    js = json.load(open(os.path.join(ROOT, "prototypes/results/input_stage.json")))
    c05 = {n: t[n] for n in S05_NAMES}
    res["values"], (s, touch, paths) = net.drawn(res["values"], {k: res["inductors"][k]["side_mm"] for k in net.HEIGHT},
                                                 {k: res["inductors"][k]["folded"] for k in net.HEIGHT}, c05)
    s = {n: g for n, g in s.items() if n != "gate trace"}                # the input stage draws the gate trace
    theirs, _, _ = inp.stage05_reference(c05)                          # the same shapes with nets, for the clearance check of both; sets inp.GEO
    v, sol = js["B"]["values"], js["B"]["field"]
    mine, ld_pts, q = inp.drawn_b(v, sol, {n: t[n] for n in INP_NAMES})
    tb = PAR["bump_tab_mm"] / 2
    j1, j1_vias = connector_j1(s["node C"].bounds[2])
    cu = [g for n, g in s.items() if "capacitor" not in n and n != "50 ohm line"] + list(j1.values())
    cu += [g for n, (g, nt) in mine.items() if "capacitor" not in n and "resistor" not in n]
    cu += [diamond(*p) for p in ((B, 0), (-B, 0), (0, B), (0, -B))]
    cu += [box(-tb, B, tb, 0.65), box(-tb, -0.65, tb, -B)]
    body = unary_union(cu)
    bx, m = body.bounds, PAR["air_side_mm"]
    x_edge = bx[2] + m                                                  # the laminate runs on past J1 as on the other sides; its outer face is the region's
    region = dict(x0=bx[0] - m, y0=bx[1] - m, y1=bx[3] + m, x1=x_edge, top=PAR["air_above_mm"])

    p05, v05, _ = net.ports(s, paths, PAR["bump_pad_mm"], PAR["via_offset_mm"])
    pin, vin, _ = inp.ports_b(mine, q)
    raw = {**p05, **{("G" if n == "gate" else n): val for n, val in pin.items()}}
    raw["P2"] = j1_port(j1)
    feeds, feed_shape = {}, {}
    for name, shape, side, wd in FEEDS:
        g = s[shape] if shape in s else mine[shape][0]
        a = g.bounds
        if side == "+y":                                                # the part of the shape at its outer edge sets the width
            e = g.intersection(box(a[0] - 1, a[3] - 1e-3, a[2] + 1, a[3] + 1)).bounds
            c, w = (e[0] + e[2]) / 2, wd or e[2] - e[0]
            feed_shape[name] = box(c - w / 2, a[3], c + w / 2, region["y1"])
            raw[name] = [(box(c - w / 2, region["y1"], c + w / 2, region["y1"]), (0.0, 0.0, 1.0))]
        elif side == "-y":
            e = g.intersection(box(a[0] - 1, a[1] - 1, a[2] + 1, a[1] + 1e-3)).bounds
            c, w = (e[0] + e[2]) / 2, wd or e[2] - e[0]
            feed_shape[name] = box(c - w / 2, region["y0"], c + w / 2, a[1])
            raw[name] = [(box(c - w / 2, region["y0"], c + w / 2, region["y0"]), (0.0, 0.0, 1.0))]
        else:
            e = g.intersection(box(a[0] - 1, a[1] - 1, a[0] + 1e-3, a[3] + 1)).bounds
            c, w = (e[1] + e[3]) / 2, wd or e[3] - e[1]
            feed_shape[name] = box(region["x0"], c - w / 2, a[0], c + w / 2)
            raw[name] = [(box(region["x0"], c - w / 2, region["x0"], c + w / 2), (0.0, 0.0, 1.0))]
        feeds[name] = (side, c, w)
    ports = {n: [sheet(p, u) for p, u in raw[n]] for n in PORTS}
    copper = unary_union([body] + list(feed_shape.values())).simplify(1e-6)
    return dict(shapes=s, touch=touch, paths=paths, input=mine, theirs=theirs, ld_pts=ld_pts, q=q, input_values=v, ld=sol, feeds=feeds, feed_shapes=feed_shape,
                copper=copper, ports=ports, vias=v05 + vin + j1_vias, x_edge=x_edge, x_cu=bx[2], j1=j1, region=region, values=res["values"], result=res, input_result=js)


def check(lay):
    """Layout check of both stages: clearance violations (a, b, distance) at the 6 mil process minimum (stage 05 inside itself by
    output_network_printed.clearances; the input stage and the pairs across by input_stage.clearances; the continued feeds against everything); the rules
    that hold whatever the nets (output_network_printed.process_rules: no copper slot, notch or sliver under 6 mil, part bodies 0.20 mm apart) on the
    whole copper of the field model, with the bump lands, the source tabs and the continued feeds; J1 against all copper (its signal pad joins node
    C); the outline of stage 05 alone (12 x 12 mm, the network) and, as information, of both stages with J1 (the board placement governs it,
    owner, 20 December 2026). Returns bad, (w, h) of stage 05, (w, h) of both, stage 05 inside 12 x 12 mm."""
    s, mine = lay["shapes"], lay["input"]
    bad = net.clearances(s, lay["touch"], lay["paths"]) + inp.clearances(mine, lay["theirs"], lay["ld_pts"], lay["input_values"]["wD_mm"])
    every = {**lay["theirs"], **mine}
    for nm, shape, *_ in FEEDS:
        f, own = lay["feed_shapes"][nm], every.get(shape, every.get("stage 05 " + shape))[1]
        for n, (g, nt) in every.items():
            if nt == own or frozenset((nt, own)) in inp.TOUCH:          # the feed's own net, and nets joined to it (the cold end of L_D)
                continue
            d = f.distance(g)
            if d < net.MIN - 1e-6:
                bad.append((f"{nm} feed to the board edge", n, d))
    for nm, pad in lay["j1"].items():                                   # J1 against everything; its signal pad joins node C
        for n, (g, nt) in every.items():
            if (nm == "J1 signal pad" and n == "stage 05 node C") or n == "stage 05 50 ohm line":
                continue
            d = pad.distance(g)
            if d < net.MIN - 1e-6:
                bad.append((nm, n, d))
    part = lambda n: "capacitor" in n or "resistor" in n
    bad += [b for b in net.process_rules(lay["copper"], {n: g for n, (g, nt) in every.items() if part(n)}) if b not in bad]
    b5 = net.stage_box(s)
    jb = unary_union(list(lay["j1"].values())).bounds
    cb = inp.combined_box(mine, lay["theirs"])
    ball = (min(cb[0], jb[0]), min(cb[1], jb[1]), max(cb[2], jb[2]), max(cb[3], jb[3]))      # both stages with J1
    s5, sa = (b5[2] - b5[0], b5[3] - b5[1]), (ball[2] - ball[0], ball[3] - ball[1])
    return bad, s5, sa, max(s5) <= net.OUTLINE + 1e-6


def solid(lay):
    """OCC model: materials 'air', 'sub'; boundaries 'cu', 'gnd', 'abc_air', 'abc_sub', 'interface' and the ports. The laminate ends at x_edge (the
    region's +x face)
    and at the outer faces on -x and +-y, where the continued feeds end on their port sheets."""
    from netgen.occ import Box, Cylinder, Face, Glue, Pnt, Segment, Wire, Z
    from shapely.geometry import Point
    t, xe, rg = PAR["copper_mm"], lay["x_edge"], lay["region"]
    x0, y0, x1, y1, top = rg["x0"], rg["y0"], rg["x1"], rg["y1"], rg["top"]

    def wire_face(pts):
        return Face(Wire([Segment(Pnt(*a), Pnt(*b)) for a, b in zip(pts[:-1], pts[1:])]))

    def face(poly):
        f = wire_face([(*a, 0) for a in poly.exterior.coords])
        for i in poly.interiors:
            f = f - wire_face([(*a, 0) for a in i.coords])
        return f

    cond = None
    for p in lay["copper"].geoms:
        e = face(p).Extrude(t * Z)
        cond = e if cond is None else cond + e
    via = None
    for vx, vy in lay["vias"]:
        c = Cylinder(Pnt(vx, vy, -H_SUB), Z, r=PAR["via_drill_mm"] / 2, h=H_SUB)
        via = c if via is None else via + c
    for c in (cond, via):
        c.faces.name = "cu"
    sub = Box(Pnt(x0, y0, -H_SUB), Pnt(xe, y1, 0))
    air = Box(Pnt(x0, y0, -H_SUB), Pnt(x1, y1, top)) - sub
    air.faces.name = sub.faces.name = "interface"
    air, sub = air - cond, sub - via
    air.mat("air"); sub.mat("sub")
    sheets, vert = [], []                                              # vert: (name, axis normal to the sheet, its coordinate, centre along the edge, width)
    for nm, parts in lay["ports"].items():
        for poly, u, w, _ in parts:
            if len(u) == 3:
                a, b = poly.bounds[:2], poly.bounds[2:]
                if abs(a[0] - b[0]) < 1e-9:
                    f = wire_face([(a[0], a[1], -H_SUB), (a[0], b[1], -H_SUB), (a[0], b[1], 0), (a[0], a[1], 0), (a[0], a[1], -H_SUB)])
                    vert.append((nm, 0, a[0], (a[1] + b[1]) / 2, w))
                else:
                    f = wire_face([(a[0], a[1], -H_SUB), (b[0], a[1], -H_SUB), (b[0], a[1], 0), (a[0], a[1], 0), (a[0], a[1], -H_SUB)])
                    vert.append((nm, 1, a[1], (a[0] + b[0]) / 2, w))
            else:
                f = face(poly)
            f.faces.name = nm
            sheets.append(f)
    g = Glue([air, sub] + sheets)
    # bare laminate at z = 0: the laminate's top without copper and port sheets, in pieces (the continued feeds cut it; pockets enclosed by copper and
    # sheets, for example between the +y source pad, the V_PA island, LF and the drain pad). Every other face at z = 0 is copper (lands, via tops).
    flat = [p for parts in lay["ports"].values() for p, u, *_ in parts if len(u) == 2]
    rest = box(x0, y0, xe, y1).difference(unary_union([lay["copper"]] + flat))
    bare = list(rest.geoms) if hasattr(rest, "geoms") else [rest]
    near = lambda a, b: abs(a - b) < 1e-3
    for f in g.faces:                                                  # names by position; curved via walls keep "cu"
        (ax, ay, az), (cx, cy, cz) = f.bounding_box
        c = f.center
        same = lambda q: Point(c.x, c.y).distance(q.centroid) < 1e-3 and abs(f.mass - q.area) < 1e-3
        lo, hi, mid = (ax, ay), (cx, cy), (c.y, c.x)
        port = [nm for nm, k, at, ctr, w in vert if near(lo[k], hi[k]) and near(lo[k], at) and cz < 1e-3 and near(f.mass, w * H_SUB) and near(mid[k], ctr)]
        if port:
            f.name = port[0]
        elif near(az, cz) and near(az, -H_SUB):
            f.name = "gnd" if c.x < xe else "abc_air"
        elif (near(ax, cx) and (near(ax, x0) or near(ax, x1))) or (near(ay, cy) and (near(ay, y0) or near(ay, y1))) or (near(az, cz) and near(az, top)):
            f.name = "abc_sub" if cz < 1e-3 and cx < xe + 1e-3 else "abc_air"
        elif near(ax, cx) and near(ax, xe) and cz < 1e-3:              # end face of the laminate beside P2
            f.name = "interface"
        elif near(az, 0) and near(cz, 0):
            port = [nm for nm, parts in lay["ports"].items() if any(same(q) for q, u, *_ in parts if len(u) == 2)]
            f.name = port[0] if port else "interface" if any(same(q) for q in bare) else "cu"
    return g, dict(x0=x0, y0=y0, y1=y1, x1=x1, top=top)
