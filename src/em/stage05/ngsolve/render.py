"""Pictures of the stage 05 EM model: results/stage05_em_layout.png (top view with the ports) and results/stage05_em_3d.png
(3D view of the meshed copper, vias and coax). Run: python3 render.py [coarse|fine]   after  em.py mesh"""
import json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as Poly, Circle, Rectangle
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../../../geometry"))
import stage05 as g
size = sys.argv[1] if len(sys.argv) > 1 else "coarse"
os.chdir(os.path.join(g.ROOT, "prototypes"))
lay = g.layout()
out = os.path.join(HERE, "results")

P1C, P2C, CAPC, CU = "#d6002a", "#7a1fa2", "#1f6fb5", "#c9853a"
v = lay["values"]
lab = {"CH": f"CH\n{v['CH_pF']:g} pF", "C2": f"C2\n{v['C2_pF']:g} pF", "C3": f"C3\n{v['C3_pF']:g} pF", "C4": f"C4\n{v['C4_pF']:g} pF", "CB": f"CB\n{v['CB_pF']:g} pF", "CBY": f"CBY\n{g.PAR['bypass_pF']:g} pF"}


def base(ax):
    for p in lay["copper"].geoms:
        ax.add_patch(Poly(np.array(p.exterior.coords), fc=CU, ec="#6b4415", lw=0.5, zorder=2))
        for i in p.interiors:
            ax.add_patch(Poly(np.array(i.coords), fc="#eef3ea", ec="#6b4415", lw=0.5, zorder=2.1))
    for x, y in lay["vias"]:
        ax.add_patch(Circle((x, y), g.PAR["via_drill_mm"] / 2, fc="w", ec="k", lw=0.8, zorder=3))
    for n, parts in lay["ports"].items():
        for p, d, w, l in parts:
            ax.add_patch(Poly(np.array(p.exterior.coords), fc=P1C if n == "P1" else CAPC, ec="k", lw=0.5, zorder=4))
    ax.set_facecolor("#eef3ea"); ax.set_aspect("equal"); ax.set_xlabel("x (mm)")


fig, (ax, az) = plt.subplots(1, 2, figsize=(16, 9), width_ratios=[2.1, 1])
base(ax); base(az)
xe = lay["x_edge"]
L = g.COAX["length_mm"]
ax.add_patch(Rectangle((xe, -g.SHIELD_R), L, 2 * g.SHIELD_R, fc="#e9e3f3", ec="k", lw=0.8, zorder=1.5))
ax.add_patch(Rectangle((xe, -g.PIN_R), L, 2 * g.PIN_R, fc="#d9b33c", ec="k", lw=0.8, zorder=3))
ax.add_patch(Rectangle((xe - g.COAX["tab_mm"][0], -g.COAX["tab_mm"][1] / 2), g.COAX["tab_mm"][0], g.COAX["tab_mm"][1], fc="#d9b33c", ec="k", lw=0.8, zorder=3))
for s in (1, -1):
    ax.plot([xe + L] * 2, [s * g.PIN_R, s * g.SHIELD_R], color=P2C, lw=6, solid_capstyle="butt", zorder=6)
ax.axvline(xe, color="k", ls="--", lw=0.8)
ax.text(xe + L / 2, g.SHIELD_R + 0.2, "P2: lumped port\nin the 50 Ω coax", color=P2C, ha="center", fontsize=11, weight="bold")
ax.text(xe - 0.1, -5.3, "board edge", ha="right", fontsize=9)
ax.annotate("P1: lumped port,\ndrain to both sources", (0.16, -0.2), (-3.3, -2.7), color=P1C, fontsize=11, weight="bold", arrowprops=dict(arrowstyle="->", color=P1C), zorder=9)
off = {"CH": (0.3, 0), "C2": (0.3, 0), "C3": (0.3, 0), "C4": (0.3, 0), "CB": (-0.1, 0.75), "CBY": (-1.35, 0.0)}
for n, t in lab.items():
    c = lay["ports"][n][0][0].centroid
    ax.text(c.x + off[n][0], c.y + off[n][1], t, color=CAPC, fontsize=8.5, va="center", zorder=9)
for t, x, y in (("gate", -3.1, 0.25), ("V_PA", -2.5, 2.45), ("LF", 0.4, 3.75), ("T1", 3.0, 0.25), ("L2", 6.1, -1.9), ("L3", 9.1, -2.4), ("50 Ω", 11.15, 0.6)):
    ax.text(x, y, t, fontsize=10, zorder=9)
ax.set_xlim(-3.7, xe + L + 0.6); ax.set_ylim(-5.6, 6.6); ax.set_ylabel("y (mm)"); ax.set_title("Stage 05 EM model, top view. Blue: capacitor sites (internal ports). Ground plane solid on layer 2.", fontsize=11)
for nm, (x, y) in {"G": (-g.B, 0), "D": (g.B, 0), "S": (0, g.B), "S ": (0, -g.B)}.items():
    az.text(x, y, nm.strip(), ha="center", va="center", fontsize=13, weight="bold", zorder=9)
for p, d, w, l in lay["ports"]["P1"]:
    c = p.centroid
    az.annotate("", (c.x + d[0] * 0.11, c.y + d[1] * 0.11), (c.x - d[0] * 0.11, c.y - d[1] * 0.11), arrowprops=dict(arrowstyle="->", color="w", lw=2), zorder=9)
az.add_patch(Poly([(0.636, 0), (0, 0.636), (-0.636, 0), (0, -0.636)], fc="none", ec="k", ls="--", lw=1, zorder=8))
az.set_xlim(-0.95, 0.95); az.set_ylim(-1.6, 1.6); az.set_title("P1 detail: two sheets in parallel (- source, + drain).\nDashed: die outline", fontsize=11)
fig.tight_layout(); fig.savefig(os.path.join(out, "stage05_em_layout.png"), dpi=130)

import pyvista as pv
import netgen.meshing as nm
m = nm.Mesh(); m.Load(os.path.join(HERE, f"cache/{size}.vol"))
pts = np.array([p.p for p in m.Points()])
tri = {}
for e in m.Elements2D():
    tri.setdefault(m.GetBCName(e.index - 1), []).append([p.nr - 1 for p in e.vertices[:3]])
pv.OFF_SCREEN = True
pl = pv.Plotter(off_screen=True, window_size=(1900, 1150))
sty = {"cu": ("#d08a3e", 1, True), "P1": (P1C, 1, True), "P2": (P2C, 1, True), **{n: (CAPC, 1, True) for n in lab}}
for n, t in tri.items():
    if n not in sty:
        continue
    t = np.array(t)
    c = pts[t].mean(axis=1)
    col, op, ed = sty[n]
    pl.add_mesh(pv.PolyData(pts, np.hstack([np.full((len(t), 1), 3), t])), color=col, opacity=op, show_edges=ed, edge_color="#5a3a14", line_width=0.4)
x0 = lay["copper"].bounds[0] - 0.6
pl.add_mesh(pv.Box((x0, xe, -5, 7, -g.H_SUB, -0.002)), color="#7fae8a", opacity=0.22)
pl.add_mesh(pv.Box((x0, xe, -5, 7, -g.H_SUB - 0.035, -g.H_SUB)), color="#b87333", opacity=1)
pl.add_mesh(pv.Cylinder((xe + L / 2, 0, g.PAR["copper_mm"] + g.COAX["tab_mm"][2] / 2), (1, 0, 0), g.SHIELD_R, L, capping=False), color="#8d8d99", opacity=0.25)
pl.set_background("white")
pl.camera_position = [(1.0, -15.5, 14.5), (5.8, 0.6, -0.4), (0, 0, 1)]
pl.camera.zoom(1.25)
pl.screenshot(os.path.join(out, "stage05_em_3d.png"))
print("pictures written")
