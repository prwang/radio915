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
- TI_DGR0008A_HVSSOP-8: TPS62842 package DGR0008A, land pattern example of TI SLVSEC6D (4224944/B, page 43).
- PA_BLOCK_15x15: keep-out of the power amplifier (GRF2013 + EPC2038 + printed output network), laid out on its own
  branch; pads only where its interfaces cross its edge.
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


PA_PADS = {  # number: (x, y, w, h) on the edges of the 15 x 15 mm block, centre at the origin
    "1": (-7.0, 0.0, 1.0, 2.08),     # RF in from FL2, left edge on the centre line
    "2": (7.0, 0.0, 1.0, 2.08),      # 50 ohm RF out to the antenna, right edge on the centre line
    "3": (-5.0, -7.0, 2.0, 1.0),     # V_PA, top edge, left
    "4": (-7.0, -5.5, 1.0, 1.0),     # +3.0 V RF, left edge, above the RF line
    "5": (-7.0, -4.0, 1.0, 1.0),     # VG_FINAL, left edge
    "6": (-7.0, -2.5, 1.0, 1.0),     # DRV_TRIM (gated by PA_EN), left edge
}


def dgr():
    f = FPW("TI_DGR0008A_HVSSOP-8", "TI DGR0008A PowerPAD HVSSOP-8 (TPS62842), land pattern of SLVSEC6D (4224944/B): "
            "pads 1.45 x 0.3 mm, pitch 0.65 mm, rows 4.4 mm apart, thermal pad 2.2 x 3.1 mm")
    for k in range(4):
        f.pad(str(k + 1), -2.2, -0.975 + 0.65 * k, 1.45, 0.3, "roundrect")
        f.pad(str(8 - k), 2.2, -0.975 + 0.65 * k, 1.45, 0.3, "roundrect")
    f.pad("9", 0, 0, 2.2, 3.1)
    f.rect(-1.5, -1.5, 1.5, 1.5, "F.Fab", 0.1)
    f.line(-3.2, -1.6, -2.4, -1.6, "F.SilkS", 0.12)
    f.rect(-3.2, -1.85, 3.2, 1.85, "F.CrtYd", 0.05)
    f.text("Reference", "REF**", 0, -2.4, "F.SilkS", size=0.6)
    f.text("Value", "TPS62842", 0, 2.4, "F.Fab", size=0.6)
    f.write()


def pa_block():
    f = FPW("PA_BLOCK_15x15", "Keep-out of the power amplifier block (GRF2013 driver, EPC2038 final, printed output "
            "network), 15 x 15 mm, laid out on the PA branch; pads = its interfaces", attr="smd exclude_from_pos_files exclude_from_bom")
    for n, (x, y, w, h) in PA_PADS.items():
        f.pad(n, x, y, w, h, paste=False)
    f.rect(-7.5, -7.5, 7.5, 7.5, "F.Fab", 0.15)
    f.rect(-7.5, -7.5, 7.5, 7.5, "F.SilkS", 0.15)
    f.rect(-7.55, -7.55, 7.55, 7.55, "F.CrtYd", 0.05)
    f.label("PA BLOCK 15 x 15", 0, -1.5, "F.SilkS", 1.0)
    f.label("(PA branch)", 0, 1.5, "F.SilkS", 0.8)
    f.text("Reference", "REF**", 0, 4.0, "F.Fab")
    f.text("Value", "PA_BLOCK", 0, 5.5, "F.Fab", hide=True)
    f.items.append('\t(zone (net 0) (net_name "") (layer "F.Cu") (name "PA_keepout") (hatch edge 0.5) '
                   '(connect_pads (clearance 0)) (min_thickness 0.25) '
                   '(keepout (tracks not_allowed) (vias not_allowed) (pads allowed) (copperpour not_allowed) (footprints allowed)) '
                   '(fill (thermal_gap 0.5) (thermal_bridge_width 0.5)) '
                   '(polygon (pts (xy -6.4 -6.4) (xy 6.4 -6.4) (xy 6.4 6.4) (xy -6.4 6.4))))')
    f.write()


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
    for g in (tank, mca1, saw, rnm, dgr, pa_block, pads_cell, pads_11, sav541):
        g()
    print("footprints written to", OUT)
