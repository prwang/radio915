"""Direction-aware refinement of a tetrahedral mesh by splitting single edges.

NGSolve's bisection splits each marked tetrahedron at an edge fixed by the mesh, not by the field, and must split neighbours until the mesh is conforming.
Along a copper edge the field varies fast across the edge and slowly along it, so that costs many useless elements. Here a marked
tetrahedron asks for the split of that one of its six edges along which the field changes most: t' G t is largest, t the edge vector and G the
sum of grad H grad H'. All tetrahedra around the edge are cut in two; nothing else changes, and the mesh stays conforming.
Flat (uncurved) tetrahedra only. A round via wall becomes a prism with n facets; round_walls() puts its corners on a slightly larger circle, so that the
prism has the equivalent radius of the round wall (exterior conformal radius of a regular n-gon), and with it the same inductance.
"""
import math
import numpy as np
import ngsolve as ng
from scipy.optimize import brentq
from netgen.meshing import FaceDescriptor, Mesh as NgMesh
E6 = np.array([[0, 1], [0, 2], [0, 3], [1, 2], [1, 3], [2, 3]])
E3 = np.array([[0, 1], [0, 2], [1, 2]])


class Tets:
    """Mesh as arrays: pts, tet with region number, tri with face number, and the names."""

    def __init__(self, mesh):
        m = mesh.ngmesh
        self.pts = np.array([p.p for p in m.Points()])
        el, sf = m.Elements3D(), m.Elements2D()
        self.tet, self.reg = np.array([[v.nr - 1 for v in e.vertices[:4]] for e in el]), np.array([e.index for e in el])
        self.tri, self.fac = np.array([[v.nr - 1 for v in e.vertices[:3]] for e in sf]), np.array([e.index for e in sf])
        self.mats = [m.GetMaterial(i) for i in range(1, self.reg.max() + 1)]
        self.faces = [(f.domin, f.domout, m.GetBCName(i)) for i, f in enumerate(m.FaceDescriptors())]

    def round_walls(self, circles):
        """circles: (x, y, radius) of the vertical round walls. Call once, on the start mesh. The number of facets is taken from the area that the
        flat wall lacks: sin(pi/n) / (pi/n) of the round one. Returns the factors applied to the radius."""
        out = []
        for x, y, rad in circles:
            on = np.abs(np.hypot(self.pts[:, 0] - x, self.pts[:, 1] - y) - rad) < 1e-6
            t = self.pts[self.tri[on[self.tri].all(1)]]
            if not len(t):                                               # no such wall in this model
                continue
            z = self.pts[on, 2]
            share = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() / 2 / (2 * math.pi * rad * np.ptp(z))
            n = brentq(lambda q: math.sin(math.pi / q) / (math.pi / q) - share, 3, 1000)
            side = 2 * math.sin(math.pi / n)                             # of the n-gon with its corners on the unit circle
            out.append(2 ** (1 + 2 / n) * math.sqrt(math.pi) * math.gamma(0.5 + 1 / n) / math.gamma(1 / n) / side)
            self.pts[on, :2] = [x, y] + out[-1] * (self.pts[on, :2] - [x, y])
        return out

    def mesh(self):
        m = NgMesh(dim=3)
        m.AddPoints(self.pts)
        for i, (a, b, n) in enumerate(self.faces):
            m.Add(FaceDescriptor(surfnr=i + 1, domin=a, domout=b, bc=i + 1))
            m.SetBCName(i, n)
        for i, n in enumerate(self.mats):
            m.SetMaterial(i + 1, n)
        for dim, idx, dat in ((2, self.fac, self.tri), (3, self.reg, self.tet)):
            for i in np.unique(idx):
                m.AddElements(dim=dim, index=int(i), data=dat[idx == i].astype(np.int32), base=0)
        # elements are added region by region: keep the arrays in the same order
        for a, b in (("tet", "reg"), ("tri", "fac")):
            o = np.argsort(getattr(self, b), kind="stable")
            setattr(self, a, getattr(self, a)[o]); setattr(self, b, getattr(self, b)[o])
        return ng.Mesh(m)

    def split(self, err, tensor, share, stretch=20.0, bias=0.5):
        """Split edges for the smallest set of tetrahedra that carries 'share' of err. tensor: (tetrahedra, 3, 3). stretch: about the
        largest ratio of length to thickness that the choice of the edge aims at. bias: position of the new
        point, as a share of the edge, from the end where the fields change faster (0.5: the middle). Returns tetrahedra asked for and edges split."""
        x = self.pts[self.tet]
        steep = np.zeros(len(self.pts)); np.maximum.at(steep, self.tet.ravel(), np.repeat(np.trace(tensor, axis1=1, axis2=2) / np.abs(np.linalg.det(x[:, 1:] - x[:, :1])), 4))
        tensor = tensor + np.trace(tensor, axis1=1, axis2=2)[:, None, None] * np.eye(3) / stretch**2
        o = np.argsort(-err)
        mark = o[:int(np.searchsorted(np.cumsum(err[o]), share * err.sum())) + 1]
        t = self.pts[self.tet[mark][:, E6[:, 1]]] - self.pts[self.tet[mark][:, E6[:, 0]]]
        best = np.einsum("kei,kij,kej->ke", t, tensor[mark], t).argmax(1)
        n = len(self.pts) + len(mark)                                    # bound of the point numbers after this call
        ab = np.sort(self.tet[mark][np.arange(len(mark))[:, None], E6[best]], axis=1).astype(np.int64)
        want, inv = np.unique(ab[:, 0] * n + ab[:, 1], return_inverse=True)
        weight = np.bincount(inv, err[mark])
        total = len(want)
        while len(want):
            key = lambda q, loc: np.sort(q[:, loc], axis=2).astype(np.int64) @ np.array([n, 1])
            ke = key(self.tet, E6)
            at = np.minimum(np.searchsorted(want, ke), len(want) - 1)
            hit = want[at] == ke
            # one edge at most in every tetrahedron: an edge is split now if it is the heaviest in all tetrahedra around it
            w = np.where(hit, weight[at] + 1e-9 * weight.max() * at / len(want), -1.0)
            top = w.argmax(1)
            lose = hit.copy(); lose[np.arange(len(w)), top] = False
            now = np.ones(len(want), bool); now[at[lose]] = False
            mid = np.full(len(want), -1); mid[now] = len(self.pts) + np.arange(now.sum())
            e = want[now]
            a, b = e // n, e % n
            t = np.where(steep[a] > 2 * steep[b], bias, np.where(steep[b] > 2 * steep[a], 1 - bias, 0.5))[:, None]
            self.pts = np.vstack([self.pts, (1 - t) * self.pts[a] + t * self.pts[b]])
            steep = np.r_[steep, np.maximum(steep[a], steep[b])]
            for cells, ids, loc in (("tet", "reg", E6), ("tri", "fac", E3)):
                c, r = getattr(self, cells), getattr(self, ids)
                k = key(c, loc)
                a = np.minimum(np.searchsorted(want, k), len(want) - 1)
                h = (want[a] == k) & now[a]
                cut = np.flatnonzero(h.any(1)); s = h[cut].argmax(1)
                new = mid[a[cut, s]]
                one, two = c[cut].copy(), c[cut].copy()
                one[np.arange(len(cut)), loc[s, 1]] = new; two[np.arange(len(cut)), loc[s, 0]] = new
                c[cut] = one
                setattr(self, cells, np.vstack([c, two])); setattr(self, ids, np.r_[r, r[cut]])
            want, weight = want[~now], weight[~now]
        return len(mark), total
