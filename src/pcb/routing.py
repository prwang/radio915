"""Copper of the TX915 front end on L1, written into the board by gen_board.py:

1. ground: a via next to every ground pad (L2 is the ground plane; nothing but ground vias goes through the board);
2. the 50 ohm lines, drawn from the pad positions (2.08 mm, narrowed to the pad width at the pads), with via fences;
3. drawn rails: VTUNE (loop filter to the varactor feed), RF_FB (tap to the PLL), the +3.3 V lane along the top edge, the PLL's +2.8 V link;
4. every other net routed on L1 by an A* search on a 0.05 mm grid (astar.c): short connections first, then the long
   ones, then the rails; a net that fails rips up the nets in its way and goes first. A connection that still has no
   path is listed with diagnose(): the first relaxation (detour limit, reservations, other nets' tracks) under which a
   path exists;
5. ground pour on L1 and a solid ground plane on L2, stitching vias, the VCO can's via fence.
"""
import collections
import ctypes
import math
import os

import numpy as np
import pcbnew
from PIL import Image, ImageDraw

import design
import placement as pl

HERE = os.path.dirname(os.path.abspath(__file__))
RES = 0.05                      # grid, mm
CLR = 0.165                     # router clearance: the 0.1524 mm design rule plus a margin for the grid
MARGIN = 0.0                    # extra inflation (the rasteriser already counts boundary cells as covered)
VIA_D, VIA_DRILL = 0.6, 0.3
RF_CLR = 0.5                    # other nets stay this far from a 50 ohm line (more than the design rule)
TANK_CLEAR = 3.0                # PRD 02 §3.1: no other trace within 3 mm of the tank loop
EDGE = 0.3                      # copper to board edge

W_DEFAULT = 0.2
WIDTH = {"V_CELL": 0.8, "V_PA_RAW": 0.5, "V_PA_F": 0.5, "V_PA": 0.5, "VRM_L1": 0.6, "VRM_L2": 0.6, "BUCK_L1": 0.6, "BUCK_L2": 0.6,
         "+3V3_BUCK": 0.4, "+3V3_RF": 0.4, "+3V3_IF": 0.4, "+3V3_VCO": 0.4, "SMPS_LX": 0.4, "VDD11": 0.3, "+2V8_DIG": 0.3, "+2V8_VCO": 0.2,
         "+2V8_SYN": 0.3, "+5V0_VP": 0.3, "+5V0_VP_B": 0.3, "VP_PLL": 0.3, "RF_FB": 0.3, "+3V3_PA": 0.3, "+3V3_PA_B": 0.3}
TANK_NETS = {"VCO_T", "GND"}
DETOUR = (2.5, 12.0)     # a connection longer than 2.5 x its straight distance + 12 mm counts as failed
FINE = {"U6", "U1"}
UNDER_BODY = {"U6": {"+2V8_DIG", "VDD11", "GND"}, "U1": {"+2V8_SYN", "GND"},
              "MX1": set(),
              # nothing between the pad rows of the SAV-541+ (its two source pads are one lead inside)
              "Q1": set(), "Q2": set(), "Q3": set(), "Q4": set()}   # nets allowed under these ICs
# nets that pass between the pads of a part inside a unit (its pad gap is theirs only), and the order in which a
# rail's pads join its tree (the source first)
BRIDGES = {"L701": {"+2V8_DIG"}, "C208": {"+2V8_VCO"}, "C213": {"+2V8_VCO"},
           "RJ1": {"VTUNE", "RF_FB"}, "RJ2": {"RF_FB"}, "RJ3": {"SAW_OUT"}, "RJ4": {"DRV_TRIM", "VG_FINAL"},
           "RJ7": {"REF_MCU"}, "RJ8": {"VRM_PG", "VRM_EN"}, "RJ9": {"+3V3_IF", "VG_FINAL", "DRV_TRIM", "IDQ_SENSE"},
           "RJ10": {"VG_TRIM", "DRV_TRIM", "IDQ_SENSE", "STREAM", "VPA_SENSE"}, "R623": {"VRM_ENI"},
           "RJ11": {"IDQ_SENSE"}, "RJ12": {"V_PA"},
           "R102": {"MUXOUT", "PLL_LE", "PLL_DATA", "REF_MCU", "PLL_CLK"}}
TREE_ORDER = {"+2V8_VCO": ["U3.5", "C220.1", "R210.1", "R208.1", "R205.1", "R201.1"],
              "+3V3_RF": ["L604.2", "C618.1", "U5.1", "U5.3", "C621.1", "RJ1.2"],
              "+3V3_IF": ["RJ1.1", "C302.1", "C301.1", "U10.5", "RJ4.1", "RJ2.1", "C619.1", "U4.1", "U4.3"],
              "+3V3_VCO": ["RJ2.2", "C219.1", "U3.1", "U3.3", "L203.2", "C215.1", "C216.1"],
              "+5V0_VP": ["U7.5", "RJ10.1", "C613.1"], "+5V0_VP_B": ["RJ10.2", "C624.1", "U12.5", "R102.1"],
              "+3V3_PA": ["RJ4.2", "PA1.4", "C611.1", "RJ11.1"]}

STAGE = {p["ref"]: p["stage"][:2] for p in design.PARTS}
NX = int(round(pl.BOARD_W / RES)) + 1
NY = int(round(pl.BOARD_H / RES)) + 1

_lib = None


def lib():
    global _lib
    if _lib is None:
        so = os.path.join(HERE, "build", "libastar.so")
        _lib = ctypes.CDLL(so)
        f = _lib.astar
        u8 = np.ctypeslib.ndpointer(np.uint8, flags="C")
        i32 = np.ctypeslib.ndpointer(np.int32, flags="C")
        f.argtypes = [ctypes.c_int, ctypes.c_int, u8, u8, u8, u8, i32, i32, ctypes.c_int, ctypes.c_float,
                      np.ctypeslib.ndpointer(np.float32, flags="C"), i32, i32, ctypes.c_int, ctypes.c_long]
        f.restype = ctypes.c_int
    return _lib


def mm(v):
    return pcbnew.FromMM(v)


def P(x, y):
    from gen_board import OX, OY
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def B(v):
    from gen_board import OX, OY
    return (pcbnew.ToMM(v.x) - OX, pcbnew.ToMM(v.y) - OY)


# ------------------------------------------------------------------------------------------------------------------
# rasterisation
# ------------------------------------------------------------------------------------------------------------------
def raster_polys(polys):
    """Flat cell indices covered by a list of polygons (board mm)."""
    out = []
    for pts in polys:
        xs = [p[0] / RES for p in pts]
        ys = [p[1] / RES for p in pts]
        x0, y0 = max(0, int(math.floor(min(xs))) - 1), max(0, int(math.floor(min(ys))) - 1)
        x1, y1 = min(NX - 1, int(math.ceil(max(xs))) + 1), min(NY - 1, int(math.ceil(max(ys))) + 1)
        if x1 < x0 or y1 < y0:
            continue
        im = Image.new("L", (x1 - x0 + 1, y1 - y0 + 1), 0)
        ImageDraw.Draw(im).polygon([(x - x0, y - y0) for x, y in zip(xs, ys)], fill=1, outline=1)
        a = np.asarray(im)
        jj, ii = np.nonzero(a)
        out.append((jj + y0) * NX + (ii + x0))
    return np.unique(np.concatenate(out)) if out else np.zeros(0, np.int64)


def capsule(x1, y1, x2, y2, r, n=12):
    """Polygon of a segment buffered by r."""
    a = math.atan2(y2 - y1, x2 - x1)
    pts = []
    for k in range(n + 1):
        t = a + math.pi / 2 + math.pi * k / n
        pts.append((x2 + r * math.cos(t - math.pi), y2 + r * math.sin(t - math.pi)))
    for k in range(n + 1):
        t = a + math.pi / 2 + math.pi * k / n
        pts.append((x1 + r * math.cos(t), y1 + r * math.sin(t)))
    return pts


def circle(x, y, r, n=20):
    return [(x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def polyset_pts(ps):
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        out.append([B(o.CPoint(k)) for k in range(o.PointCount())])
    return out


class Item:
    """A piece of copper on L1 with its net; rasters cached per inflation."""

    def __init__(self, net, kind, shape, ref=None, routed=False):
        self.net, self.kind, self.shape, self.ref, self.cache, self.routed = net, kind, shape, ref, {}, routed

    def cells(self, r):
        r = round(r, 3)
        if r not in self.cache:
            k, s = self.kind, self.shape
            if k == "pad":
                ps = pcbnew.SHAPE_POLY_SET()
                s.TransformShapeToPolygon(ps, pcbnew.F_Cu, mm(r), mm(0.005), pcbnew.ERROR_OUTSIDE)
                polys = polyset_pts(ps)
            elif k == "seg":
                x1, y1, x2, y2, w = s
                polys = [capsule(x1, y1, x2, y2, w / 2 + r)]
            elif k == "via":
                x, y = s
                polys = [circle(x, y, VIA_D / 2 + r)]
            elif k == "poly":
                polys = [s] if r == 0 else [list(p) for p in buffer_poly(s, r)]
            self.cache[r] = raster_polys(polys)
        return self.cache[r]


def buffer_poly(pts, r):
    ps = pcbnew.SHAPE_POLY_SET()
    ch = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in pts:
        ch.Append(P(x, y))
    ch.SetClosed(True)
    ps.AddOutline(ch)
    ps.Inflate(mm(r), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.005))
    return polyset_pts(ps)


class Router:
    def __init__(self, b, nets, fps):
        self.b, self.nets, self.fps = b, nets, fps
        self.items = []
        self.cnt = {}               # r -> count of items covering each cell
        self.static = np.zeros(NX * NY, np.uint8)   # edge band (blocked for every net)
        self.keep = []              # (cells_by_r function, nets allowed)
        self.tracks = {}            # net -> list of [x1, y1, x2, y2, w, PCB_TRACK]
        self.failed = []
        self.fail_detail = []
        self.g = np.zeros(8 * NX * NY, np.float32)
        self.frm = np.zeros(8 * NX * NY, np.int32)
        self.out = np.zeros(200000, np.int32)
        self.rf_nets = set()
        self.gnd_cnt = {}
        self.rf_mask = {}
        self.tcnt = {}              # r -> count of routed tracks covering each cell
        for fp in fps.values():
            for pad in fp.Pads():
                if pad.IsOnLayer(pcbnew.F_Cu):
                    self.add(Item(pad.GetNetname(), "pad", pad, fp.GetReference()))
            for g in fp.GraphicalItems():
                if g.GetLayer() == pcbnew.F_Cu and g.GetClass() == "PCB_SHAPE":
                    a, e = B(g.GetStart()), B(g.GetEnd())
                    self.add(Item("__loop__", "seg", (a[0], a[1], e[0], e[1], pcbnew.ToMM(g.GetWidth())), fp.GetReference()))
            pads = [p for p in fp.Pads() if p.IsOnLayer(pcbnew.F_Cu) and p.GetNumber()]
            if fp.GetReference() in ("U6", "U1"):          # fine-pitch rows: keep each pad's escape lane open
                cx, cy = B(fp.GetPosition())
                for pad in pads:                 # fan-out zone: straight out of each pad, 0.8 mm past its tip
                    ps = pcbnew.SHAPE_POLY_SET()
                    pad.TransformShapeToPolygon(ps, pcbnew.F_Cu, 0, mm(0.005), pcbnew.ERROR_OUTSIDE)
                    pts = polyset_pts(ps)[0]
                    x, y = B(pad.GetPosition())
                    dx, dy = x - cx, y - cy
                    if abs(dx) > abs(dy):
                        ext = [(px + math.copysign(0.8, dx), py) for px, py in pts]
                    else:
                        ext = [(px, py + math.copysign(0.8, dy)) for px, py in pts]
                    xs = [p[0] for p in pts + ext]
                    ys = [p[1] for p in pts + ext]
                    hull = [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]
                    self.add(Item(pad.GetNetname() or "__nc__", "poly", hull, fp.GetReference()))
            for z in fp.Zones():             # rule areas inside footprints (U.FL centre, PA block)
                if z.GetIsRuleArea() and z.GetDoNotAllowTracks():
                    self.add(Item("__keepout__", "poly", polyset_pts(z.Outline())[0], fp.GetReference()))
            for pad in fp.Pads():            # NPTH holes: keep copper away
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    x, y = B(pad.GetPosition())
                    self.add(Item("__hole__", "via", (x, y), fp.GetReference()))

    # -- bookkeeping ---------------------------------------------------------------------------------------------
    def add(self, it, sign=1):
        if sign > 0:
            self.items.append(it)
        else:
            self.items.remove(it)
        for r, c in self.cnt.items():
            c[it.cells(r)] += sign
        if it.routed:
            for r, c in self.tcnt.items():
                c[it.cells(r)] += sign
        if it.net == "GND":
            for r, c in self.gnd_cnt.items():
                c[it.cells(r)] += sign
        if it.net in self.rf_nets and it.kind == "seg":
            self.rf_mask.clear()

    def tcounts(self, r):
        r = round(r, 3)
        if r not in self.tcnt:
            c = np.zeros(NX * NY, np.int32)
            for it in self.items:
                if it.routed:
                    c[it.cells(r)] += 1
            self.tcnt[r] = c
        return self.tcnt[r]

    def rip(self, net):
        """Remove the routed tracks of a net (drawn copper stays)."""
        keep = []
        for tr in self.tracks.get(net, []):
            if not tr[7]:
                keep.append(tr)
                continue
            self.b.Remove(tr[5])
            if tr[6] is not None:
                self.add(tr[6], -1)
        self.tracks[net] = keep

    def counts(self, r):
        r = round(r, 3)
        if r not in self.cnt:
            c = np.zeros(NX * NY, np.int32)
            for it in self.items:
                c[it.cells(r)] += 1
            self.cnt[r] = c
        return self.cnt[r]

    def gnd_counts(self, r):
        r = round(r, 3)
        if r not in self.gnd_cnt:
            c = np.zeros(NX * NY, np.int32)
            for it in self.items:
                if it.net == "GND":
                    c[it.cells(r)] += 1
            self.gnd_cnt[r] = c
        return self.gnd_cnt[r]

    def blocked(self, net, w, extra=0.0, ignore_routed=False):
        r = w / 2 + CLR + MARGIN + extra
        c = self.counts(r).astype(np.int32)
        if ignore_routed:
            c -= self.tcounts(r)
        if net == "GND":
            c -= self.gnd_counts(r)
        else:
            for it in self.items:
                if it.net == net and not (ignore_routed and it.routed):
                    c[it.cells(r)] -= 1
        bl = (c > 0)
        # 50 ohm lines: other nets keep RF_CLR
        if net not in self.rf_nets:
            rr = round(w / 2 + RF_CLR + MARGIN, 3)
            if rr not in self.rf_mask:
                m = np.zeros(NX * NY, bool)
                for it in self.items:
                    if it.net in self.rf_nets and it.kind == "seg" and it.shape[4] >= W50 - 1e-6:
                        m[it.cells(rr)] = True
                self.rf_mask[rr] = m
            bl |= self.rf_mask[rr]
        # edge band
        e = int(math.ceil((EDGE + w / 2 + MARGIN) / RES))
        bl2 = bl.reshape(NY, NX)
        bl2[:e, :] = True
        bl2[-e:, :] = True
        bl2[:, :e] = True
        bl2[:, -e:] = True
        for cells_fn, allowed in self.keep:
            if net not in allowed:
                bl[cells_fn(w / 2 + MARGIN)] = True
        return bl.astype(np.uint8)

    # -- copper -------------------------------------------------------------------------------------------------
    def track(self, net, x1, y1, x2, y2, w, routed=False):
        t = pcbnew.PCB_TRACK(self.b)
        t.SetStart(P(x1, y1))
        t.SetEnd(P(x2, y2))
        t.SetWidth(mm(w))
        t.SetLayer(pcbnew.F_Cu)
        t.SetNet(self.nets[net])
        self.b.Add(t)
        it = Item(net, "seg", (x1, y1, x2, y2, w), routed=routed)
        self.add(it)
        self.tracks.setdefault(net, []).append([x1, y1, x2, y2, w, t, it, routed])
        return t

    def via(self, net, x, y):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(P(x, y))
        v.SetWidth(mm(VIA_D))
        v.SetDrill(mm(VIA_DRILL))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(self.nets[net])
        self.b.Add(v)
        self.add(Item(net, "via", (x, y)))
        return v

    def free(self, net, cells, r=None):
        """True if the cells (raster of a candidate item already inflated by the clearance) touch no copper of
        another net and stay inside the board."""
        r = 0.0
        c = self.counts(r)[cells].astype(np.int32)
        if net == "GND":
            own = self.gnd_counts(r)[cells].astype(np.int32)
        else:
            own = np.zeros(len(cells), np.int32)
            pos = {int(v): i for i, v in enumerate(cells)}
            for it in self.items:
                if it.net == net:
                    for v in np.intersect1d(it.cells(r), cells):
                        own[pos[int(v)]] += 1
        if np.any(c - own > 0):
            return False
        x, y = cells % NX * RES, cells // NX * RES
        return bool(np.all((x > EDGE) & (y > EDGE) & (x < pl.BOARD_W - EDGE) & (y < pl.BOARD_H - EDGE)))


# ------------------------------------------------------------------------------------------------------------------
def pad_xy(fps, ref, num):
    for pad in fps[ref].Pads():
        if pad.GetNumber() == num:
            return B(pad.GetPosition())
    raise KeyError((ref, num))


# fixed ground vias: offsets from the pad centre of the track's corners, the last one the via
GND_VIA_AT = {"L1.2": [(-0.46, 0.6)],    # the tank's ground end, beside the loop
              # MCU ground pins whose neighbours leave no room: under the body (8, 22), outward (24, 35)
              "U6.8": [(0.86, 0.0), (1.26, -0.3)], "U6.22": [(0.0, -2.06)], "U6.24": [(0.6, 1.2)],
              "U6.35": [(1.44, 0.0), (2.14, -0.5)], "U6.44": [(0.0, 1.41)],   # 44 (BOOT0): under the VDD11 run
              # C701 (pin 25) north of its pad, out of the VRM lines' lane; U10's ground pin north-east, out of the corridor
              "C701.2": [(0.0, -0.9)], "U10.3": [(0.45, -0.55)],
              }
GND_PAD_TRACK = {"U5.2": "C621.2"}   # ground pin joined straight to a neighbour's ground pad (its via): nothing under U5's
                                     # body but the VRM lines between its pad rows
FULL_PADS = {"L11.2", "C115.2"}   # ground pads joined solid to the L1 pour (too little room for thermal spokes)
GND_PAD_LINK = {"U6.47": ("J5.2", 2.6)}  # ground pin joined to a ground pad that has a via: up, across at this
                                         # height above the target pad, up again


def gnd_link(R, fp, pad, x, y):
    """A ground pad with no room for a via: a short track to a ground pad within 1.5 mm that has one."""
    best = None
    for it in R.items:
        if it.kind != "pad" or it.net != "GND" or (it.ref == fp.GetReference() and it.shape.GetNumber() == pad.GetNumber()):
            continue
        cx, cy = B(it.shape.GetPosition())
        d = math.hypot(cx - x, cy - y)
        if d > 1.5 or (best and d >= best[0]):
            continue
        w = 0.2
        sc = Item("GND", "seg", (x, y, cx, cy, w)).cells(CLR + MARGIN)
        if R.free("GND", sc, CLR + MARGIN):
            best = (d, cx, cy)
    if best is not None:
        R.track("GND", x, y, best[1], best[2], 0.2)
        return True
    # else a short searched path (at most 3 mm) to a ground pad nearby
    me = [it for it in R.items if it.kind == "pad" and it.ref == fp.GetReference()
          and it.shape.GetNumber() == pad.GetNumber()][0]
    near = [it for it in R.items if it.kind == "pad" and it.net == "GND" and it is not me
            and math.hypot(B(it.shape.GetPosition())[0] - x, B(it.shape.GetPosition())[1] - y) < 2.0]
    if not near:
        return False
    dst = np.unique(np.concatenate([it.cells(0) for it in near]))
    path = search(R, "GND", 0.2, me.cells(0), dst, near)
    if path is None:
        return False
    L = sum(math.hypot(b2[0] - a[0], b2[1] - a[1]) for a, b2 in zip(path[:-1], path[1:]))
    if L > 3.0:
        return False
    emit(R, "GND", 0.2, path)
    return True


def gnd_vias(R):
    """A via next to every ground pad, outward from its footprint, joined by a short track."""
    n_ok, n_bad = 0, []
    for ref, fp in R.fps.items():
        if ref == "PA1":
            continue
        cx, cy = B(fp.GetPosition())
        for pad in fp.Pads():
            if pad.GetNetname() != "GND" or not pad.IsOnLayer(pcbnew.F_Cu):
                continue
            x, y = B(pad.GetPosition())
            sx, sy = pcbnew.ToMM(pad.GetBoundingBox().GetWidth()), pcbnew.ToMM(pad.GetBoundingBox().GetHeight())
            if sx >= 1.4 and sy >= 1.4:          # large pad (exposed pad, cell pad): via in the pad
                R.via("GND", x, y)
                n_ok += 1
                continue
            key = f"{ref}.{pad.GetNumber()}"
            if key in FULL_PADS:
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)   # the +3.3 V feed passes close: solid to the pour
            if key in GND_PAD_LINK:
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)   # no thermal spokes room: solid to the pour
                tref, tnum = GND_PAD_LINK[key][0].split(".")
                tp = [q for q in R.fps[tref].Pads() if q.GetNumber() == tnum][0]
                tx, ty = B(tp.GetPosition())
                ym = ty + GND_PAD_LINK[key][1]
                for (xa_, ya_), (xb_, yb_) in (((x, y), (x, ym)), ((x, ym), (tx, ym)), ((tx, ym), (tx, ty))):
                    R.track("GND", xa_, ya_, xb_, yb_, 0.2)
                n_ok += 1
                continue
            if key in GND_PAD_TRACK:
                tref, tnum = GND_PAD_TRACK[key].split(".")
                R.track("GND", x, y, *pad_xy(R.fps, tref, tnum), 0.25)
                n_ok += 1
                continue
            if key in GND_VIA_AT:
                pts = [(x, y)] + [(x + dx, y + dy) for dx, dy in GND_VIA_AT[key]]
                for (xa_, ya_), (xb_, yb_) in zip(pts[:-1], pts[1:]):
                    R.track("GND", xa_, ya_, xb_, yb_, 0.2)
                vx, vy = pts[-1]
                R.via("GND", vx, vy)
                n_ok += 1
                continue
            ang0 = math.atan2(y - cy, x - cx) if (x, y) != (cx, cy) else 0.0
            if len(list(fp.Pads())) >= 5 and (x, y) != (cx, cy) and ref != "MX1":
                # IC: under the body first, straight in from the pad row so the stub stays in the pad's own lane
                dx, dy = x - cx, y - cy
                ang0 = math.atan2(0.0, -dx) if abs(dx) > abs(dy) else math.atan2(-dy, 0.0)
            done = False
            for dist_extra in (0.45, 0.6, 0.8, 1.0, 1.3):
                for k in range(16):
                    a = ang0 + (k + 1) // 2 * (1 if k % 2 else -1) * math.pi / 8
                    reach = abs(sx / 2 * math.cos(a)) + abs(sy / 2 * math.sin(a))
                    d = reach + dist_extra
                    vx, vy = x + d * math.cos(a), y + d * math.sin(a)
                    vc = Item("GND", "via", (vx, vy)).cells(CLR + MARGIN)
                    w = min(0.4, 0.8 * min(sx, sy))
                    sc = Item("GND", "seg", (x, y, vx, vy, w)).cells(CLR + MARGIN)
                    if not (R.free("GND", vc, CLR + MARGIN) and R.free("GND", sc, CLR + MARGIN)):
                        continue
                    if any(math.hypot(it.shape[0] - vx, it.shape[1] - vy) < VIA_D + 0.3
                           for it in R.items if it.kind == "via"):
                        continue
                    R.track("GND", x, y, vx, vy, w)
                    R.via("GND", vx, vy)
                    done = True
                    break
                if done:
                    break
            if not done:
                done = gnd_link(R, fp, pad, x, y)
            if done:
                n_ok += 1
            else:
                n_bad.append(f"{ref}.{pad.GetNumber()}")
    print(f"ground vias: {n_ok} pads with a via; no room at {n_bad}")
    return n_bad


# ------------------------------------------------------------------------------------------------------------------
JUMPER_PADS = {"SOT-343_SAV541": ("2", "4")}    # footprint -> pads joined inside the package (gen_footprints.py)


def jumper_group(R, pad_item):
    """The jumper pad group (pads joined inside the package) a pad belongs to, or None."""
    g = JUMPER_PADS.get(str(R.fps[pad_item.ref].GetFPID().GetLibItemName()))
    return g if g and pad_item.shape.GetNumber() in g else None


def route_net(R, net, w, stage=None):
    """Connect every pad of the net, nearest component to the tree first; with a stage, only that stage's pads (the
    copper already on the net joins them as it is)."""
    pads = [it for it in R.items if it.net == net and it.kind == "pad" and (stage is None or STAGE.get(it.ref) == stage)]
    if len(pads) < 2:
        return []
    # components: pads that overlap are already joined
    comps = []
    for p in pads:
        cells = set(p.cells(0).tolist())
        merged = [c for c in comps if c["cells"] & cells]
        new = {"cells": cells, "pads": [p]}
        for c in merged:
            new["cells"] |= c["cells"]
            new["pads"] += c["pads"]
            comps.remove(c)
        comps.append(new)
    # pads of one jumper pad group (one lead inside the package) are one component
    for c in list(comps):
        if c not in comps:
            continue
        for o in list(comps):
            if o is c or o not in comps:
                continue
            if any(p.ref == q.ref and jumper_group(R, p) and jumper_group(R, p) == jumper_group(R, q)
                   for p in c["pads"] for q in o["pads"]):
                c["cells"] |= o["cells"]
                c["pads"] += o["pads"]
                comps.remove(o)
    # start from the component with the most pads, or as TREE_ORDER says
    order = TREE_ORDER.get(net, [])

    def rank(c):
        names = [f"{p.ref}.{p.shape.GetNumber()}" for p in c["pads"]]
        r = [order.index(n) for n in names if n in order]
        return min(r) if r else len(order)
    comps.sort(key=lambda c: (rank(c), -len(c["pads"])))
    pre = [tr for tr in R.tracks.get(net, []) if tr[6] is not None]
    for tr in pre:                            # copper on the net (drawn or routed) joins the components it touches
        tc = set(tr[6].cells(0).tolist())
        hit = [c for c in comps if c["cells"] & tc]
        new = {"cells": tc, "pads": []}
        for c in hit:
            new["cells"] |= c["cells"]
            new["pads"] += c["pads"]
            comps.remove(c)
        comps.append(new)
    comps = [c for c in comps if c["pads"]] + [c for c in comps if not c["pads"]]
    if any(not c["pads"] for c in comps):
        comps = [c for c in comps if c["pads"]]   # a drawn piece touching no pad is left alone
    comps.sort(key=lambda c: (rank(c), -len(c["pads"])))
    if len(comps) < 2:
        return []
    tree = comps.pop(0)
    tree_cells = np.fromiter(tree["cells"], np.int64)
    left = []                                  # components that could not reach the tree

    def pdist(a_pads, b_pads):
        ap = np.array([B(p.shape.GetPosition()) for p in a_pads])
        bp = np.array([B(p.shape.GetPosition()) for p in b_pads])
        return np.min(np.hypot(ap[:, None, 0] - bp[None, :, 0], ap[:, None, 1] - bp[None, :, 1]))

    def width_for(pads_):
        wc = min(w, max(W_DEFAULT, min(pad_short(p.shape) for p in pads_)))
        return W_DEFAULT if any(p.ref in FINE for p in pads_) else wc

    def join(src_cells, src_pads, dst_cells, dst_pads):
        """A path from one cluster to another within the detour cap, emitted; the new cells, or None."""
        wc = width_for(src_pads + dst_pads)
        path = search(R, net, wc, src_cells, dst_cells, dst_pads)
        if path is not None:
            L = sum(math.hypot(x2 - x1, y2 - y1) for (x1, y1), (x2, y2) in zip(path[:-1], path[1:]))
            if L > DETOUR[0] * pdist(src_pads, dst_pads) + DETOUR[1]:
                path = None
        if path is None:
            return None, wc
        segs = emit(R, net, wc, path)
        return [set(Item(net, "seg", (*sg, 0.0)).cells(0).tolist()) for sg in segs], wc

    while comps:
        comps.sort(key=lambda c: (rank(c), pdist(c["pads"], tree["pads"])))
        src = comps.pop(0)
        new, wc = join(np.fromiter(src["cells"], np.int64), src["pads"], tree_cells, tree["pads"])
        if new is None:
            left.append(src)
            continue
        tree["pads"] += src["pads"]
        tree_cells = np.unique(np.concatenate([tree_cells, np.fromiter(src["cells"], np.int64)] +
                                              [np.fromiter(c, np.int64) for c in new]))
    # second pass: a component that missed the tree joins the nearest other cluster, parts of one stage first,
    # so that what stays open is the feed between stages rather than a capacitor beside its own pin
    clusters = [{"cells": set(tree_cells.tolist()), "pads": tree["pads"]}] + left
    tried = set()
    stg = lambda c: {STAGE.get(p.ref) for p in c["pads"]}
    while len(clusters) > 1:
        cand = []
        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                a, b = clusters[i], clusters[j]
                k = frozenset([frozenset(f"{p.ref}.{p.shape.GetNumber()}" for p in a["pads"]),
                               frozenset(f"{p.ref}.{p.shape.GetNumber()}" for p in b["pads"])])
                if k not in tried:
                    cand.append((0 if stg(a) & stg(b) else 1, pdist(a["pads"], b["pads"]), i, j, k))
        if not cand:
            break
        cand.sort(key=lambda t: t[:2])
        merged = False
        for _, _, i, j, k in cand:
            a, b = clusters[i], clusters[j]
            if len(a["cells"]) > len(b["cells"]):
                a, b = b, a
            new, wc = join(np.fromiter(a["cells"], np.int64), a["pads"], np.fromiter(b["cells"], np.int64), b["pads"])
            tried.add(k)
            if new is None:
                continue
            b["cells"] |= a["cells"]
            for c in new:
                b["cells"] |= c
            b["pads"] = b["pads"] + a["pads"]
            clusters.remove(a)
            merged = True
            break
        if not merged:
            break
    clusters.sort(key=lambda c: -len(c["pads"]))
    main_ = clusters[0]
    fails = []
    for c in clusters[1:]:
        fails.append(([f"{p.ref}.{p.shape.GetNumber()}" for p in c["pads"]], np.fromiter(c["cells"], np.int64),
                      np.fromiter(main_["cells"], np.int64), list(main_["pads"]), width_for(c["pads"] + main_["pads"])))
    return fails


def blockers(R, net, fail):
    """Nets whose routed tracks lie on the path this connection would take if routed tracks were not there."""
    _, src_cells, dst_cells, dst_pads, wc = fail
    path = search(R, net, wc, src_cells, dst_cells, dst_pads, ignore_routed=True)
    if path is None:
        return None
    cells = np.unique(np.concatenate([Item(net, "seg", (x1, y1, x2, y2, wc)).cells(CLR)
                                      for (x1, y1), (x2, y2) in zip(path[:-1], path[1:])]))
    out = set()
    for it in R.items:
        if it.routed and it.net != net and np.intersect1d(it.cells(0), cells).size:
            out.add(it.net)
    return out


def route_all(R, order):
    """Two passes. Pass 1 joins, for every net, the pads of one stage only (the parts of one area colour), in order;
    a net that fails rips up the nets in its way (each at most MAX_RIP times) and is routed before them. Pass 2 adds
    the legs between stages on top of that copper, without ripping anything; what fails there stays open."""
    MAX_RIP = 4
    rips = {}
    queue = list(order)

    def stages(net):
        c = collections.Counter(STAGE.get(it.ref) for it in R.items if it.net == net and it.kind == "pad")
        return [st for st, n in sorted(c.items(), key=lambda t: str(t[0])) if n > 1]

    while queue:
        net = queue.pop(0)
        fails = []
        for st in stages(net):
            fails += route_net(R, net, WIDTH.get(net, W_DEFAULT), st)
        if not fails:
            continue
        bl = blockers(R, net, fails[0])
        if not bl or rips.get(net, 0) >= MAX_RIP or any(rips.get(n, 0) >= MAX_RIP for n in bl):
            continue
        rips[net] = rips.get(net, 0) + 1
        for n in [net] + sorted(bl):
            rips[n] = rips.get(n, 0) + (n != net)
            R.rip(n)
            if n in queue:
                queue.remove(n)
        queue[:0] = [net] + sorted(bl)
    for net in order:
        for f in route_net(R, net, WIDTH.get(net, W_DEFAULT)):
            R.failed.append((net, f[0]))
            R.fail_detail.append((net, f))


def diagnose(R):
    """For each failed connection, the first relaxation under which a path exists."""
    keep0 = R.keep
    base = R.keep[:1]            # the tank keep-out only (the PA block's is an item)
    for net, f in R.fail_detail:
        _, sc, dc, dp, wc = f
        res = "WALL"
        for name, keep, ign in (("detour", keep0, False), ("reservations", base, False),
                                ("routed", keep0, True), ("both", base, True)):
            R.keep = keep
            path = search(R, net, wc, sc, dc, dp, ignore_routed=ign)
            if path is not None:
                L = sum(math.hypot(x2 - x1, y2 - y1) for (x1, y1), (x2, y2) in zip(path[:-1], path[1:]))
                res = f"{name} L={L:.1f}"
                if ign:
                    cells = np.unique(np.concatenate([Item(net, "seg", (x1, y1, x2, y2, wc)).cells(CLR)
                                                      for (x1, y1), (x2, y2) in zip(path[:-1], path[1:])]))
                    hit = sorted({it.net for it in R.items if it.routed and it.net != net
                                  and np.intersect1d(it.cells(0), cells).size})
                    res += f" crosses {hit}"
                break
        R.keep = keep0
        print(f"   DIAG {net} {f[0]}: {res}")


def pad_short(pad):
    sz = pad.GetSize(pcbnew.F_Cu) if hasattr(pad, "GetSize") else pad.GetSize()
    return min(pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y))


def search(R, net, w, src_cells, dst_cells, dst_pads, extra=0.0, ignore_routed=False):
    bl = R.blocked(net, w, extra, ignore_routed)
    src = np.zeros(NX * NY, np.uint8)
    dst = np.zeros(NX * NY, np.uint8)
    src[src_cells] = 1
    dst[dst_cells] = 1
    bl[src_cells] = 0      # own pads are free
    pen = R.penalty
    hp = [B(p.shape.GetPosition()) for p in dst_pads][:64]
    hx = np.array([int(round(x / RES)) for x, _ in hp], np.int32)
    hy = np.array([int(round(y / RES)) for _, y in hp], np.int32)
    n = lib().astar(NX, NY, bl, src, dst, pen, hx, hy, len(hp), 0.6, R.g, R.frm, R.out, len(R.out), 6_000_000)
    if n < 0:
        return None
    cells = R.out[:n][::-1]
    return [(int(c) % NX * RES, int(c) // NX * RES) for c in cells]


def emit(R, net, w, pts):
    """Tracks along the path, collinear runs merged; ends tied to pad centres or existing tracks."""
    simp = [pts[0]]
    for i in range(1, len(pts) - 1):
        (x0, y0), (x1, y1), (x2, y2) = simp[-1], pts[i], pts[i + 1]
        if abs((x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1)) > 1e-9:
            simp.append(pts[i])
    simp.append(pts[-1])
    # snap the ends onto own-net copper centres (pad centre or a track's centre line) if the path ends inside it
    for end in (0, -1):
        x, y = simp[end]
        snap = None
        for it in R.items:
            if it.net != net:
                continue
            if it.kind == "pad" and it.shape.HitTest(P(x, y), mm(w / 2 + 0.08)):
                cx, cy = B(it.shape.GetPosition())
                snap = (x, y)
                # as far towards the pad centre as the clearance allows, and at least inside the pad
                for f in (1.0, 0.75, 0.5, 0.35, 0.2, 0.1):
                    qx, qy = x + f * (cx - x), y + f * (cy - y)
                    if it.shape.HitTest(P(qx, qy)) and pad_link_clear(R, net, w, x, y, qx, qy):
                        snap = (qx, qy)
                        break
                break
        if snap is None:
            for tr in R.tracks.get(net, []):
                x1, y1, x2, y2, tw, t = tr[:6]
                px, py, d = project(x, y, x1, y1, x2, y2)
                if d <= tw / 2 + w / 2 + 0.08:
                    snap = (px, py)
                    split(R, net, tr, px, py)
                    break
        if snap and (abs(snap[0] - x) > 1e-6 or abs(snap[1] - y) > 1e-6):
            if end == 0:
                simp.insert(0, snap)
            else:
                simp.append(snap)
    segs = []
    for (x1, y1), (x2, y2) in zip(simp[:-1], simp[1:]):
        if abs(x1 - x2) + abs(y1 - y2) < 1e-6:
            continue
        R.track(net, x1, y1, x2, y2, w, routed=True)
        segs.append((x1, y1, x2, y2))
    return segs


def pad_link_clear(R, net, w, x, y, cx, cy):
    cells = Item(net, "seg", (x, y, cx, cy, w)).cells(CLR + MARGIN)
    return R.free(net, cells, CLR + MARGIN)


def project(x, y, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L2))
    px, py = x1 + t * dx, y1 + t * dy
    return px, py, math.hypot(x - px, y - py)


def split(R, net, tr, px, py):
    x1, y1, x2, y2, w, t = tr[:6]
    if math.hypot(px - x1, py - y1) < 1e-4 or math.hypot(px - x2, py - y2) < 1e-4:
        return
    t.SetEnd(P(px, py))
    tr[2], tr[3] = px, py
    t2 = pcbnew.PCB_TRACK(R.b)
    t2.SetStart(P(px, py))
    t2.SetEnd(P(x2, y2))
    t2.SetWidth(mm(w))
    t2.SetLayer(pcbnew.F_Cu)
    t2.SetNet(R.nets[net])
    R.b.Add(t2)
    R.tracks[net].append([px, py, x2, y2, w, t2, None, tr[7]])


# ------------------------------------------------------------------------------------------------------------------
# 50 ohm lines
# ------------------------------------------------------------------------------------------------------------------
W50 = 2.08


def rf_lines(R):
    """The RF chain down the left column, drawn from the pad positions: the LO line straight down out of the can
    (L204 -> C218 DC block -> mixer LO pin 10) with the PLL tap R213 off C218's output pad, the mixer's RF pin 5 straight
    down to FL1, FL1 to FL2, FL2 along the board's west edge to the PA block's RF input on its west edge."""
    f = R.fps
    lines = []
    x5, y5 = pad_xy(f, "MX1", "5")
    xi1, yi1 = pad_xy(f, "FL1", "1")
    xo1, yo1 = pad_xy(f, "FL1", "3")
    xi2, yi2 = pad_xy(f, "FL2", "1")
    xo2, yo2 = pad_xy(f, "FL2", "3")
    xpa, ypa = pad_xy(f, "PA1", "1")
    lines += [("RF_MIX", [(x5, y5), (x5, y5 + 1.3)], 0.76), ("RF_MIX", [(x5, y5 + 1.3), (xi1, yi1)], 0.6)]
    lines += [("SAW_MID", [(xo1, yo1), (xi2, yi2)], 0.6)]
    # FL2's output west to the RF lane along the board's west edge, down it and east into the PA block's RF input on its
    # west edge (DRV_TRIM and VG_FINAL leave the block's west edge on either side of it: DRV_TRIM north of it between the
    # lane and the block, VG_FINAL over it through the bridge RJ3)
    xw = EDGE + 0.65
    lines += [("SAW_OUT", [(xo2, yo2), (xw, yo2), (xw, ypa), (xpa, ypa)], 0.6)]
    # LO line: L204 straight down out of the can, through C218 into the mixer's LO pin 10
    xl, yl = pad_xy(f, "L204", "2")
    x10, y10 = pad_xy(f, "MX1", "10")
    cA, cB = pad_xy(f, "C218", "1"), pad_xy(f, "C218", "2")
    lines += [("LO_M", [(xl, yl), (xl, yl + 1.3)], 0.5), ("LO_M", [(xl, yl + 1.3), (xl, cA[1] - 0.9)], W50),
              ("LO_M", [(xl, cA[1] - 0.9), cA], 0.6),
              ("LO_OUT", [cB, (x10, cB[1] + 0.6)], 0.6), ("LO_OUT", [(x10, cB[1] + 0.6), (x10, y10)], 0.76)]
    xt, yt = pad_xy(f, "R213", "1")                  # the PLL tap off the LO line, at C218's output pad
    lines += [("LO_OUT", [(xt, yt), (cB[0], yt)], 0.3)]
    for net, pts, w in lines:
        R.rf_nets.add(net)
        for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
            R.track(net, x1, y1, x2, y2, w)
    return lines


def tank_box():
    """The tank loop's keep-clear box (PRD 02 §3.1): TANK_CLEAR round L1's body, except on its pad side."""
    x, y, rot = pl.PLACE["L1"]
    h = 3.54 / 2 + TANK_CLEAR
    k = 1.77
    if int(rot) % 360 == 270:                     # pads to the west of the body
        return (x - k, y - h, x + h, y + h)
    return (x - h, y - h, x + h, y + k)


def vtune_path(fps):
    """VTUNE from the loop filter's output R108 (on the PLL's west side) west and up between the pads of RJ1 to the
    VCO can's east wall, up outside the wall, west along the top edge above the can and the tank's keep-clear, and
    down into the varactor feed R204 at the can's north-west corner."""
    xa, ya = pad_xy(fps, "R108", "2")
    xb, yb = pad_xy(fps, "R204", "1")
    yj = B(fps["RJ1"].GetPosition())[1] - 0.4      # between the pads of RJ1, north of RF_FB
    xs = pl.CAN[2] + 0.65                          # outside the can's via fence (vias on the wall line, 0.6 mm pads)
    yt = EDGE + 0.25                               # along the top board edge
    xd = xa - 0.9                                  # the diagonal up to RJ1 starts west of R108
    return [(xa, ya), (xd, ya), (xd - (ya - yj), yj), (xs, yj), (xs, yt), (xb, yt), (xb, yb)]


def rffb_path(fps):
    """RF_FB from the tap R213 at the LO line east below the can, between the pads of RJ2 and RJ1, then parallel to
    VTUNE on its south-west side down to the PLL's RF input C114 on its west side."""
    xa, ya = pad_xy(fps, "R213", "2")
    xb, yb = pad_xy(fps, "C114", "1")
    yj = B(fps["RJ1"].GetPosition())[1] + 0.4
    xv, yv = pad_xy(fps, "R108", "2")
    xd = xv - 0.9 - (yv - (yj - 0.8)) - 0.8 * 1.4142   # VTUNE's diagonal, 0.8 mm across to the south-west
    xr = xv - 1.5
    return [(xa, ya), (xa + 0.5, yj), (xd, yj), (xr, yj + (xr - xd)), (xr, yb), (xb, yb)]


def rail_path(fps):
    """+3.3 V RF from the post-filter L604 of the buck-boost U2 up to the top board edge, west along it above the J5
    pads, and down the strip between the VCO can and the MCU into RJ1 (VTUNE and RF_FB pass between RJ1's pads)."""
    x0, y0 = pad_xy(fps, "L604", "2")
    xj, yj = pad_xy(fps, "RJ1", "2")
    yt = EDGE + 0.45
    return [(x0, y0), (x0, yt), (xj, yt), (xj, yj)]


# the MCU's lines (BACKLOG #6): drawn as buses, 0.16 mm at 0.33 mm pitch, so that each keeps its place in the order the
# floor plan needs. The left pins (PLL lines, REF_MCU) come down the MCU's west side and run east below the bottom pins'
# lines; the bottom pins (bias DACs, sense lines, STREAM) leave at 45 degrees to the south-west, come down west of C706
# and run east above them; the VRM lines leave the right pins east, drop past R608 and between U5's pad rows and run
# east on top. All turn south east of the PLL, outermost the VRM lines; the PLL lines pass R102's pad gap and enter the
# PLL from the east (PLL_CLK over REF_MCU through RJ7); the bias and sense lines turn west under the PLL.
BUS_W, BUS_P = 0.16, 0.33
LEFT = ["MUXOUT", "PLL_LE", "PLL_DATA", "REF_MCU", "PLL_CLK"]                   # U6 pins 2-6
BOTTOM = ["VG_TRIM", "DRV_TRIM", "IDQ_SENSE", "STREAM", "VPA_SENSE", "VCELL_SENSE"]   # U6 pins 14-19


def bus(fps):
    """net -> list of (polyline, width) of the drawn buses."""
    out = collections.defaultdict(list)
    px = lambda r, n: pad_xy(fps, r, n)
    # left pins: west to lane x, down to the channel, east to the PLL's east side, south
    for k, net in enumerate(LEFT):
        x0, y0 = px("U6", str(2 + k))
        lx, cy, sx = 19.55 + BUS_P * k, 27.36 - BUS_P * k, 39.74 + BUS_P * k
        head = [(x0, y0)] + ([(23.55, y0), (23.40, y0 - 0.15)] if net == "PLL_CLK" else [])
        yh = head[-1][1]
        pts = head + [(lx, yh), (lx, cy), (sx, cy)]
        if net in ("MUXOUT", "PLL_LE", "PLL_DATA"):
            ux, uy = px("U1", {"MUXOUT": "14", "PLL_LE": "13", "PLL_DATA": "12"}[net])
            pts += [(sx, uy), (ux, uy)]
        elif net == "REF_MCU":
            rx, ry = px("R105", "2")
            pts += [(sx, ry), (rx, ry)]
        else:
            jx, jy = px("RJ7", "1")
            pts += [(sx, jy - 0.65), (jx, jy)]
            wx, wy = px("RJ7", "2")
            ux, uy = px("U1", "11")
            out["PLL_CLK_B"].append(([(wx, wy), (wx - 0.6, wy), (wx - 1.5, uy), (ux, uy)], BUS_W))
        out[net].append((pts, BUS_W))
    # bottom pins: 45 degrees south-west, down west of C706, east above the left pins' lines
    turn = {}
    for k, net in enumerate(BOTTOM):
        x0, y0 = px("U6", str(14 + k))
        dx, cy = 23.75 + BUS_P * k, 25.71 - BUS_P * k
        y1 = 16.70
        pts = [(x0, y0), (x0, y1), (dx, y1 + (x0 - dx)), (dx, cy)]
        if net == "VCELL_SENSE":
            jx, jy = px("RJ8", "1")
            pts += [(44.6, cy), (44.6, jy), (jx, jy)]
        else:
            sx = 42.8 + BUS_P * k
            yk = 44.0 + BUS_P * k
            xa = 38.9 + 0.4142 * (yk - 44.33)
            D = 6.87
            pts += [(sx, cy), (sx, yk), (xa, yk), (xa - D, yk + D)]
            turn[net] = (xa - D, yk + D)
        out[net].append((pts, BUS_W))
    # the west run under the PLL: VG_TRIM up into the gate buffer's input, the others on west
    x, y = turn["VG_TRIM"]
    g3 = px("U12", "3")
    out["VG_TRIM"].append(([(x, y), (g3[0], y), g3], BUS_W))
    x, y = turn["DRV_TRIM"]
    ta = px("PA1", "6")
    out["DRV_TRIM"].append(([(x, y), (20.27, y), (20.27, 43.13), (11.6, 43.13), (10.73, 44.0), (3.6, 44.0), (3.6, ta[1]), ta], BUS_W))
    x, y = turn["IDQ_SENSE"]
    i1 = px("U14", "1")
    xi = px("RJ11", "1")[0] + 0.78                      # through RJ11's pad gap (U14's supply over it)
    out["IDQ_SENSE"].append(([(x, y), (xi, y), (xi, i1[1] - 0.45), (i1[0], i1[1])], BUS_W))
    x, y = turn["STREAM"]
    sa, sb = px("RJ9", "1"), px("RJ9", "2")
    out["STREAM"].append(([(x, y), (sa[0] + 1.2, y), sa], BUS_W))
    u2 = px("U10", "2")
    out["STREAM_B"].append(([sb, (sb[0], 47.0), (23.0, 46.2), (23.0, u2[1]), u2], BUS_W))
    # VG_FINAL from R618 west and north round the corner into RJ4's gap, along the PA block's top, down into RJ3
    r = px("R618", "2")
    j3 = px("RJ3", "1")
    out["VG_FINAL"].append(([r, (24.0, r[1] + 0.6), (24.0, 50.87), (20.6, 50.87), (20.6, 42.8), (11.27, 42.8),
                             (10.4, 43.67), (j3[0], 43.67), j3], BUS_W))
    j3b, p5 = px("RJ3", "2"), px("PA1", "5")
    out["VG_PA"].append(([j3b, (j3b[0] + 0.8, j3b[1]), (p5[0] - 0.4, p5[1]), p5], 0.2))
    # +3.3 V from RJ1 down the corridor between U10 and RF_FB, west through RJ9 and up into the pocket south of U10
    a1 = px("RJ1", "1")
    out["+3V3_IF"].append(([a1, (a1[0] + 1.0, a1[1] + 0.9), (23.45, 36.35), (23.45, 50.45), (21.0, 50.45), (21.0, 40.6)], 0.3))
    # +5.0 V from R102 down the side of the PLL, west under it into the gate buffer's corner
    p = px("R102", "1")
    out["+5V0_VP_B"].append(([p, (42.3, p[1]), (42.3, 43.3), (38.6, 43.3), (36.9, 45.0)], 0.3))
    # the gate buffer's output under its body, between pins 5 and 4, to the feedback divider
    b1, f1 = px("U12", "1"), px("R616", "1")
    out["VG_BUF"].append(([b1, (b1[0] + 0.79, b1[1]), (b1[0] + 1.74, f1[1]), f1], BUS_W))
    # V_PA: the PA block's V_PA pad down its east side, east through RJ12's pad gap to the shunt; the shunt to U14
    a3, s2, t2 = px("PA1", "3"), px("R609", "2"), px("R610", "2")
    out["V_PA"].append(([a3, (a3[0] + 0.25, a3[1] + 0.25), (a3[0] + 0.25, s2[1] - 0.25), (a3[0] + 0.5, s2[1]), s2, t2], 0.5))
    # U14's Kelvin line from the shunt's V_PA_F end: west round R609, up through RJ12
    k3, kt, kb, s1 = px("U14", "3"), px("RJ12", "2"), px("RJ12", "1"), px("R609", "1")
    out["V_PA_FK"].append(([k3, (kt[0] + 0.45, k3[1]), kt], BUS_W))
    out["V_PA_F"].append(([kb, (kb[0], s1[1]), s1], 0.3))
    # +3.3 V VCO: the LDO's input pin 1 east of its ground pin to the decoupling C219 (inside the can)
    v1, c9 = px("U3", "1"), px("C219", "1")
    out["+3V3_VCO"].append(([v1, (14.36, v1[1]), (14.36, c9[1]), c9], 0.2))
    # the cell input: J3 down the east edge to the converter's V_CELL pins
    j3, vc = px("J3", "1"), px("U9", "12")
    out["V_CELL"].append(([j3, (51.2, j3[1] + 0.8), (51.2, 53.25), (vc[0], 53.25)], 0.8))
    # U9's enable: R607 east above R606, down through R623's pad gap and R605's pad, west into pin 14
    e2, e14 = px("R607", "2"), px("U9", "14")
    xe = px("R605", "2")[0]
    out["VRM_ENI"].append(([e2, (e2[0] + 0.3, 48.6), (xe, 48.6), (xe, e14[1]), e14], BUS_W))
    vp = px("R102", "2")
    out["VP_PLL"].append(([vp, px("C107", "1")], 0.3))
    # VRM lines: right pins east, past R608 (VRM_PG), down between U5's pad rows, east on top of the channel, south
    g0, r8 = px("U6", "29"), px("R608", "2")
    out["VRM_PG"].append(([g0, r8, (36.09, r8[1]), (36.09, 23.73), (46.40, 23.73), (46.40, 46.5)], BUS_W))
    e0, r7 = px("U6", "30"), px("R607", "1")
    out["VRM_EN"].append(([e0, (36.49, e0[1]), (36.49, 23.40), (46.73, 23.40), r7], BUS_W))
    return out


def trunks(R):
    """Drawn rails: VTUNE (vtune_path), RF_FB (rffb_path), the +3.3 V RF lane (rail_path) and the PLL's +2.8 V link
    under its body."""
    f = R.fps

    def line(net, pts, wd=W_DEFAULT):
        for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
            if abs(x1 - x2) + abs(y1 - y2) > 1e-6:
                R.track(net, x1, y1, x2, y2, wd)
    # +2.8 V SYN: pin 15 to pin 10 under the PLL's body (the pins' east side stays free for the MCU lines)
    x15, y15 = pad_xy(f, "U1", "15")
    x10, y10 = pad_xy(f, "U1", "10")
    line("+2V8_SYN", [(x15, y15), (x15 - 1.3, y15), (x15 - 1.3, y10), (x10, y10)], 0.2)
    line("VTUNE", vtune_path(f))
    line("RF_FB", rffb_path(f), 0.3)
    line("+3V3_RF", rail_path(f), 0.4)
    for net, lines in bus(f).items():
        for pts, wd in lines:
            line(net, pts, wd)


def lay_units(R):
    """The internal copper of the rigid units (units.py), laid as drawn copper (never ripped), then a check that each
    unit's internal nets are still one piece with their pads after the transform."""
    import units
    tr = units.unit_tracks()
    # prune: on the nets of parts taken out of a unit, tracks with an end on nothing (no pad of the net, no other track
    # of the net) are the stubs to the part's former pads; drop them until none is left
    nets_out = {n for p in design.PARTS if p["ref"] in units.TAKEN_OUT for n in p["nets"].values() if n and n != "GND"}
    pads = {}
    for fp in R.fps.values():
        for p in fp.Pads():
            pads.setdefault(p.GetNetname(), []).append(p)

    def touches(net, x, y, me):
        """The end (x, y) lies in a pad of the net or on the centre line of another track of the net; with the point
        on that centre line (a T-junction is snapped onto it), or None."""
        if any(p.HitTest(P(x, y)) for p in pads.get(net, [])):
            return (x, y)
        for o in tr:
            if o is me or o[1] != net:
                continue
            px_, py_, d = project(x, y, o[2], o[3], o[4], o[5])
            if d <= 0.02:
                return (px_, py_)
        return None
    while True:
        bad = [t for t in tr if t[1] in nets_out and not (touches(t[1], t[2], t[3], t) and touches(t[1], t[4], t[5], t))]
        if not bad:
            break
        tr = [t for t in tr if t not in bad]
    snapped = []
    for t in tr:
        u, net, x1, y1, x2, y2, w = t
        if net in nets_out:
            (x1, y1), (x2, y2) = touches(net, x1, y1, t), touches(net, x2, y2, t)
        snapped.append((u, net, x1, y1, x2, y2, w))
    tr = snapped
    # a T-junction (an end on the middle of another track) is split into two tracks meeting at the end: KiCad joins
    # tracks at their ends
    for t in list(tr):
        if t[1] not in nets_out:
            continue
        for ex, ey in ((t[2], t[3]), (t[4], t[5])):
            for o in list(tr):
                if o is t or o[1] != t[1] or o not in tr:
                    continue
                d0 = math.hypot(ex - o[2], ey - o[3])
                d1 = math.hypot(ex - o[4], ey - o[5])
                if d0 > 1e-3 and d1 > 1e-3 and project(ex, ey, o[2], o[3], o[4], o[5])[2] <= 1e-3:
                    tr.remove(o)
                    tr += [(o[0], o[1], o[2], o[3], ex, ey, o[6]), (o[0], o[1], ex, ey, o[4], o[5], o[6])]
                    break
    for u, net, x1, y1, x2, y2, w in tr:
        R.track(net, x1, y1, x2, y2, w)
    bad = []
    for u, nets in units.internal_nets().items():
        for net in sorted(nets):
            pads = [it for it in R.items if it.net == net and it.kind == "pad" and it.ref not in units.TAKEN_OUT]
            parts = [set().union(*[set(q.cells(0).tolist()) for q in pads
                                   if q.ref == p_.ref and jumper_group(R, p_) and jumper_group(R, p_) == jumper_group(R, q)]
                                 or [set(p_.cells(0).tolist())]) for p_ in pads]   # a jumper pad group is one lead
            parts += [set(tr[6].cells(0).tolist()) for tr in R.tracks.get(net, []) if tr[6] is not None]
            comps = []
            for c in parts:
                hit = [k for k in comps if k & c]
                for k in hit:
                    c |= k
                    comps.remove(k)
                comps.append(c)
            if len(comps) > 1:
                bad.append(f"{u}:{net}({len(comps)})")
    print("units laid:", ", ".join(f"{u} {len(n)} nets" for u, n in units.internal_nets().items()),
          "| internal nets in more than one piece:", " ".join(bad) or "none")


def fence(R, net_line, pts, w, pitch=2.5, off=None):
    """Ground vias along both sides of a polyline."""
    off = off if off is not None else w / 2 + RF_CLR + VIA_D / 2 + 0.05
    n = 0
    for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
        L = math.hypot(x2 - x1, y2 - y1)
        if L < 1e-6:
            continue
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        k = 0
        while k * pitch <= L:
            for s in (-1, 1):
                vx, vy = x1 + ux * k * pitch - uy * off * s, y1 + uy * k * pitch + ux * off * s
                if try_via(R, vx, vy):
                    n += 1
            k += 1
    return n


def try_via(R, x, y, clr=None):
    clr = CLR + MARGIN if clr is None else clr
    if not (EDGE + VIA_D / 2 < x < pl.BOARD_W - EDGE - VIA_D / 2 and EDGE + VIA_D / 2 < y < pl.BOARD_H - EDGE - VIA_D / 2):
        return False
    cells = Item("GND", "via", (x, y)).cells(clr)
    if not R.free("GND", cells, clr):
        return False
    for cells_fn, allowed in R.keep:
        if np.intersect1d(cells, cells_fn(VIA_D / 2)).size:
            return False
    # vias need a hole-to-hole distance from other vias of any net
    for it in R.items:
        if it.kind == "via" and math.hypot(it.shape[0] - x, it.shape[1] - y) < VIA_D + 0.3:
            return False
    R.via("GND", x, y)
    return True


# ------------------------------------------------------------------------------------------------------------------
def zones(R):
    b = R.b
    from gen_board import OX, OY

    def zone(layer, prio, name):
        z = pcbnew.ZONE(b)
        z.SetLayer(layer)
        z.SetNet(R.nets["GND"])
        z.SetAssignedPriority(prio)
        z.SetZoneName(name)
        ch = pcbnew.SHAPE_LINE_CHAIN()
        for x, y in ((0, 0), (pl.BOARD_W, 0), (pl.BOARD_W, pl.BOARD_H), (0, pl.BOARD_H)):
            ch.Append(P(x, y))
        ch.SetClosed(True)
        z.Outline().AddOutline(ch)
        z.SetLocalClearance(mm(0.25))
        z.SetMinThickness(mm(0.3))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.25))
        z.SetThermalReliefSpokeWidth(mm(0.3))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        b.Add(z)
        return z
    zone(pcbnew.F_Cu, 0, "GND_L1")
    zb = zone(pcbnew.B_Cu, 0, "GND_L2")
    zb.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    # no L1 pour near the tank loop (PRD 02 §3.1)
    x0, y0, x1, y1 = tank_box()
    rule_area(R, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "tank_no_pour", pour=False)


def rule_area(R, pts, name, pour=False, tracks=True, vias=True):
    z = pcbnew.ZONE(R.b)
    z.SetIsRuleArea(True)
    z.SetLayer(pcbnew.F_Cu)
    z.SetZoneName(name)
    z.SetDoNotAllowZoneFills(not pour)
    z.SetDoNotAllowTracks(not tracks)
    z.SetDoNotAllowVias(not vias)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    ch = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in pts:
        ch.Append(P(x, y))
    ch.SetClosed(True)
    z.Outline().AddOutline(ch)
    R.b.Add(z)


def can(R):
    """Shield can over the VCO, the cascode and the loop filter (PRD 02 §3.3): outline on the fab and silk layers,
    a via fence at <= 2 mm pitch along it where the board is free (gaps where lines pass under the can wall)."""
    x0, y0, x1, y1 = pl.CAN
    for layer in (pcbnew.F_SilkS, pcbnew.F_Fab):
        s = pcbnew.PCB_SHAPE(R.b, pcbnew.SHAPE_T_RECT)
        s.SetStart(P(x0, y0))
        s.SetEnd(P(x1, y1))
        s.SetLayer(layer)
        s.SetWidth(mm(0.12))
        R.b.Add(s)
    t = pcbnew.PCB_TEXT(R.b)
    t.SetText("VCO SHIELD CAN (part not selected)")
    t.SetPosition(P((x0 + x1) / 2, y0 + 0.9))
    t.SetLayer(pcbnew.F_Fab)
    t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
    R.b.Add(t)
    n = 0
    for (ax, ay), (bx, by) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        L = math.hypot(bx - ax, by - ay)
        k = int(math.ceil(L / 1.0))
        for i in range(k + 1):
            if try_via(R, ax + (bx - ax) * i / k, ay + (by - ay) * i / k):
                n += 1
    return n


def stitch(R, pitch=2.5):
    n = 0
    for j in range(int(pl.BOARD_H / pitch) + 1):
        for i in range(int(pl.BOARD_W / pitch) + 1):
            x, y = 1.0 + i * pitch + (pitch / 2 if j % 2 else 0), 1.0 + j * pitch
            if try_via(R, x, y, clr=0.6):
                n += 1
    return n


# ------------------------------------------------------------------------------------------------------------------
def penalty_map(R):
    """Extra cost inside the courtyards of the parts, so that long nets go around the clusters."""
    pen = np.zeros(NX * NY, np.uint8)
    for fp in R.fps.values():
        if fp.GetReference() == "PA1":
            continue
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        if cy.OutlineCount():
            pen[raster_polys(polyset_pts(cy))] = 10
    return pen


def run(b, nets, fps, fill=True, route=True):
    """route=False: the units' copper, the drawn lines and the ground only (the placement picture: what is left open
    are the links between the units and the loose parts)."""
    global OXY
    from gen_board import OX, OY
    OXY = (OX, OY)
    R = Router(b, nets, fps)
    R.penalty = penalty_map(R)
    # tank: no other net within 3 mm of the loop
    x0, y0, x1, y1 = tank_box()
    tank_item = Item("__tank__", "poly", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    R.keep.append((lambda r, it=tank_item: it.cells(round(r, 3)), TANK_NETS))
    # the PA block: its whole box (the field model's copper reaches every edge) is closed to the router except round
    # its interface pads (the footprint's rule area, inset 1 mm, is what DRC checks)
    bb = fps["PA1"].GetCourtyard(pcbnew.F_CrtYd).BBox()
    from gen_board import OX, OY
    bx0, by0 = pcbnew.ToMM(bb.GetLeft()) - OX, pcbnew.ToMM(bb.GetTop()) - OY
    bx1, by1 = pcbnew.ToMM(bb.GetRight()) - OX, pcbnew.ToMM(bb.GetBottom()) - OY
    pa_box = Item("__pa__", "poly", [(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)])
    pa_open = []
    for p_ in fps["PA1"].Pads():
        pb = p_.GetBoundingBox()
        l, t = pcbnew.ToMM(pb.GetLeft()) - OX - 0.45, pcbnew.ToMM(pb.GetTop()) - OY - 0.45
        r_, bt = pcbnew.ToMM(pb.GetRight()) - OX + 0.45, pcbnew.ToMM(pb.GetBottom()) - OY + 0.45
        pa_open.append([(l, t), (r_, t), (r_, bt), (l, bt)])
    pa_open = raster_polys(pa_open)
    R.keep.append((lambda r, it=pa_box: np.setdiff1d(it.cells(round(r, 3)), pa_open), set()))
    for ref, allowed in UNDER_BODY.items():   # the area inside the pad rows of the ICs
        fp = fps[ref]
        cx, cy = B(fp.GetPosition())
        pads = [p for p in fp.Pads() if p.IsOnLayer(pcbnew.F_Cu)]
        hx = hy = 1e9
        ex = ey = 0.0
        for p in pads:
            bb = p.GetBoundingBox()
            l, t = pcbnew.ToMM(bb.GetLeft()) - OXY[0] - cx, pcbnew.ToMM(bb.GetTop()) - OXY[1] - cy
            r, bt = pcbnew.ToMM(bb.GetRight()) - OXY[0] - cx, pcbnew.ToMM(bb.GetBottom()) - OXY[1] - cy
            if r < 0 and abs(t + bt) / 2 < abs(l + r) / 2 or l > 0 and abs(t + bt) / 2 < abs(l + r) / 2:
                hx = min(hx, -r if r < 0 else l)
                ey = max(ey, abs(t), abs(bt))
            else:
                hy = min(hy, -bt if bt < 0 else t)
                ex = max(ex, abs(l), abs(r))
        hx = hx if hx < 1e8 else ex
        hy = hy if hy < 1e8 else ey
        box = [(cx - hx + 0.05, cy - hy + 0.05), (cx + hx - 0.05, cy - hy + 0.05), (cx + hx - 0.05, cy + hy - 0.05),
               (cx - hx + 0.05, cy + hy - 0.05)]
        it = Item("__body__", "poly", box)
        R.keep.append((lambda r, it=it: it.cells(round(r, 3)), set(allowed)))
    # the VCO can's wall: only the can's supply crosses it (the LO line and VTUNE are drawn); the strip between the
    # can's east wall and the +3.3 V lane is VTUNE's
    x0, y0, x1, y1 = pl.CAN
    for pts in ([(x0 - 0.15, y0 - 0.15), (x1 + 0.15, y0 - 0.15), (x1 + 0.15, y0 + 0.15), (x0 - 0.15, y0 + 0.15)],
                [(x1 - 0.15, y0), (x1 + 0.15, y0), (x1 + 0.15, y1), (x1 - 0.15, y1)],
                [(x0 - 0.15, y1 - 0.15), (x1 + 0.15, y1 - 0.15), (x1 + 0.15, y1 + 0.15), (x0 - 0.15, y1 + 0.15)],
                [(x0 - 0.15, y0), (x0 + 0.15, y0), (x0 + 0.15, y1), (x0 - 0.15, y1)]):
        it = Item("__can__", "poly", pts)
        R.keep.append((lambda r, it=it: it.cells(round(r, 3)), {"GND", "+3V3_VCO"}))
    xl = pad_xy(fps, "RJ1", "2")[0]
    it = Item("__strip__", "poly", [(x1, 0.0), (xl, 0.0), (xl, y1), (x1, y1)])
    R.keep.append((lambda r, it=it: it.cells(round(r, 3)), {"GND"}))
    # the +3.3 V lane along the top edge above the J5 pads
    xr = pad_xy(fps, "L604", "2")[0]
    it = Item("__lane__", "poly", [(xl, 0.0), (xr, 0.0), (xr, 1.25), (xl, 1.25)])
    R.keep.append((lambda r, it=it: it.cells(round(r, 3)), {"GND"}))
    for ref, allowed in BRIDGES.items():      # the gap between the bridge's pads is for its crossing nets only
        pa, pb = [B(p.GetPosition()) for p in fps[ref].Pads()]
        ps = [pcbnew.ToMM(min(p.GetSize(pcbnew.F_Cu).x, p.GetSize(pcbnew.F_Cu).y)) for p in fps[ref].Pads()]
        half = 0.7 if ref == "C218" else 0.7
        xs = sorted((pa[0], pb[0]))
        ys = sorted((pa[1], pb[1]))
        if abs(pa[0] - pb[0]) < 1e-6:     # vertical part: gap between the pads in y
            box = [(pa[0] - half, ys[0]), (pa[0] + half, ys[0]), (pa[0] + half, ys[1]), (pa[0] - half, ys[1])]
        else:
            box = [(xs[0], pa[1] - half), (xs[1], pa[1] - half), (xs[1], pa[1] + half), (xs[0], pa[1] + half)]
        it = Item("__bridge__", "poly", box)
        R.keep.append((lambda r, it=it: it.cells(round(r, 3)), set(allowed)))
    # the gap between each converter and its inductor is for the switch nodes only
    for ic, ind, allowed in (("U2", "L603", {"BUCK_L1", "BUCK_L2", "GND"}), ("U9", "L601", {"VRM_L1", "VRM_L2", "GND"})):
        ps = [B(p_.GetPosition()) for p_ in fps[ic].Pads() if p_.GetNumber() in ("9", "11")]
        ps += [B(p_.GetPosition()) for p_ in fps[ind].Pads()]
        x0, x1 = min(p_[0] for p_ in ps), max(p_[0] for p_ in ps)
        y0, y1 = min(p_[1] for p_ in ps), max(p_[1] for p_ in ps)
        it = Item("__gap__", "poly", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
        R.keep.append((lambda r, it=it: it.cells(round(r, 3)), set(allowed)))
    lay_units(R)
    trunks(R)
    lines = rf_lines(R)
    nf = 0
    for net, pts, w in lines:
        if w == W50:
            nf += fence(R, net, pts, w)
    gnd_vias(R)
    # signal nets: local ones (span < 6 mm) first, then the rest by span; ground is the plane
    allnets = design.nets()
    order = []
    for net, pins in allnets.items():
        if net == "GND" or net in R.rf_nets:
            continue
        pos = [pad_xy(fps, r, n) for r, n in pins if any(p.GetNumber() == n for p in fps[r].Pads())]
        span = max(math.hypot(a[0] - c[0], a[1] - c[1]) for a in pos for c in pos) if len(pos) > 1 else 0
        order.append((span, net))
    order.sort()
    rails = ["+3V3_RF", "+3V3_IF", "+3V3_VCO", "+5V0_VP", "V_CELL", "V_PA_RAW", "V_PA_F", "V_PA", "+2V8_DIG", "+2V8_SYN", "+2V8_VCO"]
    seq = [n for sp, n in order if sp < 4.0 and n not in rails] + \
          [n for sp, n in order if sp >= 4.0 and n not in rails] + [n for n in rails if n in allnets]
    if route:
        route_all(R, seq)
    nc = can(R)
    ns = stitch(R)
    zones(R)
    print(f"via fences {nf}, can fence {nc}, stitching {ns}")
    if R.failed:
        print(f"UNROUTED ({len(R.failed)}):")
        for net, pads in R.failed:
            print("  ", net, pads)
        diagnose(R)
    if fill:
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    return R
