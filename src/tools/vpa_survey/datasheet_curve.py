# Backlog item 24: the reader used for the V_PA converter survey (PyMuPDF from ~/opt/kicad-mcp-venv). Validated on SLVSC58B Figure 14 (85.6 / 86.4 % at 110 mA, as the budget reads).
"""Read efficiency curves from the vector paths of a datasheet figure and overlay the read trace on the rendered figure.

curve.py <pdf> <page 1-based> <frame x0,y0,x1,y1> <xlog|xlin> <xmin,xmax> <ymin,ymax> <x targets comma> <out.png> [title]
frame: the plot's frame (points); x/y ranges: the axis values at the frame's edges (checked against the tick labels, printed).
Every coloured (or black) stroked polyline inside the frame with >= 8 segments is a curve; it is listed with its colour, and read at the targets.
"""
import sys, math, re, os
import pymupdf as f
from PIL import Image, ImageDraw, ImageFont

pdf, page = sys.argv[1], int(sys.argv[2])
fr = [float(v) for v in sys.argv[3].split(",")]
xlog = sys.argv[4] == "xlog"
xr = [float(v) for v in sys.argv[5].split(",")]
yr = [float(v) for v in sys.argv[6].split(",")]
tg = [float(v) for v in sys.argv[7].split(",")]
out = sys.argv[8]
title = sys.argv[9] if len(sys.argv) > 9 else ""
d = f.open(pdf); p = d[page - 1]
X0, Y0, X1, Y1 = fr

def fx(px):
    t = (px - X0) / (X1 - X0)
    return 10 ** (math.log10(xr[0]) + t * (math.log10(xr[1]) - math.log10(xr[0]))) if xlog else xr[0] + t * (xr[1] - xr[0])

def px_of_x(x):
    t = ((math.log10(x) - math.log10(xr[0])) / (math.log10(xr[1]) - math.log10(xr[0]))) if xlog else (x - xr[0]) / (xr[1] - xr[0])
    return X0 + t * (X1 - X0)

def fy(py):
    return yr[0] + (Y1 - py) / (Y1 - Y0) * (yr[1] - yr[0])

# tick-label check: numeric labels left of / below the frame, their centres against the mapping
SUF = {"µ": 1e-6, "μ": 1e-6, "u": 1e-6, "m": 1e-3, "k": 1e3, "": 1.0, "P": 1e-6}
for b in p.get_text("dict", clip=f.Rect(X0 - 40, Y0 - 8, X1 + 12, Y1 + 14))["blocks"]:
    for l in b.get("lines", []):
        for s in l["spans"]:
            t = s["text"].strip().replace("%", "")
            m = re.fullmatch(r"(-?[\d.]+(?:E-?\d+)?)\s*([µμumkP]?)", t)
            if not m: continue
            v = float(m.group(1)) * SUF[m.group(2)]
            cx, cy = (s["bbox"][0] + s["bbox"][2]) / 2, (s["bbox"][1] + s["bbox"][3]) / 2
            if s["bbox"][2] <= X0 + 1 and Y0 - 6 < cy < Y1 + 6:
                print(f"  y label {s['text']!r:8} at {cy:7.2f}: mapping gives {fy(cy):8.3f}")
            elif s["bbox"][1] >= Y1 - 1 and v > 0:
                print(f"  x label {s['text']!r:8} at {cx:7.2f}: mapping gives {fx(cx):10.5g}")

curves = []
for dr in p.get_drawings():
    r = dr["rect"]
    if dr.get("color") is None or dr.get("fill") is not None: continue
    if not (r.x0 >= X0 - 1 and r.x1 <= X1 + 1 and r.y0 >= Y0 - 1 and r.y1 <= Y1 + 1): continue
    pts = []
    for it in dr["items"]:
        if it[0] == "l":
            a, b = it[1], it[2]
            if not pts or (abs(pts[-1][0] - a.x) > 1e-3 or abs(pts[-1][1] - a.y) > 1e-3): pts.append((a.x, a.y))
            pts.append((b.x, b.y))
        elif it[0] == "c":
            a, c1, c2, b = it[1], it[2], it[3], it[4]
            if not pts or (abs(pts[-1][0] - a.x) > 1e-3 or abs(pts[-1][1] - a.y) > 1e-3): pts.append((a.x, a.y))
            for k in range(1, 9):           # points on the cubic Bezier itself, not its control points
                t = k / 8; u = 1 - t
                pts.append((u**3*a.x + 3*u*u*t*c1.x + 3*u*t*t*c2.x + t**3*b.x, u**3*a.y + 3*u*u*t*c1.y + 3*u*t*t*c2.y + t**3*b.y))
    if len(pts) < 9: continue
    c = dr["color"]
    if os.environ.get("SKIPGREY") and max(c) - min(c) < 0.03 and 0.2 < c[0] < 0.9: continue   # grid lines drawn grey (LTC datasheets)
    curves.append((tuple(round(c, 3) for c in dr["color"]), pts))

def read(pts, x):
    tx = px_of_x(x)
    for (a, b) in zip(pts, pts[1:]):
        if min(a[0], b[0]) <= tx <= max(a[0], b[0]) and a[0] != b[0]:
            if xlog:
                la, lb = math.log10(fx(a[0])), math.log10(fx(b[0]))
                t = (math.log10(x) - la) / (lb - la)
            else:
                t = (tx - a[0]) / (b[0] - a[0])
            return fy(a[1] + t * (b[1] - a[1])), (tx, a[1] + t * (b[1] - a[1])), (a, b)
    return None, None, None

Z = 8
pad = 45
clip = f.Rect(X0 - pad, Y0 - 12, X1 + pad, Y1 + 40)
pix = p.get_pixmap(matrix=f.Matrix(Z, Z), clip=clip)
img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
dw = ImageDraw.Draw(img)
P = lambda q: ((q[0] - clip.x0) * Z, (q[1] - clip.y0) * Z)
font = ImageFont.load_default(size=26)
results = []
for i, (col, pts) in enumerate(curves):
    dw.line([P(q) for q in pts], fill=(255, 0, 255), width=2)          # the extracted trace, thin magenta over the printed curve
    row = []
    for x in tg:
        y, at, seg = read(pts, x)
        row.append(y)
        if y is not None:
            cx, cy = P(at)
            dw.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], outline=(0, 160, 255), width=4)
    results.append((col, row))
    print(f"curve {i} colour {col}: " + "  ".join(f"{x:g} -> {'n/a' if y is None else f'{y:.2f}'}" for x, y in zip(tg, row)))
for x in tg:
    cx, _ = P((px_of_x(x), Y0))
    dw.line([(cx, P((0, Y0))[1]), (cx, P((0, Y1))[1])], fill=(0, 160, 255), width=1)
lines = [title] + [f"curve {i} {tuple(round(c,2) for c in col)}: " + ", ".join(f"{x:g}: {'n/a' if y is None else f'{y:.1f}'}" for x, y in zip(tg, row)) for i, (col, row) in enumerate(results)]
H = 32 * len(lines) + 10
canvas = Image.new("RGB", (img.width, img.height + H), "white")
canvas.paste(img, (0, 0))
d2 = ImageDraw.Draw(canvas)
for k, s in enumerate(lines):
    d2.text((10, img.height + 5 + 32 * k), s, fill=(0, 0, 0), font=font)
canvas.save(out)
print("wrote", out)
