"""Builds the board tx915_frontend.kicad_pcb from design.py (parts, nets) and placement.py with KiCad's pcbnew module:
outline, footprints with their nets, the hand-drawn 50 ohm lines, ground vias, routing of every other net on L1
(router.py), the L2 ground plane and the L1 ground pour, and the via fences. Run with the system python3 after
gen_footprints.py and gen_schematic.py (build.sh runs all of it)."""
import math
import os
import sys

sys.path.append("/usr/lib/python3/dist-packages")      # pcbnew under the venv python (build.sh)
import pcbnew

import design
import placement as pl

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = "tx915_frontend"
PCB = os.path.join(HERE, PROJ + ".kicad_pcb")
OX, OY = 40.0, 40.0                     # position of the board's top-left corner on the page, mm
VIA_D, VIA_DRILL = 0.6, 0.3             # PRD 00 §2
STDLIB = "/usr/share/kicad/footprints"


def mm(v):
    return pcbnew.FromMM(v)


def P(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def to_board(v):
    return (pcbnew.ToMM(v.x) - OX, pcbnew.ToMM(v.y) - OY)


def new_board():
    b = pcbnew.BOARD()
    pcbnew.SaveBoard(PCB, b)
    # the project file (net classes, rules) is written by gen_schematic.py; loading the board attaches it
    import gen_schematic
    gen_schematic.project()
    b = pcbnew.LoadBoard(PCB)
    ds = b.GetDesignSettings()
    ds.SetBoardThickness(mm(0.762 + 2 * 0.035))
    b.SetCopperLayerCount(2)
    return b


def outline(b):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_RECT)
    s.SetStart(P(0, 0))
    s.SetEnd(P(pl.BOARD_W, pl.BOARD_H))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(mm(0.1))
    b.Add(s)


def sym_uuid(ref):
    import gen_schematic
    return gen_schematic.uid("sym", ref)


def place_parts(b):
    nets = {}
    for name in sorted(design.nets()):
        ni = pcbnew.NETINFO_ITEM(b, name)
        b.Add(ni)
        nets[name] = ni
    fps = {}
    for p in design.PARTS:
        if p["ref"] in design.PA_REFS:            # the PA block's parts come with its unit (place_pa)
            continue
        lib, name = p["fp"].split(":")
        path = os.path.join(HERE, "tx915.pretty") if lib == "tx915" else os.path.join(STDLIB, lib + ".pretty")
        fp = pcbnew.FootprintLoad(path, name)
        if fp is None:
            sys.exit(f"footprint {p['fp']} not found")
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(p["ref"])
        fp.SetValue(p["value"])
        fp.Value().SetVisible(False)
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.6), mm(0.6)))
        fp.Reference().SetTextThickness(mm(0.1))
        fp.SetPath(pcbnew.KIID_PATH("/" + sym_uuid(p["ref"])))
        for k, v in (("Description", p["note"]), ("MPN", p["mpn"]), ("PRD_ref", p["prd"]), ("Stage", p["stage"])):
            fp.SetField(k, v)
            fp.GetField(k).SetVisible(False)
        if p["dnp"]:
            fp.SetDNP(True)
        x, y, rot = pl.PLACE[p["ref"]]
        b.Add(fp)
        fp.SetPosition(P(x, y))
        fp.SetOrientationDegrees(rot)
        pin_names = {str(num): name for num, name, _ in (design.SYMS[p["sym"]]["pins"] or [])}
        for pad in fp.Pads():
            num = pad.GetNumber()
            n = p["nets"].get(num)
            if n:
                pad.SetNet(nets[n])
            elif num in p["nets"] and num in pin_names:
                # a pin with a no-connect flag: the net name eeschema gives it, so that the parity check matches
                nc = f"unconnected-({p['ref']}-{pin_names[num]}-Pad{num})"
                if nc not in nets:
                    nets[nc] = pcbnew.NETINFO_ITEM(b, nc)
                    b.Add(nets[nc])
                pad.SetNet(nets[nc])
        fps[p["ref"]] = fp
    return nets, fps


def overlaps(fps):
    """Pairs of footprints whose courtyards overlap (bounding boxes of the courtyard polygons)."""
    boxes = []
    for ref, fp in fps.items():
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        if cy.OutlineCount():
            bb = cy.BBox()
            boxes.append((ref, pcbnew.ToMM(bb.GetLeft()) - OX, pcbnew.ToMM(bb.GetTop()) - OY,
                          pcbnew.ToMM(bb.GetRight()) - OX, pcbnew.ToMM(bb.GetBottom()) - OY))
    out = []
    for i, a in enumerate(boxes):
        for c in boxes[i + 1:]:
            if a[1] < c[3] and c[1] < a[3] and a[2] < c[4] and c[2] < a[4] and collide(fps[a[0]], fps[c[0]]):
                out.append((a[0], c[0]))
        if a[1] < 0 or a[2] < 0 or a[3] > pl.BOARD_W or a[4] > pl.BOARD_H:
            out.append((a[0], "EDGE"))
    return out


FIXED = {"MX1", "FL1", "FL2", "PA", "L1", "U1", "U6", "U9", "J3", "Q1", "Q2", "Q3", "Q4"}


def collide(fa, fb):
    """True if the two footprints' courtyard polygons overlap (not only their bounding boxes: the LQFP's courtyard is
    stepped at its corners)."""
    a = pcbnew.SHAPE_POLY_SET(fa.GetCourtyard(pcbnew.F_CrtYd))
    a.BooleanIntersection(fb.GetCourtyard(pcbnew.F_CrtYd))
    return a.Area() > 1e-4 * 1e12


def legalise(fps, gap=0.05, rounds=400):
    """Push apart the parts whose courtyards overlap, along the axis of the smaller
    overlap, until no courtyard overlaps; the parts in FIXED stay where placement.py puts them."""
    small = set(fps) - FIXED

    def box(fp):
        bb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
        return (pcbnew.ToMM(bb.GetLeft()) - OX, pcbnew.ToMM(bb.GetTop()) - OY,
                pcbnew.ToMM(bb.GetRight()) - OX, pcbnew.ToMM(bb.GetBottom()) - OY)
    for _ in range(rounds):
        moved = False
        refs = list(fps)
        for i, a in enumerate(refs):
            for c in refs[i + 1:]:
                if a not in small and c not in small:
                    continue
                A, C = box(fps[a]), box(fps[c])
                ox = min(A[2], C[2]) - max(A[0], C[0])
                oy = min(A[3], C[3]) - max(A[1], C[1])
                if ox <= 0 or oy <= 0 or not collide(fps[a], fps[c]):
                    continue
                mv = c if c in small else a
                st = A if mv == c else C
                M = C if mv == c else A
                if ox < oy:
                    dx = (ox + gap) * (1 if (M[0] + M[2]) >= (st[0] + st[2]) else -1)
                    dy = 0.0
                else:
                    dx = 0.0
                    dy = (oy + gap) * (1 if (M[1] + M[3]) >= (st[1] + st[3]) else -1)
                if a in small and c in small:
                    dx, dy = dx / 2 + (gap / 2 if dx else 0) * (1 if dx > 0 else -1), dy / 2 + (gap / 2 if dy else 0) * (1 if dy > 0 else -1)
                    other = a if mv == c else c
                    fps[other].Move(pcbnew.VECTOR2I(mm(-dx), mm(-dy)))
                fps[mv].Move(pcbnew.VECTOR2I(mm(dx), mm(dy)))
                moved = True
        if not moved:
            return


# --- the PA block: the rigid unit units/pa_block.kicad_pcb (BACKLOG #28), placed whole with pa_unit.place() at PA_C,
# rotation 270 (unit x -> board +y, unit y -> board -x). PA_IF: where each external net's feed of the unit's copper meets the
# box edge, on the board: net -> (pad number, edge point, outward normal, feed width).
PA_ROT = 270
PA_PAD = {"SAW_OUT": "1", "V_PA": "3", "+3V3_PA": "4", "VG_PA": "5", "DRV_TRIM": "6"}
PA_IF_OUT = 0.3                       # the router's target for a feed: a square as wide as the feed this far outside the box edge


def pa_to_board(x, y):
    """Unit frame [mm] -> board [mm] for the unit at PA_C, rotation 270."""
    return pl.PA_C[0] - y, pl.PA_C[1] + x


def pa_interfaces():
    hx = design.PA_UNIT["box_mm"][1][0]
    out = {}
    for net, num in PA_PAD.items():
        d = design.PA_UNIT["interfaces"][net]
        x, y = d["at"]
        n = (1, 0) if abs(x - hx) < 1e-3 else (-1, 0) if abs(x + abs(design.PA_UNIT["box_mm"][0][0])) < 1e-3 else \
            (0, 1) if y > 0 else (0, -1)
        out[net] = (num, pa_to_board(x, y), (-n[1], n[0]), d["width_mm"])
    return out


PA_IF = pa_interfaces()


def place_pa(b):
    """The unit on the board (no edits inside it), and a frame footprint that is not on the board: the unit's box as its
    courtyard (for the courtyard checks and the router's keep-out) and a target pad outside each feed's end."""
    import pa_unit
    n = pa_unit.place(b, (OX + pl.PA_C[0], OY + pl.PA_C[1]), PA_ROT)
    parts = {p["ref"]: p for p in design.PARTS}
    for fp in b.GetFootprints():             # the schematic link and fields (no geometry touched)
        p = parts.get(fp.GetReference())
        if p is None or p["ref"] not in design.PA_REFS:
            continue
        fp.SetPath(pcbnew.KIID_PATH("/" + sym_uuid(p["ref"])))
        for k, v in (("Description", p["note"]), ("MPN", p["mpn"]), ("PRD_ref", p["prd"]), ("Stage", p["stage"])):
            fp.SetField(k, v)
            fp.GetField(k).SetVisible(False)
    (ux0, uy0), (ux1, uy1) = design.PA_UNIT["box_mm"]
    xs, ys = zip(*(pa_to_board(x, y) for x, y in ((ux0, uy0), (ux1, uy1))))
    f = pcbnew.FOOTPRINT(b)
    f.SetReference("PA")
    f.SetPosition(P(*pl.PA_C))
    r = pcbnew.PCB_SHAPE(f, pcbnew.SHAPE_T_RECT)
    r.SetStart(P(min(xs), min(ys)))
    r.SetEnd(P(max(xs), max(ys)))
    r.SetLayer(pcbnew.F_CrtYd)
    r.SetWidth(mm(0.05))
    f.Add(r)
    nets = b.GetNetsByName()
    for net, (num, (x, y), (nx, ny), w) in PA_IF.items():
        pd = pcbnew.PAD(f)
        pd.SetNumber(num)
        pd.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        pd.SetShape(pcbnew.PAD_SHAPE_RECT)
        pd.SetSize(pcbnew.VECTOR2I(mm(w), mm(w)))
        ls = pcbnew.LSET()
        ls.AddLayer(pcbnew.F_Cu)
        pd.SetLayerSet(ls)
        pd.SetPosition(P(x + nx * PA_IF_OUT, y + ny * PA_IF_OUT))
        pd.SetNet(nets[net])
        f.Add(pd)
    f.BuildCourtyardCaches()
    # no ground pour inside the box: L1 there is the field model's copper only
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowTracks(False)
    z.SetDoNotAllowVias(False)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    z.SetLayer(pcbnew.F_Cu)
    z.SetZoneName("PA_block_model_copper_only")
    ol = z.Outline()
    ol.NewOutline()
    for X, Y in ((min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))):
        ol.Append(mm(OX + X), mm(OY + Y))
    b.Add(z)
    return f, n


def build(stage="all"):
    missing = [p["ref"] for p in design.PARTS if p["ref"] not in pl.PLACE and p["ref"] not in design.PA_REFS]
    if missing:
        sys.exit(f"no placement for {missing}")
    b = new_board()
    outline(b)
    nets, fps = place_parts(b)
    fps["PA"], n_pa = place_pa(b)
    print(f"PA unit placed: {n_pa} items at {pl.PA_C}, rotation {PA_ROT}")
    before = {r: fp.GetPosition() for r, fp in fps.items()}
    legalise(fps)
    moved = {r: (round(pcbnew.ToMM(fp.GetPosition().x) - OX, 2), round(pcbnew.ToMM(fp.GetPosition().y) - OY, 2))
             for r, fp in fps.items() if fp.GetPosition() != before[r]}
    if moved:                                  # the placement is frozen: courtyard overlaps are fixed in placement.py
        sys.exit("courtyards overlap; legal positions: " + ", ".join(f"{r} {xy}" for r, xy in sorted(moved.items())))
    ov = overlaps(fps)
    if ov:
        print("courtyard overlaps:", " ".join(f"{a}/{c}" for a, c in ov))
    if stage != "place":
        import routing
        routing.run(b, nets, fps, fill=(stage != "nofill"), route=(stage != "units"))
    pcbnew.SaveBoard(PCB, b)
    print("board written:", PCB)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "all")
