"""Board top picture with the DRC's unconnected items (build/drc.json) as black straight lines from item to item,
numbered, with a legend. The picture the owner asked for (BACKLOG #6): placement and routed result, open connections
pad to pad. Run with the system python3 after build.sh (or after gen_board.py and a DRC to build/drc.json).
Usage: python3 open_picture.py <out.png> <title> [x0 y0 x1 y1]   (optional crop, board mm)"""
import json
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

import placement as pl

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "tx915_frontend.kicad_pcb")
DRC = os.path.join(HERE, "build", "drc.json")
OX = OY = 40.0                      # the board's top-left corner on the page (gen_board.py)
DPI = 600
K = DPI / 25.4
M = 1.5                             # margin round the outline, mm


def main(out, title, crop=None):
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["kicad-cli", "pcb", "export", "pdf", "--mode-single", "-l", "F.Cu,F.Silkscreen,F.Fab,Edge.Cuts",
                        "-o", f"{td}/b.pdf", "--scale", "1", "--drill-shape-opt", "2", "--bg-color", "#FFFFFF", PCB],
                       check=True, capture_output=True)
        subprocess.run(["pdftoppm", "-r", str(DPI), "-png", "-singlefile", f"{td}/b.pdf", f"{td}/p"], check=True)
        im = Image.open(f"{td}/p.png").convert("RGB")
    im = im.crop((int((OX - M) * K), int((OY - M) * K), int((OX + pl.BOARD_W + M) * K), int((OY + pl.BOARD_H + M) * K)))
    im = Image.blend(im, Image.new("RGB", im.size, (255, 255, 255)), 0.45)
    d = ImageDraw.Draw(im)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    px = lambda p: ((p["x"] - OX + M) * K, (p["y"] - OY + M) * K)
    for cx, cy in ((0, 0), (pl.BOARD_W, 0), (0, pl.BOARD_H), (pl.BOARD_W, pl.BOARD_H)):   # outline corners
        X, Y = (cx + M) * K, (cy + M) * K
        d.line([(X - 25, Y), (X + 25, Y)], fill=(0, 0, 255), width=2)
        d.line([(X, Y - 25), (X, Y + 25)], fill=(0, 0, 255), width=2)
    items = json.load(open(DRC))["unconnected_items"]
    leg = []
    for n, v in enumerate(items, 1):
        a, b = v["items"]
        pa, pb = px(a["pos"]), px(b["pos"])
        d.line([pa, pb], fill=(0, 0, 0), width=4)
        for p in (pa, pb):
            d.ellipse([p[0] - 7, p[1] - 7, p[0] + 7, p[1] + 7], fill=(0, 0, 0))
        m = ((pa[0] + pb[0]) / 2 + 5, (pa[1] + pb[1]) / 2 - 12)
        bb = d.textbbox(m, str(n), font=font)
        d.rectangle(bb, fill=(255, 255, 160))
        d.text(m, str(n), fill=(0, 0, 0), font=font)
        f = lambda it: it["description"].replace(" on F.Cu", "").replace("Pad ", "pad ").split(", length")[0][:34]
        leg.append(f"{n:3d} {f(a)}  ->  {f(b)}")
    if crop:
        x0, y0, x1, y1 = crop
        im = im.crop((int((x0 + M) * K), int((y0 + M) * K), int((x1 + M) * K), int((y1 + M) * K)))
    W, H = im.size
    cols = 1 if len(leg) <= 45 else 2
    colw = 820 if leg else 0
    canvas = Image.new("RGB", (W + cols * colw, H + 60), (255, 255, 255))
    canvas.paste(im, (0, 60))
    d = ImageDraw.Draw(canvas)
    d.text((20, 15), f"{title}: {len(items)} open connections (black straight lines, numbers in the legend); board "
                     f"{pl.BOARD_W:.1f} x {pl.BOARD_H:.1f} mm", fill=(0, 0, 0), font=font)
    per = (len(leg) + cols - 1) // cols
    for i, t in enumerate(leg):
        c, r = divmod(i, per)
        d.text((W + 10 + c * colw, 70 + r * min(60, (H - 20) / max(per, 1))), t, fill=(0, 0, 0), font=small)
    canvas.save(out)
    print(out, len(items))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], [float(v) for v in sys.argv[3:7]] if len(sys.argv) > 6 else None)
