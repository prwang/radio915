"""Stage 05 output network: the drawn layout as a 3D solid model with ports (PRD 05 task 05-EM-2).

The copper is the output of build() in src/prototypes/output_network_printed.py, the program that draws stage05_layout.png, evaluated
at the stored design values. This file adds what that drawing does not contain: the lands under the four bumps, the tabs
that join the source bumps to their ground pads, the vias and the coax launch.

Ports (all lumped):
  P1  drain land to the two source lands: two sheets, one along each die edge, driven in parallel by one voltage
  P2  annulus between pin and shield at the end of the 50 ohm coax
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
COAX = PAR["coax"]
PIN_R = COAX["pin_d_mm"] / 2
SHIELD_R = PIN_R * math.exp(COAX["z0_ohm"] * math.sqrt(COAX["er"]) / 59.9585)


def diamond(x, y):
    r = PAR["bump_pad_mm"] / math.sqrt(2)
    return Polygon([(x + r, y), (x, y + r), (x - r, y), (x, y - r)])


def layout():
    """Copper, port rectangles and vias. Ports: name -> list of (polygon, unit vector from - to +, width, length)."""
    proto = os.path.join(ROOT, "prototypes")
    sys.path.insert(0, proto)
    import output_network_printed as net
    res = json.load(open(os.path.join(ROOT, PAR["network"])))
    x = [res["values"][n] for n in net.NAMES]
    s, _, _ = net.build(x, {k: (d["side_mm"], d["folded"]) for k, d in res["inductors"].items()})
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

    vias = [(vx, sy * 1.05) for sy in (1, -1) for vx in (-0.45, 0.05)]
    for nm in ("CH", "C2", "C3", "C4"):
        c = s[f"{nm} ground land"].centroid
        vias += [(c.x - PAR["via_offset_mm"], c.y), (c.x + PAR["via_offset_mm"], c.y)]
    return dict(shapes=s, copper=copper, ports=ports, vias=vias, x_edge=s["50 ohm line"].bounds[2], values=res["values"], result=res)


def solid(lay):
    """OCC model: materials 'air', 'sub', 'ptfe'; boundaries 'cu', 'gnd', 'body', 'abc_air', 'abc_sub' and the ports."""
    from netgen.occ import Box, Cylinder, Face, Glue, Pnt, Segment, Wire, X, Z
    t, xe, zc = PAR["copper_mm"], lay["x_edge"], PAR["copper_mm"] + COAX["tab_mm"][2] / 2

    def face(poly, z=0.0):
        ring = lambda cs: Wire([Segment(Pnt(*a, z), Pnt(*b, z)) for a, b in zip(cs[:-1], cs[1:])])
        f = Face(ring(list(poly.exterior.coords)))
        for i in poly.interiors:
            f = f - Face(ring(list(i.coords)))
        return f

    polys = list(lay["copper"].geoms) if hasattr(lay["copper"], "geoms") else [lay["copper"]]
    cond = None
    for p in polys:
        e = face(p).Extrude(t * Z)
        cond = e if cond is None else cond + e
    tl, tw, th = COAX["tab_mm"]
    cond = cond + Box(Pnt(xe - tl, -tw / 2, t), Pnt(xe, tw / 2, t + th))
    via = None
    for vx, vy in lay["vias"]:
        c = Cylinder(Pnt(vx, vy, -H_SUB), Z, r=PAR["via_drill_mm"] / 2, h=H_SUB)
        via = c if via is None else via + c
    pin = Cylinder(Pnt(xe, 0, zc), X, r=PIN_R, h=COAX["length_mm"])
    shield = Cylinder(Pnt(xe, 0, zc), X, r=SHIELD_R, h=COAX["length_mm"])
    for c in (cond, via, pin):
        c.faces.name = "cu"
    bx, m = lay["copper"].bounds, PAR["air_side_mm"]
    x0, y0, y1, top = bx[0] - m, bx[1] - m, bx[3] + m, PAR["air_above_mm"]
    air = Box(Pnt(x0, y0, 0), Pnt(xe, y1, top))
    sub = Box(Pnt(x0, y0, -H_SUB), Pnt(xe, y1, 0))
    air.faces.name, sub.faces.name = "abc_air", "abc_sub"
    air.faces.Min(Z).name = sub.faces.Max(Z).name = "interface"
    sub.faces.Min(Z).name = "gnd"
    shield.faces.name = "body"
    shield.faces.Max(X).name = "P2"
    air, sub, coax = air - cond, sub - via, shield - pin
    air.mat("air"); sub.mat("sub"); coax.mat("ptfe")
    fl = COAX["flange_mm"] / 2
    flange = Face(Wire([Segment(Pnt(xe, *a), Pnt(xe, *b)) for a, b in (((-fl, -H_SUB), (fl, -H_SUB)), ((fl, -H_SUB), (fl, zc + fl)), ((fl, zc + fl), (-fl, zc + fl)), ((-fl, zc + fl), (-fl, -H_SUB)))]))
    flange.faces.name = "body"
    sheets = []
    for nm, parts in lay["ports"].items():
        for poly, *_ in parts:
            f = face(poly)
            f.faces.name = nm
            sheets.append(f)
    g = Glue([air, sub, coax, flange] + sheets)
    # names after gluing, by position: what cannot be inherited is the board-edge plane, the copper undersides and the port sheets
    from shapely.geometry import Point
    # bare laminate enclosed by copper and port sheets (between the +y source pad, the V_PA island, LF and the drain pad): not copper
    closed = unary_union([lay["copper"]] + [p.buffer(1e-6) for parts in lay["ports"].values() for p, *_ in parts])
    pockets = [Polygon(i) for p in (closed.geoms if hasattr(closed, "geoms") else [closed]) for i in p.interiors]
    for f in g.faces:
        (ax, ay, az), (cx, cy, cz) = f.bounding_box
        near = lambda a, b: abs(a - b) < 1e-3
        c = f.center
        if near(ax, xe) and near(cx, xe):
            if az > -1e-3 and cz < t + 1e-3:
                f.name = "cu"                                     # end face of the 50 ohm trace, seen from the coax
            elif max(abs(ay), abs(cy)) > fl + 1e-3:
                f.name = "abc_air" if c.z > 0 else "abc_sub"
            elif max(abs(ay), abs(cy)) > SHIELD_R + 1e-3 or cz < -H_SUB + 1e-3:
                f.name = "body"
            else:
                f.name = "interface"                              # the opening of the coax
        elif near(az, 0) and near(cz, 0):
            name = None
            for nm, parts in lay["ports"].items():
                for poly, *_ in parts:
                    if Point(c.x, c.y).distance(poly.centroid) < 1e-3 and abs(f.mass - poly.area) < 1e-3:
                        name = nm
            if name is None:
                big = cx - ax > 0.9 * (xe - x0)
                bare = big or any(Point(c.x, c.y).distance(q.centroid) < 1e-3 and abs(f.mass - q.area) < 1e-3 for q in pockets)
                name = "interface" if bare else "cu"
            f.name = name
    return g, dict(zc=zc, x0=x0, y0=y0, y1=y1, top=top)
