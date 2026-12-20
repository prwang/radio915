"""Picture of the PA block's KiCad unit (BACKLOG #28): kicad-cli plots the unit board (F.Cu, F.Fab with the parts' bodies and references,
the vias) and, on User.Comments, the field model's own outline drawn from layout() afresh: every copper polygon's edge (clipped to the block's box),
the box itself and a cross at each interface point (where a feed leaves the box) and at J1's signal pad. The unit board is not changed; the
outline goes into a copy. Writes pictures/pa_unit.png (whole block) and pictures/pa_unit_input.png (the input stage and the die, enlarged).
Run: timeout 45 ~/opt/ngsolve-venv/bin/python src/pcb/pa_picture.py
"""
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pa_unit as u                                                     # noqa: E402
from shapely.geometry import box                                        # noqa: E402

OUT = os.path.join(HERE, "pictures")


def outline(lay):
    rg, m = lay["region"], u.g.PAR["air_side_mm"]
    bx = (rg["x0"] + m, rg["y0"] + m, lay["x_cu"], rg["y1"] - m)
    cu = lay["copper"].intersection(box(*bx))
    w = "(stroke (width 0.02) (type solid))"
    seg = lambda a, b: (f'\t(gr_line (start {u.mm(a[0])} {u.mm(a[1])}) (end {u.mm(b[0])} {u.mm(b[1])}) {w} (layer "Cmts.User"))')
    out = []
    for p in cu.geoms:
        pts = [u.board_pt(x, y) for x, y in p.exterior.coords]
        out += [seg(a, b) for a, b in zip(pts[:-1], pts[1:])]
    c = [u.board_pt(x, y) for x, y in box(*bx).exterior.coords]
    out += [seg(a, b) for a, b in zip(c[:-1], c[1:])]
    pts = [(x, y) for x, y, _ in u.interfaces(lay).values()] + [lay["j1"]["J1 signal pad"].centroid.coords[0]]
    for x, y in pts:
        X, Y = u.board_pt(x, y)
        out += [seg((X - 300000, Y), (X + 300000, Y)), seg((X, Y - 300000), (X, Y + 300000))]
    return out


def render(pcb, dpi, crop_mm=None, scale=8):
    """Plot at scale (the block is 21 mm wide) and crop to the drawing; crop_mm: (x0, y0, x1, y1) [mm of the board] from that corner."""
    with tempfile.TemporaryDirectory() as td:
        pdf = os.path.join(td, "b.pdf")
        subprocess.run(["kicad-cli", "pcb", "export", "pdf", "--mode-single", "-l", "F.Cu,F.Fab,User.Comments", "-o", pdf, "--scale", str(scale),
                        "--drill-shape-opt", "2", "--bg-color", "#FFFFFF", pcb], check=True, capture_output=True)
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", pdf, os.path.join(td, "p")], check=True)
        im = Image.open(os.path.join(td, "p.png")).convert("RGB")
    bg = Image.new("RGB", im.size, (255, 255, 255))
    bb = ImageChops.difference(im, bg).getbbox()
    pad = int(dpi / 25.4 * 0.6 * scale)
    im = im.crop((bb[0] - pad, bb[1] - pad, bb[2] + pad, bb[3] + pad))
    if crop_mm:
        k = dpi / 25.4 * scale
        im = im.crop(tuple(int(v * k) for v in crop_mm))
    return im


def caption(im, text):
    f = ImageFont.load_default(size=max(14, im.width // 90))
    h = f.size * (text.count("\n") + 2)
    c = Image.new("RGB", (im.width, im.height + h), (255, 255, 255))
    c.paste(im, (0, h))
    ImageDraw.Draw(c).multiline_text((10, 6), text, fill=(0, 0, 0), font=f)
    return c


def main():
    lay = u.g.layout()
    src = open(u.UNIT).read().rstrip()
    assert src.endswith(")")
    with tempfile.TemporaryDirectory() as td:
        pcb = os.path.join(td, "pa_overlay.kicad_pcb")
        open(pcb, "w").write(src[:-1] + "\n".join(outline(lay)) + "\n)\n")
        os.makedirs(OUT, exist_ok=True)
        a = os.path.join(OUT, "pa_unit.png")
        caption(render(pcb, 300), "PA block unit (units/pa_block.kicad_pcb), KiCad plot: F.Cu copper and pads, F.Fab bodies and references; "
                "thin lines: the field model's copper outline (layout() of 40d83d41)\nand the 17.66 x 11.91 mm box, crosses at the interface "
                "points. Unit frame: model (4.311, 1.175) mm at the centre, y down. Round trip: pa_roundtrip.py").save(a)
        b = os.path.join(OUT, "pa_unit_input.png")
        caption(render(pcb, 600, crop_mm=(0.0, 0.0, 9.6, 12.5)), "PA block unit, input stage and die enlarged (U8, C507-C510, R501-R502, "
                "Q5); thin lines: the field model's copper outline").save(b)
    print(a)
    print(b)


if __name__ == "__main__":
    main()
