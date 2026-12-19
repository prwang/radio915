"""Common finite element blocks for every 3D model of this project (NGSolve, first-kind Nedelec elements of order 2, MUMPS).

Model      mesh, materials, boundaries and lumped ports
solve      open-circuit impedance matrix of the ports, one factorisation per frequency
indicators estimated error of chosen quantities (goals) in every tetrahedron
adapt      solve, mark for the goals, split, until the estimated remaining error of a chosen quantity is below its limit
velocity   smooth motion of the mesh that belongs to one geometry parameter
shape_gradient   exact dZ/dp of the discrete model for such a motion, by the adjoint method. Z = c b'A^-1 b with A symmetric, so dZ_ij = -c x_i' (dA/dp) x_j: no
           further solution is needed, whatever the number of parameters. dA/dp follows from E and curl E transforming with the mesh (covariant and contravariant Piola maps)
morph      moves the mesh by p times its velocity; the next solve uses the moved mesh
newton     solves q(p) = target with that gradient

Units: mm, GHz at the interface; E in V/mm. exp(+jwt): curl curl E - k0^2 er E = -j w mu0 J; copper is a surface impedance on hollow solids;
outer faces carry a first-order absorbing condition; a port is a current sheet J = (unit vector)/(width), its voltage the mean line integral.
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
MUMPS, GEMMT, MEM_MB = os.path.expanduser("~/opt/mumps"), os.path.expanduser("~/opt/mumps-gemmt"), 45000                   # src/env/install-mumps.sh (METIS, OpenBLAS), src/env/build-mumps.sh (MUMPS); limit for MUMPS' own memory estimate
os.environ["PATH"] = os.path.expanduser("~/opt/ngsolve/bin") + os.pathsep + os.environ["PATH"]          # ngscxx, NGSolve's compiler for compiled()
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
    """z: open-circuit impedance matrices [ohm], one per frequency; x: field vectors A^-1 b, by frequency and port (None if not kept)."""

    def __init__(self, model, fes, freqs, z, recip, keep):
        self.model, self.fes, self.freqs, self.z, self.recip = model, fes, freqs, z, recip
        self.x = np.fromfile(os.path.join(CACHE, "sys/x.bin"), complex).reshape(len(freqs), len(model.names), fes.ndof) if keep else None

    def y(self):
        return np.array([np.linalg.inv(q) for q in self.z])


def build_driver():
    os.makedirs(os.path.join(CACHE, "sys"), exist_ok=True)
    exe, src = os.path.join(CACHE, "mumps_ports"), os.path.join(HERE, "mumps_ports.c")
    if not os.path.exists(exe) or os.path.getmtime(exe) < max(os.path.getmtime(q) for q in (src, os.path.join(HERE, "zgemm_split.h"))):
        own = [os.path.join(GEMMT, "lib", f) for f in ("libzmumps.a", "libmumps_common.a", "libpord.a", "libmpiseq.a")]     # by path: no other MUMPS can be linked
        missing = [f for f in own if not os.path.exists(f)]
        if missing:
            raise RuntimeError(f"MUMPS is not built: {missing}; run src/env/build-mumps.sh")
        subprocess.run(["gcc", "-O3", "-mcpu=native", "-fopenmp", "-rdynamic", src, "-o", exe, f"-I{MUMPS}/include", *own, f"-L{MUMPS}/lib", f"-Wl,-rpath,{MUMPS}/lib",
                        "-lmetis", "-lopenblas", "-lgfortran", "-lm"], check=True)
    return exe


def assemble(m, order=2):
    """K, M, S, B on one sparsity pattern (lower triangle, rows in order) and the port vectors, written for mumps_ports.
    NGSolve stores each matrix whole, by rows with sorted columns: K and M on the pattern of the volume, S and B on parts of it, placed by search."""
    tmp, mesh = os.path.join(CACHE, "sys"), m.mesh
    fes = ng.HCurl(mesh, order=order, complex=True, type1=True, autoupdate=False)
    u, v = fes.TnT()
    n = fes.ndof

    def stored(form):
        a = ng.BilinearForm(fes, symmetric=True)
        a += form
        with ng.TaskManager():
            a.Assemble()
        val, col, ptr = a.mat.CSR()                                       # views into the matrix: the form is returned too and kept while they are used
        return a, np.asarray(val), np.asarray(col), np.asarray(ptr)

    ka, kv, col, ptr = stored(curl(u) * curl(v) * dx)
    row = np.repeat(np.arange(n, dtype=col.dtype), np.diff(ptr).astype(np.int64))
    keep = col <= row
    key = row[keep] * np.uint64(n) + col[keep]
    kv = kv[keep]
    ma, mv, mcol, mptr = stored(m.er() * u * v * dx)
    if not (np.array_equal(ptr, mptr) and np.array_equal(col, mcol)):
        raise RuntimeError("K and M are stored on different patterns")
    mv = mv[keep]
    k = np.flatnonzero(np.diff(ptr) == 0).astype(key.dtype)                  # unknowns that touch no tetrahedron get a unit diagonal
    if len(k):
        at = np.searchsorted(key, k * np.uint64(n) + k)
        key, kv, mv = np.insert(key, at, k * np.uint64(n) + k), np.insert(kv, at, 1.0), np.insert(mv, at, 0.0)
    parts = {"K": kv, "M": mv}
    nb = mesh.BoundaryCF({b: math.sqrt(e) for b, e in m.abc.items()}, default=0)
    for nm, form in (("S", u.Trace() * v.Trace() * ds(m.cu)), ("B", nb * u.Trace() * v.Trace() * ds("|".join(m.abc)))):
        a2, v2, c2, p2 = stored(form)
        r2 = np.repeat(np.arange(n, dtype=c2.dtype), np.diff(p2).astype(np.int64))
        low = c2 <= r2
        k2 = r2[low] * np.uint64(n) + c2[low]
        at = np.searchsorted(key, k2)
        if not np.array_equal(key[np.minimum(at, len(key) - 1)], k2):
            raise RuntimeError(f"{nm} has entries outside the pattern of the volume")
        parts[nm] = np.zeros(len(key), complex)
        parts[nm][at] = v2[low]
    rhs = []
    for nm, cf in m.ports.items():
        b = ng.LinearForm(fes)
        b += cf * v.Trace() * ds(nm)
        b.Assemble()
        rhs.append(np.array(b.vec.FV().NumPy()).real.copy())
    put = lambda q, arr: arr.tofile(os.path.join(tmp, q + ".bin"))
    put("irn", (key // np.uint64(n) + 1).astype(np.int32)); put("jcn", (key % np.uint64(n) + 1).astype(np.int32)); put("rhs", np.array(rhs))
    for q, arr in parts.items():
        put(q, arr)
    return tmp, fes, len(key)

def solve(m, freqs, quiet=True, keep=True, order=2):
    exe = build_driver()
    with ng.TaskManager():
        tmp, fes, nz = assemble(m, order)
    w = 2 * np.pi * np.array(freqs) * 1e9
    zs = np.array([m.zs(q) for q in w])
    np.stack([-(w / C0) ** 2 + 0j, 1j * w * MU0 / zs, 1j * w / C0], axis=1).tofile(os.path.join(tmp, "coef.bin"))
    np.array([fes.ndof, nz, len(m.names), len(freqs)], dtype=np.int64).tofile(os.path.join(tmp, "head.bin"))
    r = subprocess.run([exe, tmp, "0", str(MEM_MB), str(int(keep))], capture_output=True, text=True, env=dict(os.environ, **THREADS))
    if r.returncode:
        raise RuntimeError("MUMPS failed:\n" + r.stdout[-1500:] + r.stderr[-1500:])
    if not quiet:
        print(r.stdout, end="", flush=True)
    q = np.fromfile(os.path.join(tmp, "zout.bin"), complex).reshape(len(freqs), len(m.names), len(m.names))
    z = 1j * w[:, None, None] * MU0 * q                                  # V = -b.E and E = -j w mu0 A^-1 b
    recip = max(np.abs(a - a.T).max() / np.abs(a).max() for a in z)
    return Solution(m, fes, freqs, (z + z.transpose(0, 2, 1)) / 2, recip, keep)


def solver_code():
    """What a solution depends on besides the model, for the keys of checkpoints (runs.py)."""
    return [solve, assemble, build_driver, Model.__init__, Model.er, Model.zs, (C0, MU0, SIGMA, MEM_MB, THREADS),
            os.path.join(HERE, "mumps_ports.c"), os.path.join(HERE, "zgemm_split.h")]


def mesh_arrays(mesh):
    """Points, elements and names of a mesh: its identity in the keys of checkpoints."""
    from edgesplit import Tets
    t = Tets(mesh)
    return dict(points=t.pts, tets=t.tet, regions=t.reg, faces=t.tri, face_nr=t.fac, names=(t.mats, t.faces))


def per_step(m, order=2):
    """Frequencies one checkpoint may hold on the mesh of m, so that a step takes about 100 s, inside the 2 minutes of src/CLAUDE.md rule 10: 7 frequencies
    took 80 s on 1.79 M unknowns (stage 05 alone, em.py) and 149 s on 3.73 M (lengths.py), about in proportion to the unknowns."""
    n = ng.HCurl(m.mesh, order=order, complex=True, type1=True, autoupdate=False).ndof
    return max(1, min(7, int(7 * 100 / (80 * n / 1.79e6))))


def stored_solve(run, name, m, freqs, inputs, code, order=2):
    """Impedances of solve(m, freqs) as checkpoints of run, per_step(m) frequencies each (inside the 2 minutes of src/CLAUDE.md rule 10): a part is read
    back if the mesh, inputs and code are those of a stored step. Returns z, recip and ndof."""
    code, mesh, parts, k = list(code) + solver_code(), mesh_arrays(m.mesh), [], per_step(m, order)
    for i in range(0, len(freqs), k):
        f = list(freqs[i:i + k])
        parts.append(run.step(f"{name}, {f[0]:g} to {f[-1]:g} GHz", code, dict(mesh=mesh, freqs=f, order=order, inputs=inputs),
                              lambda: (lambda s: dict(z=s.z, recip=s.recip, ndof=s.fes.ndof))(solve(m, f, keep=False, order=order))))
    return dict(z=np.concatenate([q["z"] for q in parts]), recip=max(q["recip"] for q in parts), ndof=parts[0]["ndof"])


def s50(z):
    i = np.eye(len(z))
    return np.linalg.solve((z + 50 * i).T, (z - 50 * i).T).T


def port_goals(sol):
    """Default goals: the impedance of every port, each to the same relative accuracy, at every frequency."""
    n = len(sol.model.names)
    return [(q, np.eye(n)[k], np.eye(n)[k], 0.01 * abs(z[k, k])) for q, z in enumerate(sol.z) for k in range(n)]


def thickness(mesh):
    """Smallest height of every tetrahedron."""
    m = mesh.ngmesh
    p = np.array([q.p for q in m.Points()])[np.array([[v.nr - 1 for v in e.vertices[:4]] for e in m.Elements3D()])]
    area = [np.linalg.norm(np.cross(p[:, b] - p[:, a], p[:, c] - p[:, a]), axis=1) / 2 for a, b, c in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3))]
    return np.abs(np.linalg.det(p[:, 1:] - p[:, :1])) / 2 / np.max(area, axis=0)


def compiled(cf):
    """cf as C++ code generated by NGSolve and compiled by its ngscxx, which goes through ccache: the same code text is compiled once (about 20 s for
    all integrands, the first time on a machine) and reused by every later pass (about 1 s). The integrands are complex, and so is every input
    (grid functions of complex spaces): NGSolve's code reads every input in the type of the result. src/env/ngsolve-simd-conj.patch supplies conj
    for its SIMD complex type."""
    if not os.path.exists("/usr/bin/ccache"):
        raise RuntimeError("ccache is missing (/usr/bin/ccache): every pass would compile its integrands again; install it with apt")
    return cf.Compile(realcompile=True, wait=True, maxderiv=0)


def indicators(sol, goals):
    """Estimated error of every goal in every tetrahedron, as a share of the goal's tolerance: array (goals, tetrahedra);
    and the tensor of the field gradients, summed over the goals, that says in which direction the fields change: (tetrahedra, 3, 3).

    A goal is (frequency number, i, j, tolerance): the quantity i' Z j with port currents i and j, for example the currents that flow with the
    attached circuit. Its error is the energy product of the errors of the two fields, so a tetrahedron counts with eta(E_i) eta(E_j):
      eta^2 = h^2 |curl curl E - k0^2 er E|^2 + h/2 |jump of n x curl E|^2 + k0^2 (h^2 |div er E|^2 + h/2 |jump of n . er E|^2) / er
    with h the smallest height of the tetrahedron, so that the estimate holds for thin elements along an edge;
    in the units of the system itself, so that magnetic and electric errors count as they enter Z. Jumps at port sheets, copper and outer faces are left out.
    The integrands are compiled once (compiled()); the frequency enters as a parameter, the field through the grid functions."""
    m, mesh = sol.model, sol.model.mesh
    er, eta, ten = m.er(lossless=True), {}, {}
    with ng.TaskManager():
        e = ng.GridFunction(sol.fes, autoupdate=False)
        p = sol.fes.globalorder
        ev = ng.GridFunction(ng.VectorL2(mesh, order=p, complex=True, autoupdate=False), autoupdate=False)
        hv = ng.GridFunction(ng.VectorL2(mesh, order=p - 1, complex=True, autoupdate=False), autoupdate=False)
        fs = ng.FacetFESpace(mesh, order=0, autoupdate=False, dirichlet="|".join(b for b in set(mesh.GetBoundaries()) if b not in m.interface.split("|")))
        fs = ng.FacetFESpace(mesh, order=0, complex=True, autoupdate=False, dirichlet=fs.dirichlet if False else "|".join(b for b in set(mesh.GetBoundaries()) if b not in m.interface.split("|")))
        inner = ng.GridFunction(fs, autoupdate=False)                     # complex, like every input of the compiled integrands
        inner.vec.FV().NumPy()[:] = np.array([float(q) for q in fs.FreeDofs()])
        nrm, size = ng.specialcf.normal(3), ng.GridFunction(ng.L2(mesh, order=0, complex=True, autoupdate=False), autoupdate=False)
        size.vec.FV().NumPy()[:] = thickness(mesh)
        k2 = ng.Parameter(0.0)
        sq = lambda c: ng.InnerProduct(c, c)                               # |c|^2, complex with zero imaginary part
        ce, de = curl(e), er * e
        g, dv = ng.Grad(hv), ng.Trace(ng.Grad(ev))
        ge = ng.Grad(ev)
        cc = ng.CF((g[2, 1] - g[1, 2], g[0, 2] - g[2, 0], g[1, 0] - g[0, 1]))
        volume = compiled(size**2 * (sq(cc - k2 * de) + k2 * er * sq(dv)))
        faces = compiled(inner * size / 2 * (sq(ng.Cross(nrm, ce - ce.Other())) + k2 / er * sq(nrm * (de - de.Other()))))
        t = lambda a, b: sum(g[c, a] * ng.Conj(g[c, b]) + k2 * er * ge[c, a] * ng.Conj(ge[c, b]) for c in range(3))
        r = lambda a, b: (t(a, b) + t(b, a)) / 2 if a != b else t(a, a)  # the real part of entry (a, b), as a complex number with zero imaginary part
        pairs = (((0, 0), (1, 1)), ((2, 2), (0, 1)), ((0, 2), (1, 2)))  # the six entries of the symmetric tensor, two in each complex integrand
        tensor = [compiled(r(*u) + 1j * r(*w)) for u, w in pairs]
        for q, i, j, _ in goals:
            for c in (i, j):
                key = (q, np.asarray(c, complex).tobytes())
                if key in eta:
                    continue
                k2.Set((2 * math.pi * sol.freqs[q] * 1e9 / C0) ** 2)
                e.vec.FV().NumPy()[:] = np.asarray(c, complex) @ sol.x[q]
                ev.Set(e); hv.Set(ce)
                v = np.array(ng.Integrate(volume * dx, mesh, element_wise=True)).real + np.array(ng.Integrate(faces * dx(element_boundary=True), mesh, element_wise=True)).real
                eta[key] = np.sqrt(np.abs(v))
                z = [np.array(ng.Integrate(q * dx, mesh, element_wise=True)) for q in tensor]
                (t00, t11), (t22, t01), (t02, t12) = ((q.real, q.imag) for q in z)
                ten[key] = np.stack([t00, t01, t02, t01, t11, t12, t02, t12, t22], axis=1).reshape(-1, 3, 3)
    out, t = [], 0
    for q, i, j, tol in goals:
        w = 2 * math.pi * sol.freqs[q] * 1e9
        out.append(w * MU0 / tol * eta[(q, np.asarray(i, complex).tobytes())] * eta[(q, np.asarray(j, complex).tobytes())])
        for c in (i, j):
            t = t + w * MU0 / tol * ten[(q, np.asarray(c, complex).tobytes())]
    return np.array(out), t


def tail(values):
    """Estimated remaining error: the changes of the last passes continued as a geometric series (ratio from the last two, at most 0.9)."""
    d = [np.abs(b - a) for a, b in zip(values[-3:-1], values[-2:])]
    r = np.clip(d[1] / np.maximum(d[0], 1e-30), 0.5, 0.9)
    return d[1] * r / (1 - r)


def adapt(m, freqs, quantity, tol, run, inputs, code=(), keep=None, order=2, max_pass=20, max_unknowns=1.5e6, goals=port_goals, circles=(), share=0.6,
          stretch=20.0, bias=0.2):
    """Refine for 'goals' by direction-aware edge splits (edgesplit.py) until the estimated remaining error of every entry of quantity(solution) is below
    tol in two passes running. Every goal has the same weight in the marking. circles: round walls (x, y, radius) of the geometry. m.mesh is
    replaced by flat meshes. Returns the last solution (impedances only), the history and whether it converged.
    Every pass is a checkpoint of run (runs.py), keyed by the start mesh, inputs (what else defines the model), code (the caller's functions and
    files) and the pass before: a run that stopped resumes after its last stored pass. keep: lists of the caller (filled by quantity) that are stored
    with each pass and put back on resuming."""
    from edgesplit import Tets
    t0, keep = time.time(), keep or {}
    cells = Tets(m.mesh)
    cells.round_walls(circles)
    m.mesh = cells.mesh()
    state = dict(vals=[], hist=[], good=0)
    prev = dict(points=cells.pts, tets=cells.tet, faces=cells.tri, inputs=inputs, freqs=freqs, tol=tol, order=order, settings=(max_pass, max_unknowns, share, stretch, bias))
    code = list(code) + solver_code() + [compiled, indicators, adapt, os.path.join(HERE, "edgesplit.py")]
    for k in range(1, max_pass + 1):
        def one_pass():
            sol = solve(m, freqs, order=order)
            vals = state["vals"] + [np.atleast_1d(quantity(sol))]
            change = float(np.abs(vals[-1] - vals[-2]).max()) if k > 1 else float("nan")
            left = float(tail(vals).max()) if k > 2 else float("nan")
            good = state["good"] + 1 if left < tol else 0
            h = dict(tets=m.mesh.ne, unknowns=sol.fes.ndof, change=change, remaining=left, reciprocity=float(sol.recip))
            print(f"  pass {k}: {m.mesh.ne} tetrahedra, {sol.fes.ndof} unknowns, change {change:.2e}, estimated remaining error {left:.2e} (limit {tol:.0e}), {time.time()-t0:.0f} s", flush=True)
            last = good >= 2 or k == max_pass or sol.fes.ndof > max_unknowns
            out = dict(mesh=m.mesh, z=sol.z, recip=float(sol.recip), ndof=sol.fes.ndof, vals=np.array(vals), hist=state["hist"] + [h], good=good, last=last,
                       **{"keep_" + n: np.array(v) for n, v in keep.items()})
            if not last:
                cells = Tets(m.mesh)
                err, tensor = indicators(sol, goals(sol))
                cells.split((err / err.sum(axis=1)[:, None]).sum(axis=0), tensor, share, stretch, bias)
                out["next"] = cells.mesh()
            return out
        r = run.step(f"adaption pass {k}", code, prev, one_pass)
        prev = r.key
        state.update(vals=list(r["vals"]), hist=r["hist"], good=r["good"])
        for n, v in keep.items():
            v[:] = list(r["keep_" + n])
        m.mesh = r["mesh"]
        sol = Solution(m, ng.HCurl(m.mesh, order=order, complex=True, type1=True, autoupdate=False), freqs, r["z"], r["recip"], False)
        if r["last"]:
            break
        m.mesh = r["next"]
    print("  adaption " + ("converged" if state["good"] >= 2 else "NOT CONVERGED"), flush=True)
    return sol, state["hist"], state["good"] >= 2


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


def displacement(mesh, velocities, p):
    """The sum of p_i times velocity i as one VectorH1 field."""
    d = ng.GridFunction(ng.VectorH1(mesh, order=1, autoupdate=False), autoupdate=False)
    d.vec[:] = 0
    for v, q in zip(velocities, np.atleast_1d(p)):
        d.vec.data += float(q) * v.vec
    return d


def volume_ratio(mesh, velocities, p):
    """Smallest volume ratio of an element after moving the mesh as built by p (below 0: an element turns inside out)."""
    mesh.UnsetDeformation()
    d = displacement(mesh, velocities, p)
    return float(min(ng.Integrate(ng.Det(ng.Id(3) + ng.Grad(d)), mesh, element_wise=True).NumPy() / ng.Integrate(ng.CF(1), mesh, element_wise=True).NumPy()))


def morph(mesh, velocities, p):
    """Move the mesh by the sum of p_i times velocity i (p = 0: the mesh as built). Returns the smallest volume ratio of an element."""
    ratio = volume_ratio(mesh, velocities, p)
    if ratio < 0.2:
        raise RuntimeError(f"mesh motion too large: an element shrinks to {ratio:.2f} of its volume; build the mesh at a nearer point")
    d = displacement(mesh, velocities, p)
    mesh.SetDeformation(d)
    mesh._deformation_keep = d
    return ratio


def shape_gradient(sol, velocities):
    """dZ/dp at every frequency of sol, array [frequency, velocity, port, port] [ohm per mm], on the mesh as it is now (moved or not); sol must keep x.
    Adjoint method: A is complex-symmetric and Z = c b'A^-1 b, so the port solutions x are their own adjoints and dZ_ij = -c x_i' (dA/dp) x_j. A velocity
    costs four sparse assemblies (curl, mass, copper and absorbing-boundary terms of dA/dp, the same at every frequency) and products with x; no solution
    of a system. The absorbing-boundary term counts where copper and its port sheets slide along the outer wall (a DC feed continued to the edge of the
    region moving with its part). dA/dp is zero where the motion is rigid or zero, so it is assembled only on the elements where the velocity varies."""
    import scipy.sparse as sp
    m, mesh, fes = sol.model, sol.model.mesh, sol.fes
    u, v = fes.TnT()
    w = 2 * np.pi * np.array(sol.freqs) * 1e9
    x = sol.x.reshape(-1, fes.ndof)                                       # all frequencies and ports
    nf, n = len(w), len(m.names)
    nb = mesh.BoundaryCF({b: math.sqrt(e) for b, e in m.abc.items()}, default=0)
    cells = {k: (list(mesh.Elements(k)), np.array([[q.nr for q in e.vertices] for e in mesh.Elements(k)])) for k in (ng.VOL, ng.BND)}
    out = np.zeros((nf, len(velocities), n, n), complex)
    for iv, vel in enumerate(velocities):
        nodal = np.stack([c.vec.FV().NumPy()[:mesh.nv] for c in vel.components])
        marked, dofs = {}, []
        for k, (el, idx) in cells.items():
            on = np.flatnonzero(np.ptp(nodal[:, idx], axis=2).max(axis=0) > 0)
            marked[k] = ng.BitArray(len(el))
            marked[k][:] = False
            for i in on:
                marked[k][int(i)] = True
                dofs += fes.GetDofNrs(el[i])
        dofs = np.unique(dofs)
        g = ng.Grad(vel)
        t = ng.Trace(g) * ng.Id(3) - (g + g.trans)                       # change of the mass term; the curl term changes by its negative
        gb = ng.Grad(vel).Trace()
        tb = ng.Trace(gb) * ng.Id(3) - (gb + gb.trans)
        xs = x[:, dofs]
        terms = []
        for form in (-(t * curl(u)) * curl(v) * dx(definedonelements=marked[ng.VOL]), m.er() * (t * u) * v * dx(definedonelements=marked[ng.VOL]),
                     (tb * u.Trace()) * v.Trace() * ds(m.cu, definedonelements=marked[ng.BND]),
                     nb * (tb * u.Trace()) * v.Trace() * ds("|".join(m.abc), definedonelements=marked[ng.BND])):
            a = ng.BilinearForm(fes)
            a += form
            with ng.TaskManager():
                a.Assemble()
            val, col, ptr = a.mat.CSR()
            d = sp.csr_matrix((np.asarray(val), np.asarray(col), np.asarray(ptr)), shape=(fes.ndof, fes.ndof))[dofs][:, dofs]
            del a
            pq = (xs @ (d @ xs.T)).reshape(nf, n, nf, n)
            terms.append(np.array([pq[q, :, q, :] for q in range(nf)]))
        for q, wq in enumerate(w):
            out[q, iv] = -1j * wq * MU0 * (terms[0][q] - (wq / C0) ** 2 * terms[1][q] + 1j * wq * MU0 / m.zs(wq) * terms[2][q]
                                         + 1j * wq / C0 * terms[3][q])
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
