"""Footprints of the project library tx915.pretty, for the parts that have none in KiCad's standard library.
Run with ~/opt/ngsolve-venv/bin/python (it imports the VCO tank geometry from src/prototypes, which needs scipy and jax).

Sources of the land patterns:
- VCO_TANK_LOOP: printed loop L1 of PRD 02, from src/prototypes/results/vco_tank.json (side, trace width) and
  meander_inductor.loop_pts with vco_tank.T_GAP (terminal gap). Net tie: the loop is copper of the footprint between its
  two pads (hot end, ground end).
- MiniCircuits_DZ885: Mini-Circuits case style DZ885-2 of the MCA1-24LH+ (datasheet M151777 rev. B, the sheet headed
  MCA1T-24LH+ "non-catalog" with MCA1-24LH+ in its footer): pads M = 0.76 mm x K = 2.44 mm, pitch F = 1.27 mm, outer
  pad extent L = 8.15 mm, body A x B = 8.89 x 7.11 mm; suggested layout PL-288.
- RFM_SM2016-4: RFM case SM2016-4 of the SF2098H (2.0 x 1.6 mm, terminals 1 input, 3 output, 2 and 4 ground; pin 1 at
  the dot). Pad figure of the datasheet: outer extent 2.2 x 1.8 mm, pads 0.8 x 0.6 mm (the figure's labels are 2.2, 0.6,
  0.8 and 1.8; their assignment was read from the figure's proportions and is to be confirmed against RFMi's drawing).
- TI_RNM0015A_VQFN-HR-15: TPS63070 package RNM0015A, land pattern example of TI SLVSC58B (page 40, 4222000/B),
  pad positions read from the drawing at scale (0.5 mm pitch rows, the U-shaped VIN 12/13 and VOUT 7/8 pads,
  the PGND bar 10 of 1.7 mm and the L1/L2 bars 11/9 of 1.35 mm).
- PA_C0402, PA_R0402, EPC2038_45, GRF2013_DFN6: copies of the PA block unit's footprints (pa_unit_footprints).
- PADS_CELL_2x3mm, PADS_1x11_P1.27mm: wire pads (no part).
- SOT-343_SAV541: KiCad's SOT-343_SC-70-4 with pads 2 and 4 (both source leads of the SAV-541+) declared a jumper pad
  group: one lead inside the package, so the board needs no track between them (to be confirmed on the
  Mini-Circuits outline drawing).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "prototypes"))
import meander_inductor as mi  # noqa: E402
import vco_tank  # noqa: E402

OUT = os.path.join(HERE, "tx915.pretty")


def fmt(v):
    return f"{v:.4f}".rstrip("0").rstrip(".")


class FPW:
    def __init__(self, name, descr, attr="smd"):
        self.name, self.items = name, []
        self.head = [f'(footprint "{name}"', '\t(version 20241229)', '\t(generator "tx915_gen_footprints")',
                     '\t(layer "F.Cu")', f'\t(descr "{descr}")']
        self.attr = attr
        self.extra = []

    def text(self, kind, val, x, y, layer, size=0.8, hide=False):
        h = " (hide yes)" if hide else ""
        self.items.append(f'\t(property "{kind}" "{val}" (at {fmt(x)} {fmt(y)} 0) (layer "{layer}"){h} '
                          f'(effects (font (size {size} {size}) (thickness {fmt(size * 0.15)}))))')

    def line(self, x1, y1, x2, y2, layer, w=0.1):
        self.items.append(f'\t(fp_line (start {fmt(x1)} {fmt(y1)}) (end {fmt(x2)} {fmt(y2)}) '
                          f'(stroke (width {fmt(w)}) (type solid)) (layer "{layer}"))')

    def rect(self, x1, y1, x2, y2, layer, w=0.1):
        self.items.append(f'\t(fp_rect (start {fmt(x1)} {fmt(y1)}) (end {fmt(x2)} {fmt(y2)}) '
                          f'(stroke (width {fmt(w)}) (type solid)) (fill no) (layer "{layer}"))')

    def label(self, s, x, y, layer, size=0.8):
        self.items.append(f'\t(fp_text user "{s}" (at {fmt(x)} {fmt(y)} 0) (layer "{layer}") '
                          f'(effects (font (size {size} {size}) (thickness {fmt(size * 0.15)}))))')

    def pad(self, num, x, y, w, h, shape="rect", paste=True):
        layers = '"F.Cu" "F.Paste" "F.Mask"' if paste else '"F.Cu" "F.Mask"'
        rr = " (roundrect_rratio 0.15)" if shape == "roundrect" else ""
        self.items.append(f'\t(pad "{num}" smd {shape} (at {fmt(x)} {fmt(y)}) (size {fmt(w)} {fmt(h)}) '
                          f'(layers {layers}){rr})')

    def write(self):
        os.makedirs(OUT, exist_ok=True)
        body = self.head + [f"\t(attr {self.attr})"] + self.extra + self.items + [")"]
        with open(os.path.join(OUT, self.name + ".kicad_mod"), "w") as f:
            f.write("\n".join(body) + "\n")


def tank():
    d = json.load(open(os.path.join(HERE, "..", "prototypes", "results", "vco_tank.json")))
    a, w = d["side_mm"] * 1e-3, d["trace_mm"] * 1e-3
    pts = [(x * 1e3 - a * 5e2, y * 1e3 - a * 5e2) for x, y in mi.loop_pts(a, w, vco_tank.T_GAP)]
    # loop_pts puts the terminals on the side y = a: +y, down on the board
    a_mm, w_mm = a * 1e3, w * 1e3
    f = FPW("VCO_TANK_LOOP", f"Printed VCO tank loop L1 (PRD 02): {d['l1_nh']:.2f} nH, side {a_mm:.3f} mm centre line, "
            f"trace {w_mm:.2f} mm, terminal gap {vco_tank.T_GAP * 1e3:.2f} mm; from vco_tank.json and meander_inductor.loop_pts")
    f.extra = ['\t(net_tie_pad_groups "1, 2")']
    f.text("Reference", "REF**", 0, -a_mm / 2 - 0.9, "F.SilkS")
    f.text("Value", "VCO_TANK_LOOP", 0, a_mm / 2 + 1.6, "F.Fab", hide=True)
    for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
        f.line(x1, y1, x2, y2, "F.Cu", w_mm)
    # terminal pads: the two loop ends, extended 0.3 mm outward (+y) as the lead lands
    for num, (x, y) in (("1", pts[0]), ("2", pts[-1])):
        f.pad(num, x, y + 0.15, w_mm, 0.3 + w_mm, paste=False)
    o = a_mm / 2 + w_mm / 2
    f.rect(-o - 0.25, -o - 0.25, o + 0.25, o + 0.65, "F.CrtYd", 0.05)
    f.rect(-o, -o, o, o, "F.Fab", 0.05)
    f.write()


def mca1():
    f = FPW("MiniCircuits_DZ885", "Mini-Circuits case DZ885-2 (MCA1-24LH+, MAC-24LH+), PL-288 pads 0.76 x 2.44 mm, pitch 1.27 mm")
    yrow = (8.15 - 2.44) / 2
    for i in range(5):
        f.pad(str(i + 1), -2.54 + 1.27 * i, yrow, 0.76, 2.44)
        f.pad(str(10 - i), -2.54 + 1.27 * i, -yrow, 0.76, 2.44)
    A, B = 8.89 / 2, 7.11 / 2
    f.rect(-A, -B, A, B, "F.Fab", 0.1)
    f.line(-A - 0.15, -B + 1.0, -A - 0.15, B - 1.0, "F.SilkS", 0.12)
    f.line(A + 0.15, -B + 1.0, A + 0.15, B - 1.0, "F.SilkS", 0.12)
    f.line(-3.6, yrow + 1.6, -3.0, yrow + 1.6, "F.SilkS", 0.15)   # pin 1 mark
    f.rect(-A - 0.25, -8.15 / 2 - 0.25, A + 0.25, 8.15 / 2 + 0.25, "F.CrtYd", 0.05)
    f.text("Reference", "REF**", 0, -1.0, "F.SilkS")
    f.text("Value", "MCA1-24LH+", 0, 1.0, "F.Fab")
    f.write()


def saw():
    f = FPW("RFM_SM2016-4", "RFM SM2016-4 (SF2098H), 2.0 x 1.6 mm; 1 in, 3 out, 2/4 ground; pads 0.8 x 0.6 mm in a 2.2 x 1.8 mm extent")
    for num, x, y in (("1", -0.7, 0.6), ("2", 0.7, 0.6), ("3", 0.7, -0.6), ("4", -0.7, -0.6)):
        f.pad(num, x, y, 0.8, 0.6)
    f.rect(-1.0, -0.8, 1.0, 0.8, "F.Fab", 0.1)
    f.line(-1.35, 0.35, -1.35, 1.0, "F.SilkS", 0.12)
    f.rect(-1.35, -1.15, 1.35, 1.15, "F.CrtYd", 0.05)
    f.text("Reference", "REF**", 0, -1.6, "F.SilkS", size=0.6)
    f.text("Value", "SF2098H", 0, 1.6, "F.Fab", size=0.6)
    f.write()


def rnm():
    f = FPW("TI_RNM0015A_VQFN-HR-15", "TI RNM0015A VQFN-HR 15 pins 2.5 x 3 mm (TPS63070), land pattern of SLVSC58B page 40")
    for k, y in enumerate((-0.75, -0.25, 0.25, 0.75)):
        f.pad(str(k + 1), -1.15, y, 0.6, 0.25, "roundrect")
    f.pad("15", -0.725, -1.4, 0.25, 0.6, "roundrect")
    f.pad("14", -0.225, -1.4, 0.25, 0.6, "roundrect")
    f.pad("5", -0.725, 1.4, 0.25, 0.6, "roundrect")
    f.pad("6", -0.225, 1.4, 0.25, 0.6, "roundrect")
    for top, (a, b, br) in ((True, ("13", "12", "12")), (False, ("7", "8", "7"))):
        s = -1 if top else 1
        f.pad(a, 0.265, s * 1.395, 0.27, 0.61)
        f.pad(b, 0.78, s * 1.395, 0.26, 0.61)
        f.pad(br, 0.52, s * 1.22, 0.78, 0.26)
    f.pad("11", 0.775, -0.5, 1.35, 0.25)
    f.pad("10", 0.6, 0.0, 1.7, 0.25)
    f.pad("9", 0.775, 0.5, 1.35, 0.25)
    f.rect(-1.25, -1.5, 1.25, 1.5, "F.Fab", 0.1)
    f.line(-1.6, -1.1, -1.6, -0.6, "F.SilkS", 0.12)
    f.rect(-1.7, -1.95, 1.7, 1.95, "F.CrtYd", 0.05)
    f.text("Reference", "REF**", 0, -2.4, "F.SilkS", size=0.6)
    f.text("Value", "TPS63070", 0, 2.4, "F.Fab", size=0.6)
    f.write()


# PA block unit (units/pa_block.kicad_pcb, pa_unit.py): its own footprints, so that the schematic's footprint links
# resolve. The unit's instances carry the field model's per-part pads (each pad the model's copper under the part's end);
# the library copy is one instance (C506, R502: the nominal 0402 ends), unturned, without nets. The board takes the
# instances from the unit, never these.
PA_LIB_FROM = {"PA_C0402": "C506", "PA_R0402": "R502", "EPC2038_45": "Q5", "GRF2013_DFN6": "U8"}


def pa_unit_footprints():
    import sys
    sys.path.append("/usr/lib/python3/dist-packages")
    import pcbnew
    b = pcbnew.LoadBoard(os.path.join(HERE, "units", "pa_block.kicad_pcb"))
    refs = {fp.GetReference(): fp for fp in b.GetFootprints()}
    for name, ref in PA_LIB_FROM.items():
        fp = pcbnew.FOOTPRINT(refs[ref])
        fp.SetOrientationDegrees(0)
        fp.SetPosition(pcbnew.VECTOR2I(0, 0))
        for pd in fp.Pads():
            pd.SetNetCode(0)
        fp.SetReference("REF**")
        fp.SetFPID(pcbnew.LIB_ID("", name))
        path = os.path.join(OUT, name + ".kicad_mod")
        if os.path.exists(path):
            os.remove(path)
        pcbnew.FootprintSave(OUT, fp)


def pads_cell():
    f = FPW("PADS_CELL_2x3mm", "Wire pads for the Li-ion cell, 2 x 3 mm, pitch 4 mm")
    f.pad("1", -2.0, 0, 2.0, 3.0)
    f.pad("2", 2.0, 0, 2.0, 3.0)
    f.label("+", -2.0, -2.3, "F.SilkS", 1.0)
    f.label("-", 2.0, -2.3, "F.SilkS", 1.0)
    f.rect(-3.25, -3.0, 3.25, 1.75, "F.CrtYd", 0.05)
    f.text("Reference", "REF**", 0, 2.6, "F.SilkS")
    f.text("Value", "CELL", 0, 0, "F.Fab", hide=True)
    f.write()


def pads_11():
    f = FPW("PADS_1x11_P1.27mm", "Eleven wire / pogo pads 0.8 x 1.6 mm, pitch 1.27 mm")
    x0 = -5 * 1.27
    for i in range(11):
        f.pad(str(i + 1), x0 + 1.27 * i, 0, 0.8, 1.6, paste=False)
    f.line(x0 - 0.6, 1.2, x0 + 0.6, 1.2, "F.SilkS", 0.15)
    f.rect(x0 - 0.85, -1.25, -x0 + 0.85, 1.25, "F.CrtYd", 0.05)
    f.text("Reference", "REF**", 0, -2.0, "F.SilkS")
    f.text("Value", "PADS_1x11", 0, 2.0, "F.Fab", hide=True)
    f.write()


def sav541():
    src = "/usr/share/kicad/footprints/Package_TO_SOT_SMD.pretty/SOT-343_SC-70-4.kicad_mod"
    t = open(src).read()
    t = t.replace('(footprint "SOT-343_SC-70-4"', '(footprint "SOT-343_SAV541"', 1)
    i = t.index("\n", t.index("(tags "))
    t = t[:i] + '\n\t(jumper_pad_groups ("2" "4"))' + t[i:]
    with open(os.path.join(OUT, "SOT-343_SAV541.kicad_mod"), "w") as fh:
        fh.write(t)


if __name__ == "__main__":
    for g in (tank, mca1, saw, rnm, pads_cell, pads_11, sav541, pa_unit_footprints):
        g()
    print("footprints written to", OUT)
