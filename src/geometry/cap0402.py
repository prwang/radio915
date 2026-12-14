"""0402 capacitor body, and Murata's fixture with and without it (task 05-EM-1 b).

Body: two solid terminations joined by a bar (the electrode stack) with a slit in its middle. The slit holds the series port. The inside is air: the
capacitance across the ceramic is part of the capacitance that is attached to the port.
Fixture: through line on microstrip, the part in shunt from the line edge to a ground land with a via. Axes: x along the line, y across it, part
along y, z = 0 top of the laminate. kind "part": as measured; "short": the ground land joined directly to the line, i.e. the lands and
the via without the part. Their difference is the part alone. "sheet": a flat port sheet of width sheet_w
across the gap at z = 0.
"""
import math, os, sys
import yaml
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAR = yaml.safe_load(open(os.path.join(ROOT, "params/cap0402.yaml")))
FIX = PAR["fixture"]


def body(axis_gap_centre, z0, height):
    """Solids of the body for a part along y: (terminations, bar halves, slit face). z0: underside of the part."""
    from netgen.occ import Box, Pnt, Face, Wire, Segment
    L, W, H = PAR["body_mm"]
    e, (bw, bt), s = PAR["termination_mm"], PAR["electrode_mm"], PAR["slit_mm"]
    x, y = axis_gap_centre
    term = [Box(Pnt(x - W / 2, y - L / 2, z0), Pnt(x + W / 2, y - L / 2 + e, z0 + H)), Box(Pnt(x - W / 2, y + L / 2 - e, z0), Pnt(x + W / 2, y + L / 2, z0 + H))]
    zb = z0 + height
    bar = [Box(Pnt(x - bw / 2, y - L / 2 + e, zb - bt / 2), Pnt(x + bw / 2, y - s / 2, zb + bt / 2)), Box(Pnt(x - bw / 2, y + s / 2, zb - bt / 2), Pnt(x + bw / 2, y + L / 2 - e, zb + bt / 2))]
    c = [(x - bw / 2, y - s / 2, zb), (x + bw / 2, y - s / 2, zb), (x + bw / 2, y + s / 2, zb), (x - bw / 2, y + s / 2, zb)]
    slit = Face(Wire([Segment(Pnt(*a), Pnt(*b)) for a, b in zip(c, c[1:] + c[:1])]))
    return term, bar, slit


def vias():
    """Round walls of the fixture: (x, y, radius) of the via behind the ground land."""
    a = FIX["gap_a_mm"]
    return [(0.0, -q - FIX["land_b_mm"] - 0.2, FIX["via_d_mm"] / 2) for q in (a, 0.0)]


def line_width():
    sys.path.insert(0, os.path.join(ROOT, "prototypes"))
    from scipy.optimize import brentq
    h, er = FIX["h_mm"], FIX["er"]

    def z0(w):                                                            # Hammerstad-Jensen
        u = w / h
        a = 1 + math.log((u**4 + (u / 52) ** 2) / (u**4 + 0.432)) / 49 + math.log(1 + (u / 18.1) ** 3) / 18.7
        ee = (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * 0.564 * ((er - 0.9) / (er + 3)) ** 0.053)
        f = 6 + (2 * math.pi - 6) * math.exp(-((30.666 / u) ** 0.7528))
        return 60 * math.log(f / u + math.sqrt(1 + (2 / u) ** 2)) / math.sqrt(ee)
    return brentq(lambda w: z0(w) - FIX["z0_ohm"], 0.1, 5)


def fixture(kind, height=None, sheet_w=None):
    """OCC model. Boundaries: cu, gnd, elec (bar), slide (inner faces of the terminations), IN, OUT, CAP (slit), abc_air, abc_sub, interface."""
    from netgen.occ import Box, Cylinder, Face, Glue, Pnt, Segment, Wire, Z
    h, t, a = FIX["h_mm"], FIX["copper_mm"], 0.0 if kind == "short" else FIX["gap_a_mm"]
    b, c, r, xl, w = FIX["land_b_mm"], FIX["land_c_mm"], FIX["via_d_mm"] / 2, FIX["line_mm"] / 2, line_width()
    ext = 0.4                                                             # copper behind the ground land that carries the via
    pad = (-a - b - ext, -a)
    cond = [Box(Pnt(-xl, 0, 0), Pnt(xl, w, t)), Box(Pnt(-c / 2, pad[0], 0), Pnt(c / 2, pad[1], t))]
    bar, term = [], []
    if kind == "part":
        term, bar, slit = body((0, -a / 2), t, PAR["electrode_height_mm"] if height is None else height)
    m, top = 3.0, 4.0
    sub = Box(Pnt(-xl - m, pad[0] - m, -h), Pnt(xl + m, w + m, 0))
    air = Box(Pnt(-xl - m, pad[0] - m, 0), Pnt(xl + m, w + m, top))
    air.faces.name = sub.faces.name = "interface"
    via = Cylinder(Pnt(0, pad[0] + ext / 2, -h), Z, r=r, h=h)
    metal = cond[0]
    for q in cond[1:]:
        metal = metal + q
    metal.faces.name = via.faces.name = "cu"
    air = air - metal
    for q in term:                                                        # not fused with the lands: their inner faces lie in the plane of the land edges
        q.faces.name = "cu"
        air = air - q
    for q in bar:
        q.faces.name = "elec"
        air = air - q
    sub = sub - via
    air.mat("air"); sub.mat("sub")

    def sheet(p, nm):
        f = Face(Wire([Segment(Pnt(*i), Pnt(*j)) for i, j in zip(p, p[1:] + p[:1])]))
        f.faces.name = nm
        return f
    parts = [air, sub] + [sheet([(x, 0, -h), (x, w, -h), (x, w, 0), (x, 0, 0)], nm) for x, nm in ((-xl, "IN"), (xl, "OUT"))]
    ws = (sheet_w or PAR["body_mm"][1]) / 2
    if kind == "sheet":
        parts.append(sheet([(-ws, -a, 0), (ws, -a, 0), (ws, 0, 0), (-ws, 0, 0)], "CAP"))
    if bar:
        slit.faces.name = "CAP"
        parts.append(slit)
    g = Glue(parts)
    from shapely.geometry import Point, box
    foot = [box(-xl, 0, xl, w), box(-c / 2, pad[0], c / 2, pad[1])]
    near = lambda p, q: abs(p - q) < 1e-4
    x0, x1, y0, y1 = -xl - m, xl + m, pad[0] - m, w + m
    for f in g.faces:
        (ax, ay, az), (bx, by, bz) = f.bounding_box
        q = f.center
        if near(az, bz) and near(az, -h):
            f.name = "gnd"
        elif (near(ax, bx) and (near(ax, x0) or near(ax, x1))) or (near(ay, by) and (near(ay, y0) or near(ay, y1))) or (near(az, bz) and near(az, top)):
            f.name = "abc_sub" if bz < 1e-4 else "abc_air"
        elif kind == "sheet" and near(az, 0) and near(bz, 0) and near(ay, -a) and near(by, 0):
            f.name = "CAP"
        elif near(az, 0) and near(bz, 0):
            f.name = "interface" if bx - ax > 2 * xl + 1 else "cu"
        elif bar and near(ay, by) and near(abs(ay + a / 2), PAR["body_mm"][0] / 2 - PAR["termination_mm"]) and az > t - 1e-4 and bx - ax < c:
            f.name = "slide"
    return g, dict(w=w, sheet=w, foot=sum(p.area for p in foot) + (2 * ws * a if kind == "sheet" else 0) if a else box(-c / 2, pad[0], c / 2, 0).union(foot[0]).area, box=(x0, x1, y0, y1, top))
