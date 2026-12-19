"""Stage blocks as rigid routed units (BACKLOG #6, owner 19 December 2026: "the route of the rotated and moved block,
why isn't that preserved?"). Each unit's footprints and the tracks of its internal nets are taken from the last build
in which every stage was routed inside (`units/copper_35890e7.json`, made by `extract_units.py`) and placed with one
rotation and one translation applied to all of it. `placement.py` takes the unit parts' positions from here;
`routing.py` lays the units' internal copper before it routes the nets between units."""
import json
import math
import os

import design

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = json.load(open(os.path.join(HERE, "units", "copper_35890e7.json")))
STAGE = {p["ref"]: p["stage"][:2] for p in design.PARTS}

# unit: (parts, (a, b, c, d, e, f, turn)) with new x = a*x + b*y + c, new y = d*x + e*y + f, orientation + turn
UNITS = {
    # VCO can, a quarter turn clockwise into the top of the left column: tank at the top, the LO stage at the bottom
    "02 VCO": ([r for r in STAGE if STAGE[r] == "02" and r not in ("C218", "R213")],
               (0, -1, 21.5, 1, 0, -9.3, -90)),
    # PLL, loop filter and reference, a quarter turn anticlockwise: loop filter (VTUNE) and RF input on the west, the
    # digital pins east, below the MCU and east of the IF chain
    "01 PLL": ([r for r in STAGE if STAGE[r] == "01"], (0, 1, 4.72, -1, 0, 63.32, 90)),
    # mixer and IF modulator: the mixer under the LO drop, the IF chain running east
    "03 IF": (["MX1", "C11", "L11", "C10", "L10", "U10"], (1, 0, -36.16, 0, 1, 2.2, 0)),
    # MCU with its decoupling, J5 pads and its LDO
    "07 MCU": ([r for r in STAGE if STAGE[r] == "07"] + ["U5", "C621", "C622", "R608"], (1, 0, -22.6, 0, 1, 0.2, 0)),
    # +3.3 V RF converter with its filter
    "06 U2": (["U2", "L603", "C616", "C617", "C628", "C629", "R615", "R620", "R621", "L604", "C618", "C630", "C631",
               "C632", "C633"], (1, 0, -22.6, 0, 1, 0.2, 0)),
}
OF = {r: u for u, (refs, _) in UNITS.items() for r in refs}


def xf(t, x, y):
    a, b, c, d, e, f, _ = t
    return a * x + b * y + c, d * x + e * y + f


def unit_place():
    """Positions of the unit parts: the 35890e7 positions under their unit's transform."""
    out = {}
    for u, (refs, t) in UNITS.items():
        for r in refs:
            x, y, rot = SRC["footprints"][r]
            nx, ny = xf(t, x, y)
            out[r] = (round(nx, 4), round(ny, 4), (rot + t[6]) % 360)
    return out


def internal_nets():
    """unit -> nets whose pads (in the current design) all lie on that unit's parts (ground excluded: its vias and
    links are made again)."""
    nets = design.nets()
    out = {u: set() for u in UNITS}
    for net, pins in nets.items():
        if net == "GND" or not pins:
            continue
        us = {OF.get(r) for r, _ in pins}
        if len(us) == 1 and None not in us:
            out[us.pop()].add(net)
    return out


def unit_tracks():
    """(unit, net, x1, y1, x2, y2, width) of every internal track, transformed."""
    nets = internal_nets()
    owner = {n: u for u, ns in nets.items() for n in ns}
    out = []
    for net, x1, y1, x2, y2, w in SRC["tracks"]:
        u = owner.get(net)
        if u is None:
            continue
        t = UNITS[u][1]
        (a1, b1), (a2, b2) = xf(t, x1, y1), xf(t, x2, y2)
        out.append((u, net, a1, b1, a2, b2, w))
    return out
