"""Common finite element blocks for every 3D model of this project (NGSolve, first-kind Nedelec elements of order 2, MUMPS).

Model      mesh, materials, boundaries and lumped ports
solve      open-circuit impedance matrix of the ports, one factorisation per frequency
adapt      HFSS-like adaption: solve, face-jump indicator, bisect, until a chosen quantity stops moving
velocity   smooth motion of the mesh that belongs to one geometry parameter
shape_gradient   exact dZ/dp of the discrete model for such a motion. Z = c b'A^-1 b with A symmetric, so dZ_ij = -c x_i' (dA/dp) x_j: no
           further solution is needed. dA/dp follows from E and curl E transforming with the mesh (covariant and contravariant Piola maps)
morph      moves the mesh by p times its velocity; the next solve uses the moved mesh
newton     solves q(p) = target with that gradient

Units: mm, GHz at the interface; E in V/mm. exp(+jwt): curl curl E - k0^2 er E = -j w mu0 J; copper is a surface impedance on hollow solids;
outer faces carry a first-order absorbing condition; a port is a current sheet J = (unit vector)/(width), its voltage the mean line integral.
Pass autoupdate=False to every space and field made on a mesh that is refined later: NGSolve 6.2.2608 otherwise reads beyond its
per-level edge counts in mesh.Refine and may crash.
"""
import math
import os
import subprocess
import time
import numpy as np
import ngsolve as ng
from ngsolve import ds, dx, curl

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
C0, MU0, SIGMA = 299.792458e9, 4e-10 * math.pi, 5.8e4                     # mm/s, H/mm, S/mm
MUMPS, MEM_MB = os.path.expanduser("~/opt/mumps"), 40000                   # src/env/install-mumps.sh; limit for MUMPS' own memory estimate
THREADS = dict(OMP_NUM_THREADS=str(os.cpu_count()), OPENBLAS_NUM_THREADS="1", OMP_WAIT_POLICY="passive", GOMP_SPINCOUNT="0", KMP_BLOCKTIME="0")      # waiting threads sleep


class Model:
    """eps: material -> relative permittivity (complex); abc: outer boundary -> relative permittivity behind it; cu: boundary expression of
    all copper; ports: name -> coefficient function of the sheet current for 1 A (A/mm, from - to +); interface: name of the inner faces."""

    def __init__(self, mesh, eps, abc, cu, ports, rough=1.2, interface="interface"):
        self.mesh, self.eps, self.abc, self.cu, self.ports, self.rough, self.interface = mesh, eps, abc, cu, ports, rough, interface
        self.names = list(ports)

    def er(self, lossless=False):
        return self.mesh.MaterialCF({k: (v.real if lossless else v) for k, v in self.eps.items()})

    def zs(self, w):
        return (self.rough + 1j) * math.sqrt(w * MU0 / (2 * SIGMA))


class Solution:
    """z: open-circuit impedance matrices [ohm], one per frequency; x: field vectors of all ports at the first frequency."""

    def __init__(self, model, fes, freqs, z, recip):
        self.model, self.fes, self.freqs, self.z, self.recip = model, fes, freqs, z, recip
        self.x = np.fromfile(os.path.join(CACHE, "sys/x0.bin"), complex).reshape(len(model.names), fes.ndof)

    def y(self):
        return np.array([np.linalg.inv(q) for q in self.z])


def build_driver():
    os.makedirs(os.path.join(CACHE, "sys"), exist_ok=True)
    exe, src = os.path.join(CACHE, "mumps_ports"), os.path.join(HERE, "mumps_ports.c")
    if not os.path.exists(exe) or os.path.getmtime(exe) < os.path.getmtime(src):
        subprocess.run(["gcc", "-O3", "-mcpu=native", "-fopenmp", "-rdynamic", src, "-o", exe, f"-I{MUMPS}/include", f"-L{MUMPS}/lib", f"-Wl,-rpath,{MUMPS}/lib",
                        "-lzmumps_seq", "-lmumps_common_seq", "-lopenblas", "-lm"], check=True)
    return exe


def assemble(m):
    """K, M, S, B on one sparsity pattern (lower triangle) and the port vectors, written for mumps_ports."""
    tmp, mesh = os.path.join(CACHE, "sys"), m.mesh
    fes = ng.HCurl(mesh, order=2, complex=True, type1=True, autoupdate=False)
    u, v = fes.TnT()
    n = fes.ndof

    def lower(form):
        a = ng.BilinearForm(fes, symmetric=True)
        a += form
        a.Assemble()
        i, j, val = (np.asarray(q) for q in a.mat.COO())
        keep = i >= j
        key, val = i[keep].astype(np.int64) * n + j[keep], np.asarray(val[keep], complex)
        o = np.argsort(key)
        return key[o], val[o]

    key, kv = lower(curl(u) * curl(v) * dx + 0.0 * u * v * dx)
    used = np.zeros(n, bool)                                              # unknowns that touch no tetrahedron get a unit diagonal
    used[key // n] = used[key % n] = True
    k = np.flatnonzero(~used)
    key, kv = np.r_[key, k * n + k], np.r_[kv, np.ones(len(k), complex)]
    o = np.argsort(key)
    key, parts = key[o], {"K": kv[o]}
    nb = mesh.BoundaryCF({b: math.sqrt(e) for b, e in m.abc.items()}, default=0)
    for nm, form in (("M", m.er() * u * v * dx), ("S", u.Trace() * v.Trace() * ds(m.cu)), ("B", nb * u.Trace() * v.Trace() * ds("|".join(m.abc)))):
        k2, v2 = lower(form)
        at = np.minimum(np.searchsorted(key, k2), len(key) - 1)
        assert np.array_equal(key[at], k2), "sparsity patterns differ"
        parts[nm] = np.zeros(len(key), complex)
        parts[nm][at] = v2
    rhs = []
    for nm, cf in m.ports.items():
        b = ng.LinearForm(fes)
        b += cf * v.Trace() * ds(nm)
        b.Assemble()
        rhs.append(np.array(b.vec.FV().NumPy()).real.copy())
    put = lambda q, arr: arr.tofile(os.path.join(tmp, q + ".bin"))
    put("irn", (key // n + 1).astype(np.int32)); put("jcn", (key % n + 1).astype(np.int32)); put("rhs", np.array(rhs))
    for q, arr in parts.items():
        put(q, arr)
    return tmp, fes, len(key)


def solve(m, freqs, quiet=True):
    exe = build_driver()
    with ng.TaskManager():
        tmp, fes, nz = assemble(m)
    w = 2 * np.pi * np.array(freqs) * 1e9
    zs = np.array([m.zs(q) for q in w])
    np.stack([-(w / C0) ** 2 + 0j, 1j * w * MU0 / zs, 1j * w / C0], axis=1).tofile(os.path.join(tmp, "coef.bin"))
    np.array([fes.ndof, nz, len(m.names), len(freqs)], dtype=np.int64).tofile(os.path.join(tmp, "head.bin"))
    r = subprocess.run([exe, tmp, "0", str(MEM_MB)], capture_output=True, text=True, env=dict(os.environ, **THREADS))
    if r.returncode:
        raise RuntimeError("MUMPS failed:\n" + r.stdout[-1500:] + r.stderr[-1500:])
    if not quiet:
        print(r.stdout, end="", flush=True)
    q = np.fromfile(os.path.join(tmp, "zout.bin"), complex).reshape(len(freqs), len(m.names), len(m.names))
    z = 1j * w[:, None, None] * MU0 * q                                  # V = -b.E and E = -j w mu0 A^-1 b
    recip = max(np.abs(a - a.T).max() / np.abs(a).max() for a in z)
    return Solution(m, fes, freqs, (z + z.transpose(0, 2, 1)) / 2, recip)


def s50(z):
    i = np.eye(len(z))
    return np.linalg.solve((z + 50 * i).T, (z - 50 * i).T).T


def refine(sol, share=0.5):
    """Bisect once the tetrahedra that carry 'share' of the squared jump indicator (5 to 25 % of the mesh)."""
    m, mesh = sol.model, sol.model.mesh
    er, err = m.er(lossless=True), np.zeros(mesh.ne)
    with ng.TaskManager():
        e = ng.GridFunction(sol.fes, autoupdate=False)
        # 1 on the faces between two tetrahedra; 0 on outer faces, copper and port sheets (there a jump of H is the port current itself)
        fs = ng.FacetFESpace(mesh, order=0, autoupdate=False, dirichlet="|".join(b for b in set(mesh.GetBoundaries()) if b not in m.interface.split("|")))
        inner = ng.GridFunction(fs, autoupdate=False)
        inner.vec.FV().NumPy()[:] = np.array([float(q) for q in fs.FreeDofs()])
        nrm, size = ng.specialcf.normal(3), ng.specialcf.mesh_size
        sq = lambda c: ng.InnerProduct(c, c).real
        ce, de = curl(e), er * e
        jh, jd = ng.Cross(nrm, ce - ce.Other()), nrm * (de - de.Other())
        for xi in sol.x:
            e.vec.FV().NumPy()[:] = xi
            wh, we = ng.Integrate(sq(ce), mesh).real, ng.Integrate(er * sq(e), mesh).real
            err += np.array(ng.Integrate(inner * size / 2 * (sq(jh) / wh + sq(jd) / (er * we)) * dx(element_boundary=True), mesh, element_wise=True)).real
    o = np.argsort(-err)
    n = int(np.searchsorted(np.cumsum(err[o]), share * err.sum())) + 1
    mark = np.zeros(mesh.ne, bool)
    mark[o[:min(max(n, int(0.05 * mesh.ne)), int(0.25 * mesh.ne))]] = True
    for el in mesh.Elements(ng.VOL):
        mesh.SetRefinementFlag(el, bool(mark[el.nr]))
    for el in mesh.Elements(ng.BND):
        mesh.SetRefinementFlag(el, False)
    mesh.Refine(onlyonce=True)
    mesh.Curve(2)


def adapt(m, freqs, quantity, tol, max_pass=20, max_tets=260000):
    """Refine until quantity(solution) (array) moves by less than tol in two passes running. Returns the last solution and the history."""
    t0, last, good, hist = time.time(), None, 0, []
    for k in range(1, max_pass + 1):
        sol = solve(m, freqs)
        q = np.atleast_1d(quantity(sol))
        d = float(np.abs(q - last).max()) if last is not None else float("nan")
        last, good = q, good + 1 if d < tol else 0
        hist.append(dict(tets=m.mesh.ne, unknowns=sol.fes.ndof, change=d, reciprocity=float(sol.recip)))
        print(f"  pass {k}: {m.mesh.ne} tetrahedra, {sol.fes.ndof} unknowns, change {d:.2e} (limit {tol:.0e}), {time.time()-t0:.0f} s", flush=True)
        if good >= 2 or k == max_pass or m.mesh.ne > max_tets:
            break
        refine(sol)
    print("  adaption " + ("converged" if good >= 2 else "NOT CONVERGED"), flush=True)
    return sol, hist, good >= 2


def velocity(mesh, direction, moving, free="", amount=1.0):
    """Velocity field of one parameter: 'direction' times 'amount' (a number or a function of position, for example x/width for a change of
    width) on the boundaries 'moving', zero on all others, smooth between. Boundaries in 'free' are planes
    parallel to 'direction' in which the mesh may slide."""
    skip = set(free.split("|")) | {""}
    fes = ng.H1(mesh, order=1, autoupdate=False, dirichlet="|".join(b for b in set(mesh.GetBoundaries()) if b not in skip))
    u, v = fes.TnT()
    phi = ng.GridFunction(fes, autoupdate=False)
    phi.Set(mesh.BoundaryCF({b: amount for b in moving.split("|")}, default=0), definedon=mesh.Boundaries("|".join(b for b in set(mesh.GetBoundaries()) if b not in skip)))
    with ng.TaskManager():
        a = ng.BilinearForm(ng.grad(u) * ng.grad(v) / ng.specialcf.mesh_size**2 * dx).Assemble()        # stiff where the mesh is fine
        r = phi.vec.CreateVector()
        r.data = -a.mat * phi.vec
        phi.vec.data += a.mat.Inverse(fes.FreeDofs(), inverse="sparsecholesky") * r
    vec = ng.GridFunction(ng.VectorH1(mesh, order=1, autoupdate=False), autoupdate=False)
    for c, d in zip(vec.components, direction):
        c.vec.data = float(d) * phi.vec
    return vec


def morph(mesh, velocities, p):
    """Move the mesh by the sum of p_i times velocity i (p = 0: the mesh as built). Returns the smallest volume ratio of an element."""
    mesh.UnsetDeformation()
    d = ng.GridFunction(ng.VectorH1(mesh, order=1, autoupdate=False), autoupdate=False)
    d.vec[:] = 0
    for v, q in zip(velocities, np.atleast_1d(p)):
        d.vec.data += float(q) * v.vec
    ratio = min(ng.Integrate(ng.Det(ng.Id(3) + ng.Grad(d)), mesh, element_wise=True).NumPy() / ng.Integrate(ng.CF(1), mesh, element_wise=True).NumPy())
    if ratio < 0.2:
        raise RuntimeError(f"mesh motion too large: an element shrinks to {ratio:.2f} of its volume; build the mesh at a nearer point")
    mesh.SetDeformation(d)
    mesh._deformation_keep = d
    return float(ratio)


def shape_gradient(sol, velocities):
    """dZ/dp at the first frequency, one matrix per velocity [ohm per mm], on the mesh as it is now (moved or not)."""
    m, mesh = sol.model, sol.model.mesh
    w = 2 * math.pi * sol.freqs[0] * 1e9
    n, er = len(m.names), m.er()
    e = [ng.GridFunction(sol.fes, autoupdate=False) for _ in range(n)]
    for g, x in zip(e, sol.x):
        g.vec.FV().NumPy()[:] = x
    out = []
    with ng.TaskManager():
        for v in velocities:
            g = ng.Grad(v)
            s = g + g.trans
            t = ng.Trace(g) * ng.Id(3) - s                               # change of the mass term; the curl term changes by its negative
            gb = ng.Grad(v).Trace()
            tb = ng.Trace(gb) * ng.Id(3) - (gb + gb.trans)
            d = np.zeros((n, n), complex)
            for i in range(n):
                for j in range(i, n):
                    vol = ng.Integrate(-(t * curl(e[i])) * curl(e[j]) - (w / C0) ** 2 * er * ((t * e[i]) * e[j]), mesh)
                    srf = ng.Integrate((tb * e[i].Trace()) * e[j].Trace(), mesh, ng.BND, definedon=mesh.Boundaries(m.cu))
                    d[i, j] = d[j, i] = -1j * w * MU0 * (vol + 1j * w * MU0 / m.zs(w) * srf)
            out.append(d)
    return out


def newton(value_and_slope, target, p0, lo, hi, tol, max_iter=8):
    """Newton for one parameter with exact slopes, kept inside [lo, hi]. Returns p, the value and the history."""
    p, hist = p0, []
    for k in range(max_iter):
        q, dq = value_and_slope(p)
        hist.append((p, q, dq))
        print(f"    step {k}: p = {p:.5f}, value {q:.5f}, target {target:.5f}, slope {dq:.4f}", flush=True)
        if abs(q - target) < tol:
            return p, q, hist
        new = min(max(p - (q - target) / dq, lo), hi)
        if new == p:
            raise RuntimeError(f"target {target:.4f} is outside what p in [{lo}, {hi}] can reach (value {q:.4f} at the bound)")
        p = new
    raise RuntimeError("Newton did not converge")
