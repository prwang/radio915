"""Figures of the board for README.md, read from tx915_frontend.kicad_pcb: outline and area, the area each stage takes
(bounding box of its parts' courtyards, and the sum of the courtyards), the PA keep-out, the zero-ohm jumpers and
the parts whose pad gaps other nets cross, the ground vias and the copper on L2. Run with the system python3."""
import collections
import os
import sys

import pcbnew

import design

HERE = os.path.dirname(os.path.abspath(__file__))
OX = OY = 40.0


def mm(v):
    return pcbnew.ToMM(v)


def main():
    b = pcbnew.LoadBoard(os.path.join(HERE, "tx915_frontend.kicad_pcb"))
    bb = b.GetBoardEdgesBoundingBox()
    w, h = mm(bb.GetWidth()), mm(bb.GetHeight())
    print(f"board {w:.1f} x {h:.1f} mm = {w * h:.0f} mm2")
    stage = {p["ref"]: p["stage"] for p in design.PARTS}
    boxes = collections.defaultdict(lambda: [1e9, 1e9, -1e9, -1e9, 0.0, 0])
    for fp in b.GetFootprints():
        st = stage.get(fp.GetReference(), "?")
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        if not cy.OutlineCount():
            continue
        r = cy.BBox()
        x0, y0, x1, y1 = mm(r.GetLeft()) - OX, mm(r.GetTop()) - OY, mm(r.GetRight()) - OX, mm(r.GetBottom()) - OY
        B = boxes[st]
        B[0], B[1], B[2], B[3] = min(B[0], x0), min(B[1], y0), max(B[2], x1), max(B[3], y1)
        B[4] += cy.Area() / 1e12
        B[5] += 1
    print("stage | parts | bounding box (x0, y0)-(x1, y1) mm | box area mm2 | courtyard sum mm2")
    for st in sorted(boxes):
        x0, y0, x1, y1, a, n = boxes[st]
        print(f"{st} | {n} | ({x0:.1f}, {y0:.1f})-({x1:.1f}, {y1:.1f}) | {(x1 - x0) * (y1 - y0):.0f} | {a:.0f}")
    tracks = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"]
    vias = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
    print("tracks on L2 (B.Cu):", sum(1 for t in tracks if t.GetLayer() == pcbnew.B_Cu))
    print("vias:", len(vias), "of which not ground:", sum(1 for v in vias if v.GetNetname() != "GND"),
          f"(drill {mm(vias[0].GetDrill()):.2f} mm, pad {mm(vias[0].GetWidth(pcbnew.F_Cu)):.2f} mm)" if vias else "")
    zones = [z for z in b.Zones() if not z.GetIsRuleArea()]
    for z in zones:
        print(f"zone {z.GetNetname()} on {b.GetLayerName(z.GetLayer())}: filled area {z.GetFilledArea() / 1e12:.0f} mm2")
    # parts whose pad gap another net crosses
    for fp in b.GetFootprints():
        pads = list(fp.Pads())
        if len(pads) != 2 and fp.GetReference() != "MX1":
            continue
        own = {p.GetNetname() for p in pads}
        a, c = pads[0].GetPosition(), pads[-1].GetPosition()
        crossing = set()
        for t in tracks:
            if t.GetNetname() in own:
                continue
            if fp.GetReference() == "MX1":
                hit = fp.GetCourtyard(pcbnew.F_CrtYd).BBox().Intersects(t.GetBoundingBox())
            else:
                seg = pcbnew.SEG(a, c)
                hit = seg.Distance(pcbnew.SEG(t.GetStart(), t.GetEnd())) < mm(0) + 1
            if hit:
                crossing.add(t.GetNetname())
        if crossing:
            print(f"crossing: {fp.GetReference()} ({fp.GetValue()}, {fp.GetFPID().GetLibItemName()}) carries "
                  f"{'/'.join(sorted(own))} over {', '.join(sorted(crossing))}")


def open_by_stage():
    """The DRC's unconnected items (build/drc.json), by the stages of the two parts they join."""
    import json
    import re
    path = os.path.join(HERE, "build", "drc.json")
    if not os.path.exists(path):
        return
    stage = {p["ref"]: p["stage"][:2] for p in design.PARTS}
    d = json.load(open(path))
    pairs = collections.defaultdict(list)
    for v in d.get("unconnected_items", []):
        refs = []
        for it in v["items"]:
            m = re.search(r"of (\S+) on", it["description"])
            refs.append(m.group(1) if m else "track")
        net = re.search(r"\[([^\]]+)\]", v["items"][0]["description"]).group(1)
        st = sorted({stage.get(r, "tr") for r in refs})
        pairs["within " + st[0] if len(st) == 1 else "between " + "/".join(st)].append(f"{net} {'-'.join(refs)}")
    n_in = sum(len(v) for k, v in pairs.items() if k.startswith("within"))
    print(f"open connections: {sum(len(v) for v in pairs.values())}, within one stage {n_in}")
    for k in sorted(pairs):
        print(f"  {k} ({len(pairs[k])}): " + "; ".join(pairs[k]))


def open_clusters():
    """The gate: per net, the copper clusters holding pads of each stage. A stage whose pads on one net lie in k
    clusters has k - 1 open connections inside the stage, whatever pads the DRC's ratsnest happens to pair.
    Pads of a jumper pad group (one lead inside the package) count as joined."""
    b = pcbnew.LoadBoard(os.path.join(HERE, "tx915_frontend.kicad_pcb"))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.BuildConnectivity()
    c = b.GetConnectivity()
    stage = {p["ref"]: p["stage"][:2] for p in design.PARTS}
    jumper = {"SOT-343_SAV541": ("2", "4")}
    pads = [p for fp in b.GetFootprints() for p in fp.Pads() if p.GetNetCode() > 0
            and not p.GetNetname().startswith("unconnected-")]
    key = lambda it: it.m_Uuid.AsString()
    parent = {}

    def find(a):
        while parent.setdefault(a, a) != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    seen = set()
    for p in pads:                                  # flood the copper from every pad
        if key(p) in seen:
            continue
        stack = [p]
        seen.add(key(p))
        while stack:
            it = stack.pop()
            for o in c.GetConnectedItems(it):
                if o.GetNetCode() != p.GetNetCode():
                    continue
                parent[find(key(o))] = find(key(p))
                if key(o) not in seen:
                    seen.add(key(o))
                    stack.append(o)
    for fp in b.GetFootprints():
        g = jumper.get(str(fp.GetFPID().GetLibItemName()))
        if g:
            ps = [p for p in fp.Pads() if p.GetNumber() in g]
            parent[find(key(ps[0]))] = find(key(ps[1]))
    within = collections.defaultdict(list)
    between = collections.Counter()
    nets = collections.defaultdict(list)
    for p in pads:
        nets[p.GetNetname()].append(p)
    for net, ps in sorted(nets.items()):
        cl = collections.defaultdict(list)
        for p in ps:
            cl[find(key(p))].append(p)
        if len(cl) < 2:
            continue
        stages = collections.defaultdict(set)
        for k, members in cl.items():
            for p in members:
                stages[stage.get(p.GetParentFootprint().GetReference(), "??")].add(k)
        for st, ks in sorted(stages.items()):
            if len(ks) > 1:
                groups = [",".join(sorted({f"{p.GetParentFootprint().GetReference()}.{p.GetNumber()}" for p in cl[k]
                                           if stage.get(p.GetParentFootprint().GetReference()) == st})) for k in ks]
                within[st].append(f"{net} [{' | '.join(groups)}]")
        between[net] = len(cl) - 1
    n_in = sum(len(v) for v in within.values())
    n_in_c = sum(int(x.count(" | ")) for v in within.values() for x in v)
    print(f"clusters: {sum(between.values())} open connections on {len(between)} nets; "
          f"within one stage {n_in_c} (on {n_in} net/stage pairs)")
    for st in sorted(within):
        print(f"  within {st}: " + "; ".join(within[st]))


def converter_distance():
    """PRD 06 §5 / PRD 01 §3: no fixed distance; each TPS63070 converter is turned so that its switching side (the
    inductor and the SW nodes) faces away from the VCO can and the PLL, and only its filtered output runs toward them.
    Reported: the distance of each converter's inductor and of the IC (courtyard boxes) to the can outline and to the
    nearest PLL part (stage 01), and on which side of the IC the inductor sits."""
    import placement as pl
    b = pcbnew.LoadBoard(os.path.join(HERE, "tx915_frontend.kicad_pcb"))
    fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
    ox, oy = mm(b.GetBoardEdgesBoundingBox().GetX()), mm(b.GetBoardEdgesBoundingBox().GetY())

    def box(ref):
        r = fps[ref].GetCourtyard(pcbnew.F_CrtYd).BBox()
        return (mm(r.GetLeft()) - ox, mm(r.GetTop()) - oy, mm(r.GetRight()) - ox, mm(r.GetBottom()) - oy)

    def gap(a, c):
        dx = max(c[0] - a[2], a[0] - c[2], 0.0)
        dy = max(c[1] - a[3], a[1] - c[3], 0.0)
        return (dx * dx + dy * dy) ** 0.5
    pll = [p["ref"] for p in design.PARTS if p["stage"].startswith("01") and p["ref"] in fps]
    for ic, ind in (("U2", "L603"), ("U9", "L601")):
        bi, bl = box(ic), box(ind)
        dx, dy = (bl[0] + bl[2] - bi[0] - bi[2]) / 2, (bl[1] + bl[3] - bi[1] - bi[3]) / 2
        side = ("east" if dx > 0 else "west") if abs(dx) > abs(dy) else ("south" if dy > 0 else "north")
        print(f"converter {ic}: inductor {ind} on the {side} side of the IC; {ind} {gap(bl, pl.CAN):.1f} mm from the "
              f"VCO can, {min(gap(bl, box(q)) for q in pll):.1f} mm from the PLL; {ic} {gap(bi, pl.CAN):.1f} / "
              f"{min(gap(bi, box(q)) for q in pll):.1f} mm")


def detours(path=None):
    """Nets whose copper is longer than about twice the shortest pad-to-pad tree (BACKLOG #6: a long detour is a net that
    went round something in its way). Route length: the net's track length on L1; straight: the Euclidean minimum spanning
    tree over its pads. Ground is left out (vias to L2), and so are nets whose tree is under 2 mm."""
    import math
    b = pcbnew.LoadBoard(path or os.path.join(HERE, "tx915_frontend.kicad_pcb"))
    length = collections.Counter()
    for t in b.GetTracks():
        if t.GetClass() == "PCB_TRACK":
            length[t.GetNetname()] += mm(t.GetLength())
    pads = collections.defaultdict(list)
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() and not p.GetNetname().startswith("unconnected"):
                c = p.GetPosition()
                pads[p.GetNetname()].append((mm(c.x), mm(c.y)))
    rows = []
    for net, pts in pads.items():
        if net == "GND" or len(pts) < 2:
            continue
        inside, rest, tree = [pts[0]], pts[1:], 0.0       # Prim
        while rest:
            d, j = min((math.dist(a, c), j) for j, c in enumerate(rest) for a in inside)
            tree += d
            inside.append(rest.pop(j))
        if tree >= 2.0 and length[net] > 2.0 * tree:
            rows.append((length[net] / tree, net, length[net], tree))
    print("detours over 2x (net | copper mm | pad tree mm | ratio):")
    for r, net, l, t in sorted(rows, reverse=True):
        print(f"  {net} | {l:.1f} | {t:.1f} | {r:.2f}")


def track_ends():
    """Stubs ("net antennae"): track ends that touch no pad, via, other track or copper polygon (the PA unit) of their net. KiCad's track_dangling
    covers these; this count also checks it independently. Second figure: track ends that stop within 0.1 mm of a pad edge
    instead of running into the pad (connected copper, not a stub; DRC does not flag this class)."""
    import math
    b = pcbnew.LoadBoard(os.path.join(HERE, "tx915_frontend.kicad_pcb"))
    tr = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"]
    vias = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
    pads = [p for f in b.GetFootprints() for p in f.Pads()]
    polys = [d for d in b.GetDrawings() if d.GetClass() == "PCB_SHAPE" and d.GetLayer() == pcbnew.F_Cu]   # the PA unit's copper
    free = rim = 0
    for t in tr:
        for e in (t.GetStart(), t.GetEnd()):
            n = t.GetNetCode()
            acc = t.GetWidth() // 2                  # the end's own copper reaches half a width beyond the point
            hit = [p for p in pads if p.GetNetCode() == n and p.HitTest(e)]
            touch = hit or any(p.GetNetCode() == n and p.HitTest(e, acc) for p in pads)
            if touch and not hit:
                continue
            if hit:
                p = hit[0]
                c, sz, a = p.GetPosition(), p.GetSize(pcbnew.F_Cu), p.GetOrientation().AsRadians()
                dx, dy = e.x - c.x, e.y - c.y
                lx, ly = abs(dx * math.cos(a) + dy * math.sin(a)), abs(-dx * math.sin(a) + dy * math.cos(a))
                if lx > sz.x / 2 - 0.1e6 or ly > sz.y / 2 - 0.1e6:   # within 0.1 mm of the pad edge
                    rim += 1
                continue
            if any(v.GetNetCode() == n and v.HitTest(e, acc) for v in vias):
                continue
            if any(o is not t and o.GetNetCode() == n and o.HitTest(e, acc) for o in tr):
                continue
            if any(d.GetNetCode() == n and d.GetPolyShape().Collide(e, acc) for d in polys):
                continue
            free += 1
    print(f"track ends touching nothing: {free}; track ends within 0.1 mm of a pad edge: {rim}")


if __name__ == "__main__":
    main()
    track_ends()
    converter_distance()
    open_by_stage()
    open_clusters()
    detours(sys.argv[1] if len(sys.argv) > 1 else None)
