"""Figures of the board for README.md, read from tx915_frontend.kicad_pcb: outline and area, the area each stage takes
(bounding box of its parts' courtyards, and the sum of the courtyards), the PA keep-out, the zero-ohm jumpers and
the parts whose pad gaps other nets cross, the ground vias and the copper on L2. Run with the system python3."""
import collections
import os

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


if __name__ == "__main__":
    main()
    open_by_stage()
