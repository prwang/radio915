"""Stage 05 output network: the drawn layout as a 3D solid model with ports (PRD 05 task 05-EM-2).

The copper is the output of build() in src/prototypes/output_network_printed.py, the program that draws stage05_layout.png, evaluated
at the stored design values. This file adds what that drawing does not contain: the lands under the four bumps, the tabs
that join the source bumps to their ground pads, and the vias.

Ports (all lumped):
  P1  drain land to the two source lands: two sheets, one along each die edge, driven in parallel by one voltage
  P2  vertical sheet on the board edge, as wide as the 50 ohm line: from the ground plane (-) up to the line (+)
  CH C2 C3 C4 CB CBY   the gap under each capacitor. They stay open ports of the field solution; capacitors are attached afterwards.
Units mm; origin at the die centre, +x toward the antenna; z = 0 is the top of the laminate.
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


def diamond(x, y):
    r = PAR["bump_pad_mm"] / math.sqrt(2)
    return Polygon([(x + r, y), (x, y + r), (x - r, y), (x, y - r)])


def trim():
    """The stored field trim: changes [mm] of the trace lengths and loop heights against the network program."""
    return json.load(open(os.path.join(ROOT, "prototypes/data/stage05_field_trim.json")))


def layout(lengths=None):
    """Copper, port rectangles and vias of the stored design (network program plus field trim). lengths: changes [mm] against the network program in place of
    the stored field trim, by name: trace lengths lH_mm, l1_mm, l2_mm, l3_mm, l4_mm and loop heights hF_mm, h2_mm, h3_mm (a loop keeps its side along
    the axis). Ports: name -> list of (polygon, unit vector from - to +, width, length)."""
    proto = os.path.join(ROOT, "prototypes")
    sys.path.insert(0, proto)
    import output_network_printed as net
    res = json.load(open(os.path.join(ROOT, PAR["network"])))
    here = os.getcwd(); os.chdir(proto)
    res["values"], (s, touch, paths) = net.drawn(res["values"], {k: d["side_mm"] for k, d in res["inductors"].items()}, {k: d["folded"] for k, d in res["inductors"].items()}, lengths)
    os.chdir(here)
    t = PAR["bump_tab_mm"] / 2
    cu = [g for n, g in s.items() if "capacitor" not in n]
    cu += [diamond(*p) for p in ((B, 0), (-B, 0), (0, B), (0, -B))]
    cu += [box(-t, B, t, 0.65), box(-t, -0.65, t, -B)]
    copper = unary_union(cu).simplify(1e-6)

    ports, r, q = {}, PAR["bump_pad_mm"] / math.sqrt(2), 1 / math.sqrt(2)
    w, l = PAR["bump_pad_mm"], 0.45 - PAR["bump_pad_mm"]
    ports["P1"] = [(Polygon([(B - r, 0), (B, sy * r), (r, sy * B), (0, sy * (B - r))]), (q, -sy * q), w, l) for sy in (1, -1)]
    for nm, node in (("CH", "drain pad"), ("C2", "node A"), ("C3", "node B"), ("C4", "node C")):
        tr, nd = s[f"{nm} trace"].bounds, s[node].bounds
        up = tr[1] > nd[3] - 1e-9
        y0, y1 = (nd[3], tr[1]) if up else (tr[3], nd[1])
        ports[nm] = [(box(tr[0], y0, tr[2], y1), (0, -1 if up else 1), tr[2] - tr[0], y1 - y0)]
    l2, nb = s["L2"], s["node B"].bounds
    xr = l2.intersection(box(-9, -0.01, 99, 0.01)).bounds[2]
    wl = res["values"]["w2_mm"]
    ports["CB"] = [(box(xr, -wl / 2, nb[0], wl / 2), (-1, 0), wl, nb[0] - xr)]
    isl, src, cap = s["V_PA island"].bounds, s["source pad +y"].bounds, s["V_PA bypass capacitor"].bounds
    ports["CBY"] = [(box(cap[0], src[3], cap[2], isl[1]), (0, 1), cap[2] - cap[0], isl[1] - src[3])]

    vias = [(vx, vy) for vy in (net.VIA_Y, -net.VIA_Y, -net.VIA_Y2) for vx in (-0.45, 0.05)]
    for nm in ("CH", "C2", "C3", "C4"):
        c = s[f"{nm} ground land"].centroid
        vias += [(c.x - PAR["via_offset_mm"], c.y), (c.x + PAR["via_offset_mm"], c.y)]
    return dict(shapes=s, touch=touch, paths=paths, copper=copper, ports=ports, vias=vias, x_edge=s["50 ohm line"].bounds[2], values=res["values"], result=res)


def p2_sheet(lay):
    """Width and height of P2 [mm]: the width of the 50 ohm line, and the laminate thickness."""
    b = lay["shapes"]["50 ohm line"].bounds
    return b[3] - b[1], H_SUB


def solid(lay):
    """OCC model: materials 'air', 'sub'; boundaries 'cu', 'gnd', 'abc_air', 'abc_sub' and the ports. The board ends at x_edge; air continues beyond it."""
    from netgen.occ import Box, Cylinder, Face, Glue, Pnt, Segment, Wire, Z
    from shapely.geometry import Point
    t, xe = PAR["copper_mm"], lay["x_edge"]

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
    bx, m = lay["copper"].bounds, PAR["air_side_mm"]
    x0, y0, x1, y1, top = bx[0] - m, bx[1] - m, xe + m, bx[3] + m, PAR["air_above_mm"]
    sub = Box(Pnt(x0, y0, -H_SUB), Pnt(xe, y1, 0))
    air = Box(Pnt(x0, y0, -H_SUB), Pnt(x1, y1, top)) - sub
    air.faces.name = sub.faces.name = "interface"
    air, sub = air - cond, sub - via
    air.mat("air"); sub.mat("sub")
    sheets = []
    for nm, parts in lay["ports"].items():
        for poly, *_ in parts:
            f = face(poly)
            f.faces.name = nm
            sheets.append(f)
    w2, h2 = p2_sheet(lay)
    f = wire_face([(xe, -w2 / 2, -h2), (xe, w2 / 2, -h2), (xe, w2 / 2, 0), (xe, -w2 / 2, 0), (xe, -w2 / 2, -h2)])
    f.faces.name = "P2"
    g = Glue([air, sub, f] + sheets)
    # bare laminate enclosed by copper and port sheets (between the +y source pad, the V_PA island, LF and the drain pad): not copper
    closed = unary_union([lay["copper"]] + [p.buffer(1e-6) for parts in lay["ports"].values() for p, *_ in parts])
    pockets = [Polygon(i) for p in (closed.geoms if hasattr(closed, "geoms") else [closed]) for i in p.interiors]
    near = lambda a, b: abs(a - b) < 1e-3
    for f in g.faces:                                                  # names by position; curved via walls keep "cu"
        (ax, ay, az), (cx, cy, cz) = f.bounding_box
        c = f.center
        same = lambda q: Point(c.x, c.y).distance(q.centroid) < 1e-3 and abs(f.mass - q.area) < 1e-3
        if near(az, cz) and near(az, -H_SUB):
            f.name = "gnd" if c.x < xe else "abc_air"
        elif (near(ax, cx) and (near(ax, x0) or near(ax, x1))) or (near(ay, cy) and (near(ay, y0) or near(ay, y1))) or (near(az, cz) and near(az, top)):
            f.name = "abc_sub" if cz < 1e-3 and cx < xe + 1e-3 else "abc_air"
        elif near(ax, cx) and near(ax, xe) and cz < 1e-3:              # end face of the laminate
            f.name = "P2" if near(f.mass, w2 * h2) and near(c.y, 0) else "interface"
        elif near(az, 0) and near(cz, 0):
            port = [nm for nm, parts in lay["ports"].items() if any(same(q) for q, *_ in parts)]
            f.name = port[0] if port else "interface" if cx - ax > 0.9 * (xe - x0) or any(same(q) for q in pockets) else "cu"
    return g, dict(x0=x0, y0=y0, y1=y1, x1=x1, top=top)
