"""Meshes of the fixture with and without the part, area checks and pictures. Run and look at the pictures before cap0402_fit.py."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "../geometry")]
import math
import ngsolve as ng
from netgen.occ import OCCGeometry
import cap0402 as c


def start(kind, height=None, sheet_w=None):
    shape, info = c.fixture(kind, height, sheet_w)
    for f in shape.faces:
        if f.name in ("elec", "CAP"):
            f.maxh = 0.05
    with ng.TaskManager():
        mesh = ng.Mesh(OCCGeometry(shape).GenerateMesh(maxh=3, grading=0.7, curvaturesafety=1.0, segmentsperedge=0.5))
    mesh.Curve(2)
    area = lambda n: ng.Integrate(1, mesh, ng.BND, definedon=mesh.Boundaries(n))
    x0, x1, y0, y1, top = info["box"]
    flat = ng.Integrate(ng.IfPos(1e-8 - ng.z * ng.z, 1, 0), mesh, ng.BND, definedon=mesh.Boundaries("interface"))
    want = {"bare laminate": (flat, (x1 - x0) * (y1 - y0) - info["foot"]), "IN": (area("IN"), info["w"] * c.FIX["h_mm"]), "gnd": (area("gnd"), (x1 - x0) * (y1 - y0) - math.pi * (c.FIX["via_d_mm"] / 2) ** 2)}
    if kind == "part":
        L, W, H = c.PAR["body_mm"]
        bw, bt = c.PAR["electrode_mm"]
        s, e = c.PAR["slit_mm"], c.PAR["termination_mm"]
        want["CAP"] = (area("CAP"), bw * s)
        want["elec"] = (area("elec"), 2 * (bw + bt) * (L - 2 * e - s) + 2 * bw * bt)
        want["slide"] = (area("slide"), 2 * (W * H - bw * bt))
    if kind == "sheet":
        want["CAP"] = (area("CAP"), (sheet_w or c.PAR["body_mm"][1]) * c.FIX["gap_a_mm"])
    bad = [k for k, (g, w) in want.items() if abs(g / w - 1) > 0.01]
    print(f"{kind}: {mesh.ne} tetrahedra; areas " + ", ".join(f"{k} {g:.4f}/{w:.4f}" for k, (g, w) in want.items()) + (" PASS" if not bad else f" FAIL {bad}"))
    if bad:
        sys.exit(1)
    return mesh, info


if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "cap0402"), exist_ok=True)
    import pyvista as pv
    import numpy as np
    t, h = c.FIX["copper_mm"], c.FIX["h_mm"]
    pad_end = -(c.FIX["gap_a_mm"] + c.FIX["land_b_mm"] + 0.4)
    for kind in ("part", "short"):
        mesh, info = start(kind)
        m = mesh.ngmesh
        pts, tri = np.array([p.p for p in m.Points()]), {}
        for e in m.Elements2D():
            v = [p.nr - 1 for p in e.vertices[:3]]
            n = m.GetBCName(e.index - 1)
            if n == "cu" and pts[v][:, 2].min() < -1e-6:
                n = "via"
            tri.setdefault(n, []).append(v)
        # the via must run from the land down to the ground plane
        z = pts[np.unique(tri["via"])][:, 2]
        assert abs(z.min() + h) < 1e-6 and abs(z.max()) < 1e-6, "the via does not join the land to the ground plane"
        print(f"  via: from z = {z.max():.3f} (land) to z = {z.min():.3f} mm (ground plane)")
        pl = pv.Plotter(off_screen=True, window_size=(1700, 1000))
        for n, col in {"cu": "#c9853a", "via": "#101010", "IN": "#7a1fa2", "OUT": "#7a1fa2", "slide": "#b9b9c4", "elec": "#2c8a57", "CAP": "#d6002a"}.items():
            if n in tri:
                q = np.array(tri[n])
                pl.add_mesh(pv.PolyData(pts, np.hstack([np.full((len(q), 1), 3), q])), color=col, show_edges=False, ambient=0.35)
        pl.add_mesh(pv.Box((-1.9, 1.9, -1.8, 1.2, -h - 0.02, -h)), color="#8f5a2b", ambient=0.35)
        shift = 0 if kind == "part" else c.FIX["gap_a_mm"]
        lab = [((0.0, pad_end + 0.2 + shift, -h / 2), "VIA to ground plane"), ((-1.5, 0.45, -h / 2), "line port IN"), ((1.5, 0.45, -h / 2), "line port OUT"), ((0.9, 0.5, t), "through line, 17 ohm"), ((0.3, -0.75 + shift, t), "ground land"), ((1.7, -1.6, -h), "ground plane, 0.10 mm below")]
        if kind == "part":
            lab += [((0, 0.12, t + 0.5), "terminal on the line"), ((0, -0.62, t + 0.5), "terminal on the ground land"), ((0, -0.25, t + 0.3), "electrode bar, slit port")]
        pl.add_point_labels(np.array([q for q, _ in lab]), [q for _, q in lab], font_size=19, shape_color="white", shape_opacity=0.85, always_visible=True, point_size=9, point_color="black")
        pl.set_background("white")
        pl.camera_position = [(3.6, -4.6, 1.5), (0.1, -0.25, 0.1), (0, 0, 1)]
        pl.camera.zoom(1.3)
        pl.screenshot(os.path.join(HERE, f"cap0402/fixture_{kind}.png"))
        pl.close()
