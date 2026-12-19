"""Pictures of the field model of the final stage (both stages, src/geometry/final_stage.py): results/final_stage_em_layout.png (top view with every port,
the vias and the board region with the continued DC feeds), results/final_stage_em_3d.png (3D view of the meshed copper, vias and port sheets of the
start mesh, cut to the stages: the feeds run on to the edges), results/final_stage_em_die.png (the die's ports P1 and G, close up). Run before any solve, and look at the pictures:
nice -n 19 python3 render.py   (builds the start mesh only, no field solution)"""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as Poly, Circle, Rectangle
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import field
g = field.g
lay = g.layout()
m, info = field.start_model(lay), lay["region"]
out = os.path.join(HERE, "results")
P1C, GC, P2C, CAPC, RC, FC, CU = "#d6002a", "#0a8a3a", "#7a1fa2", "#1f6fb5", "#333333", "#e08a00", "#c9853a"
COL = {"P1": P1C, "G": GC, "P2": P2C, "RF_OUT": P2C, "R_BIAS": RC, "R_EN": RC, **{n: FC for n in ("VPA", "VDD", "VG", "SAW", "TRIM")}}


def base(ax):
    for p in lay["copper"].geoms:
        ax.add_patch(Poly(np.array(p.exterior.coords), fc=CU, ec="#6b4415", lw=0.5, zorder=2))
        for i in p.interiors:
            ax.add_patch(Poly(np.array(i.coords), fc="#eef3ea", ec="#6b4415", lw=0.5, zorder=2.1))
    for x, y in lay["vias"]:
        ax.add_patch(Circle((x, y), g.PAR["via_drill_mm"] / 2, fc="w", ec="k", lw=0.8, zorder=3))
    for n, parts in lay["ports"].items():
        for p, u, w, l in parts:
            if len(u) == 2:
                ax.add_patch(Poly(np.array(p.exterior.coords), fc=COL.get(n, CAPC), ec="k", lw=0.5, zorder=4))
    ax.set_facecolor("#eef3ea"); ax.set_aspect("equal"); ax.set_xlabel("x (mm)")


fig, (ax, az) = plt.subplots(1, 2, figsize=(20, 11), width_ratios=[2.3, 1])
base(ax); base(az)
rg, xe = lay["region"], lay["x_edge"]
ax.add_patch(Rectangle((xe, rg["y0"]), rg["x1"] - xe, rg["y1"] - rg["y0"], fc="white", ec="none", zorder=1))
ax.add_patch(Rectangle((rg["x0"], rg["y0"]), xe - rg["x0"], rg["y1"] - rg["y0"], fc="none", ec="k", ls="--", lw=0.8, zorder=5))
for n, parts in lay["ports"].items():                                  # the vertical sheets: a thick line on the edge they stand on
    for p, u, w, l in parts:
        if len(u) == 3:
            (x0, y0), (x1, y1) = p.bounds[:2], p.bounds[2:]
            ax.plot([x0, x1] if x1 > x0 else [x0, x0], [y0, y1] if y1 > y0 else [y0, y0], color=COL[n], lw=7, solid_capstyle="butt", zorder=6)
            ax.text((x0 + x1) / 2 + (0.4 if n == "P2" else 0), (y0 + y1) / 2 + (0.5 if y0 == rg["y1"] else -0.9 if y0 == rg["y0"] else 0.4),
                    n, color=COL[n], fontsize=10, weight="bold", ha="left" if n in ("P2", "VDD") else "center", zorder=9)
lab = {n: n for n in g.PART_PORTS}
for n, t in lab.items():
    c = lay["ports"][n][0][0].centroid
    ax.text(c.x + 0.35, c.y, t, color=COL.get(n, CAPC), fontsize=8, va="center", zorder=9)
c = lay["ports"]["RF_OUT"][0][0].centroid
ax.annotate("RF_OUT (GRF2013 pin 4\nto its paddle)", (c.x, c.y), (c.x - 5.5, c.y - 2.5), color=P2C, fontsize=9, weight="bold", arrowprops=dict(arrowstyle="->", color=P2C), zorder=9)
ax.annotate("P1, G: drain and gate\nlands to both source lands", (0.0, -0.2), (2.0, -6.5), color=P1C, fontsize=9, weight="bold", arrowprops=dict(arrowstyle="->", color=P1C), zorder=9)
ax.set_xlim(rg["x0"] - 0.3, xe + 2.0); ax.set_ylim(rg["y0"] - 0.6, rg["y1"] + 0.6); ax.set_ylabel("y (mm)")
ax.set_title("Field model of the final stage, top view (dashed: the laminate; ground solid on layer 2). Ports: red P1, green G, purple P2 and RF_OUT,\n"
             "blue capacitor sites, black resistor sites, orange DC feeds continued to the edge of the board region (vertical sheets, ground to feed)", fontsize=11)
for nm, (x, y) in {"G": (-g.B, 0), "D": (g.B, 0), "S": (0, g.B), "S ": (0, -g.B)}.items():
    az.text(x, y, nm.strip(), ha="center", va="center", fontsize=13, weight="bold", zorder=9)
for n in ("P1", "G"):
    for p, d, w, l in lay["ports"][n]:
        c = p.centroid
        az.annotate("", (c.x + d[0] * 0.11, c.y + d[1] * 0.11), (c.x - d[0] * 0.11, c.y - d[1] * 0.11), arrowprops=dict(arrowstyle="->", color="w", lw=2), zorder=9)
az.add_patch(Poly([(0.636, 0), (0, 0.636), (-0.636, 0), (0, -0.636)], fc="none", ec="k", ls="--", lw=1, zorder=8))
az.set_xlim(-1.3, 1.3); az.set_ylim(-1.8, 1.8); az.set_title("P1 (red) and G (green): two sheets each in parallel\n(- source, + drain or gate). Dashed: die outline", fontsize=11)
fig.tight_layout(); fig.savefig(os.path.join(out, "final_stage_em_layout.png"), dpi=120)

import pyvista as pv
mm = m.mesh.ngmesh
pts = np.array([p.p for p in mm.Points()])
tri = {}
for e in mm.Elements2D():
    tri.setdefault(mm.GetBCName(e.index - 1), []).append([p.nr - 1 for p in e.vertices[:3]])
pv.OFF_SCREEN = True
pl = pv.Plotter(off_screen=True, window_size=(2200, 1400))
sty = {"cu": "#d08a3e", **{n: COL.get(n, CAPC) for n in g.PORTS}}
for n, t in tri.items():
    if n not in sty:
        continue
    t = np.array(t)
    poly = pv.PolyData(pts, np.hstack([np.full((len(t), 1), 3), t])).clip_box((-6.5, xe + 0.01, -7.5, 9.5, -1.0, 1.0), invert=False)   # the stages; the feeds run on
    if poly.n_points:
        pl.add_mesh(poly, color=sty[n], show_edges=True, edge_color="#5a3a14", line_width=0.3)
pl.add_mesh(pv.Box((-6.5, xe, -7.5, 9.5, -g.H_SUB, -0.002)), color="#7fae8a", opacity=0.35)
pl.add_mesh(pv.Box((-6.5, xe, -7.5, 9.5, -g.H_SUB - 0.035, -g.H_SUB)), color="#8c8c8c", opacity=1)
pl.set_background("white")
pl.camera_position = [(1.5, -21.0, 17.0), (3.5, 0.8, -0.4), (0, 0, 1)]
pl.screenshot(os.path.join(out, "final_stage_em_3d.png"))
pl.camera_position = [(-1.0, -3.2, 2.6), (-0.4, 0.0, 0.0), (0, 0, 1)]
pl.render()
pl.screenshot(os.path.join(out, "final_stage_em_die.png"))
print(f"pictures written: results/final_stage_em_layout.png, final_stage_em_3d.png, final_stage_em_die.png ({m.mesh.ne} tetrahedra in the start mesh)")
