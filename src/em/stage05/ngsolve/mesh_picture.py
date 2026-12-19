"""Start mesh beside the adapted mesh of the stored field result (field.py): results/stage05_mesh_top.png (surface of the laminate and copper), stage05_mesh_detail.png (around the
transistor, CH and T1) and stage05_mesh_section.png (vertical cut y = 0). Run after field.py: python3 mesh_picture.py"""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
import network as nw
import field
from network import HERE
CU, SUB, AIR = "#d9a05b", "#dfe9d8", "#ffffff"
lay = nw.g.layout()
xe, h = lay["x_edge"], nw.g.H_SUB


def load(mesh):
    m = mesh.ngmesh
    p = np.array([q.p for q in m.Points()])
    tri = np.array([[v.nr - 1 for v in e.vertices[:3]] for e in m.Elements2D()])
    nam = np.array([m.GetBCName(e.index - 1) for e in m.Elements2D()])
    tet = np.array([[v.nr - 1 for v in e.vertices[:4]] for e in m.Elements3D()])
    return p, tri, nam, tet


def top(ax, d):
    p, tri, nam, _ = d
    z = p[tri][:, :, 2]
    for sel, col in (((np.abs(z) < 1e-6).all(1) & (nam == "interface"), SUB), ((np.abs(z - nw.g.PAR["copper_mm"]) < 1e-6).all(1) & (nam == "cu"), CU)):
        ax.add_collection(PolyCollection(p[tri[sel]][:, :, :2], facecolors=col, edgecolors="#333333", linewidths=0.25))
    for n in nw.PORTS:
        if n != "P2":
            ax.add_collection(PolyCollection(p[tri[nam == n]][:, :, :2], facecolors="#d6002a" if n == "P1" else "#5aa0dd", edgecolors="#333333", linewidths=0.25))
    ax.set_aspect("equal")


def section(ax, d):
    """Cut of the tetrahedra with the plane y = y0."""
    p, _, _, tet = d
    y = p[tet][:, :, 1] - 0.0123                                        # just beside the plane of symmetry of T1, so that no vertex lies on the cut
    polys, cols = [], []
    for t in np.flatnonzero((y.min(1) < 0) & (y.max(1) > 0)):
        q, s = p[tet[t]], y[t]
        a, b = np.flatnonzero(s < 0), np.flatnonzero(s > 0)
        cut = np.array([q[i] + (q[j] - q[i]) * s[i] / (s[i] - s[j]) for i in a for j in b])[:, [0, 2]]
        c = cut.mean(0)
        polys.append(cut[np.argsort(np.arctan2(cut[:, 1] - c[1], cut[:, 0] - c[0]))])
        cols.append(SUB if c[1] < 0 and c[0] < xe else AIR)
    ax.add_collection(PolyCollection(polys, facecolors=cols, edgecolors="#333333", linewidths=0.3))
    ax.set_aspect("equal")


R = field.load()
D = {"start": load(R["start_mesh"]), "converged": load(R["mesh"])}
size = {k: len(v[3]) for k, v in D.items()}
name = {"start": f"Start mesh: {size['start']:,} tetrahedra", "converged": f"Converged mesh: {size['converged']:,} tetrahedra"}
for tag, fn, lim, fs, vert in (("top", top, (-4, xe + 0.5, -4.6, 6.6), (22, 9.5), False), ("detail", top, (-1.0, 5.6, -3.6, 3.0), (20, 10.5), False), ("section", section, (-6, xe + 6, -h, 5), (18, 11), True)):
    fig, ax = plt.subplots(2 if vert else 1, 1 if vert else 2, figsize=fs)
    for a, k in zip(ax, D):
        fn(a, D[k])
        a.set(xlim=lim[:2], ylim=lim[2:], xlabel="x (mm)", ylabel="z (mm)" if vert else "y (mm)")
        a.set_title(name[k] + (", cut along T1 (y = 0). Green: laminate, white: air and copper" if vert else ""))
    fig.tight_layout(); fig.savefig(os.path.join(HERE, f"results/stage05_mesh_{tag}.png"), dpi=130); plt.close(fig)
