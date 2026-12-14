"""Stage 05 output network, 3D finite elements (PRD 05 task 05-EM-2): NGSolve, H(curl) elements of order 2.

Formulation (exp(+jwt), E in V/mm): curl curl E - k0^2 er (1 - j tand) E = -j w mu0 J, with
  copper, ground    surface impedance (rough + j) sqrt(w mu0 / 2 sigma); copper is 35 um thick and meshed as a hollow solid
  outer faces       first-order absorbing condition
  P2                matched annular sheet, eta0/sqrt(er): an exact match to the TEM wave of the coax
  ports             current sheet J = I/w along the port; the voltage is the mean over the port width of the line integral of E
All frequency dependence is in four scalars, so the matrices are assembled once. One factorisation per frequency serves all ports.

Mesh: adaptive, as in HFSS. The start mesh has no size limit except what the geometry forces. Each pass solves all 8 ports at the adaption
frequencies, estimates the error of every tetrahedron, bisects the worst ones, and stops when no entry of the 8-port S matrix
(50 ohm) moves by more than DS_MAX in two passes running. Error indicator: jumps of tangential curl E and normal er E across the faces between tetrahedra, weighted by the element
size and divided by the field energy of each port, summed over the ports. Port sheets are left out: the jump there is the port current.
A frequency sweep on the final mesh follows.

Run (FEM: outside the 45 s limit of src/CLAUDE.md rule 1):  em.py            needs about 1 GB on disk in cache/; look at the pictures of render.py first
MUMPS stops before factorising if its own memory estimate is above MEM_MB.
"""
import json
import math
import os
import subprocess
import sys
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../../../geometry"))
os.makedirs(os.path.join(HERE, "cache"), exist_ok=True)
PORTS = ["P1", "P2", "CH", "C2", "C3", "C4", "CB", "CBY"]
C0, MU0, SIGMA, ROUGH = 299.792458e9, 4e-10 * math.pi, 5.8e4, 1.2          # mm units: mm/s, H/mm, S/mm
TAG, MEM_MB, RANKS = "adaptive", 20000, 8
F_ADAPT, DS_MAX, MAX_PASS, MAX_TETS, SHARE = [0.915, 2.745], 0.01, 20, 260000, 0.5      # SHARE: part of the squared error carried by the refined tetrahedra
F_SWEEP = [0.5, 0.7, 0.85, 0.902, 0.915, 0.928, 1.0, 1.2, 1.5, 1.83, 2.2, 2.745, 3.2, 3.66, 4.1, 4.575, 5.0, 5.49, 6.0, 6.405]


def start_mesh():
    import ngsolve as ng
    from netgen.occ import OCCGeometry
    import stage05 as g
    os.chdir(os.path.join(g.ROOT, "prototypes"))
    lay = g.layout()
    shape, info = g.solid(lay)
    geo = OCCGeometry(shape)
    with ng.TaskManager():
        mesh = ng.Mesh(geo.GenerateMesh(maxh=15, grading=0.9, curvaturesafety=1.0, segmentsperedge=0.3))
    mesh.Curve(2)
    want = {n: sum(p.area for p, *_ in v) for n, v in lay["ports"].items()}
    want["P2"] = math.pi * (g.SHIELD_R**2 - g.PIN_R**2)
    got = {n: ng.Integrate(1, mesh, ng.BND, definedon=mesh.Boundaries(n)) for n in want}
    # bare laminate surface: everything at z = 0 that is neither copper nor a port sheet
    foot = (lay["x_edge"] - info["x0"]) * (info["y1"] - info["y0"])
    want["bare laminate"] = foot - lay["copper"].area - sum(p.area for v in lay["ports"].values() for p, *_ in v)
    got["bare laminate"] = ng.Integrate(ng.IfPos(1e-6 - ng.z * ng.z, 1, 0), mesh, ng.BND, definedon=mesh.Boundaries("interface"))
    print(f"bare laminate at z = 0: {got['bare laminate']:.4f} mm2, expected {want['bare laminate']:.4f} mm2")
    bad = [n for n in want if abs(got[n] - want[n]) > (0.01 if n == "bare laminate" else 0.02 * want[n])]
    print(f"start mesh: {mesh.ne} tetrahedra; port and laminate areas " + ("PASS" if not bad else f"FAIL {bad}"), flush=True)
    if bad:
        sys.exit(1)
    meta = dict(ports={n: [(list(d), w) for _, d, w, _ in v] for n, v in lay["ports"].items()}, zc=info["zc"], ratio=g.SHIELD_R / g.PIN_R, er_coax=g.COAX["er"], er=g.ER, tand=g.TAND)
    return mesh, meta


def assemble(mesh, meta, order=2):
    """The four matrices on one sparsity pattern (lower triangle) and the port vectors, written for mumps_ports."""
    import ngsolve as ng
    from ngsolve import CF, BilinearForm, LinearForm, HCurl, curl, dx, ds, y, z
    t0 = time.time()
    er = mesh.MaterialCF({"air": 1.0, "sub": meta["er"] * (1 - 1j * meta["tand"]), "ptfe": meta["er_coax"]})
    nb = mesh.BoundaryCF({"abc_air": 1.0, "abc_sub": math.sqrt(meta["er"]), "P2": math.sqrt(meta["er_coax"])}, default=0)
    with ng.TaskManager():
        fes = HCurl(mesh, order=order, complex=True, type1=True)          # first-kind Nedelec elements
        u, v = fes.TnT()

        def lower(integrand):
            a = BilinearForm(fes, symmetric=True)
            a += integrand
            a.Assemble()
            i, j, val = (np.asarray(q) for q in a.mat.COO())
            keep = i >= j
            i, j, val = i[keep].astype(np.int64), j[keep].astype(np.int64), np.asarray(val[keep], complex)
            key = i * fes.ndof + j
            o = np.argsort(key)
            return key[o], val[o]

        def add_unused(key, val):
            """Unknowns on the part of the flange sheet that lies inside the pin touch no tetrahedron: give them a unit diagonal."""
            n = fes.ndof
            used = np.zeros(n, bool)
            used[key // n] = used[key % n] = True
            k = np.flatnonzero(~used)
            key, val = np.r_[key, k * n + k], np.r_[val, np.ones(len(k), complex)]
            o = np.argsort(key)
            return key[o], val[o]

        key, kv = add_unused(*lower(curl(u) * curl(v) * dx + 0.0 * u * v * dx))
        parts = {"K": kv}
        for nm, form in (("M", er * u * v * dx), ("S", u.Trace() * v.Trace() * ds("cu|gnd|body")), ("B", nb * u.Trace() * v.Trace() * ds("abc_air|abc_sub|P2"))):
            k2, v2 = lower(form)
            at = np.searchsorted(key, k2)
            assert np.array_equal(key[np.minimum(at, len(key) - 1)], k2), "patterns differ"
            full = np.zeros(len(key), complex)
            full[at] = v2
            parts[nm] = full
        rhs = []
        for nm in PORTS:
            b = LinearForm(fes)
            if nm == "P2":                                         # 1 A, from shield (-) to pin (+)
                r2 = y * y + (z - meta["zc"]) ** 2
                b += CF((0, -y, -(z - meta["zc"]))) / (2 * math.pi * r2) * v.Trace() * ds("P2")
            else:
                prt = meta["ports"][nm]
                wt = sum(p[1] for p in prt)
                (dxx, d0), d1 = prt[0][0], prt[-1][0][1]
                b += CF((dxx / wt, (ng.IfPos(y, d0, d1) if len(prt) > 1 else d0) / wt, 0)) * v.Trace() * ds(nm)
            b.Assemble()
            rhs.append(np.array(b.vec.FV().NumPy()).real.copy())
    tmp = os.path.join(HERE, "cache/sys")
    os.makedirs(tmp, exist_ok=True)
    put = lambda n, arr: arr.tofile(os.path.join(tmp, n + ".bin"))
    put("irn", (key // fes.ndof + 1).astype(np.int32)); put("jcn", (key % fes.ndof + 1).astype(np.int32))
    for n, arr in parts.items():
        put(n, arr)
    put("rhs", np.array(rhs))
    print(f"{fes.ndof} unknowns, {len(key)} entries, assembled and written in {time.time()-t0:.1f} s", flush=True)
    return tmp, fes, len(key)


def solve(mesh, meta, freqs, eps=0.0):
    """Y of the 8 ports at each frequency [GHz], and the finite element space."""
    tmp, fes, nz = assemble(mesh, meta)
    w = 2 * np.pi * np.array(freqs) * 1e9
    k0, zs = w / C0, (ROUGH + 1j) * np.sqrt(w * MU0 / (2 * SIGMA))
    np.stack([-k0**2 + 0j, 1j * w * MU0 / zs, 1j * k0], axis=1).tofile(os.path.join(tmp, "coef.bin"))
    np.array([fes.ndof, nz, len(PORTS), len(freqs)], dtype=np.int64).tofile(os.path.join(tmp, "head.bin"))
    subprocess.run(["mpirun", "--bind-to", "none", "-n", str(RANKS), os.path.join(HERE, "cache/mumps_ports"), tmp, str(eps), str(MEM_MB)], check=True,
                   env=dict(os.environ, OPENBLAS_NUM_THREADS=str(32 // RANKS), OMP_NUM_THREADS="1"))
    q = np.fromfile(os.path.join(tmp, "zout.bin"), complex).reshape(len(freqs), len(PORTS), len(PORTS))
    zl = 1j * w[:, None, None] * MU0 * q                             # V = -b.E and E = -j w mu0 A^-1 b
    recip = max(np.abs(z - z.T).max() / np.abs(z).max() for z in zl)
    y = np.array([np.linalg.inv((z + z.T) / 2) for z in zl])
    y[:, 1, 1] -= 1 / coax_z0(meta)                                  # remove the matched sheet of P2
    return y, fes, recip


def coax_z0(meta):
    return 376.730313 / math.sqrt(meta["er_coax"]) * math.log(meta["ratio"]) / (2 * math.pi)


def s50(y):
    i = np.eye(len(y))
    return np.linalg.solve(i + 50 * y, i - 50 * y)


def refine(mesh, meta, fes):
    """Mark and bisect the tetrahedra that carry SHARE of the squared error at the first adaption frequency."""
    import ngsolve as ng
    k0 = 2 * math.pi * F_ADAPT[0] * 1e9 / C0
    er = mesh.MaterialCF({"air": 1.0, "sub": meta["er"], "ptfe": meta["er_coax"]})
    x = np.fromfile(os.path.join(HERE, "cache/sys/x0.bin"), complex).reshape(len(PORTS), fes.ndof)
    err = np.zeros(mesh.ne)
    with ng.TaskManager():
        e = ng.GridFunction(fes)
        # 1 on the faces between two tetrahedra; 0 on outer faces, copper and port sheets (there a jump of H is the port current itself)
        fs = ng.FacetFESpace(mesh, order=0, dirichlet="|".join(b for b in set(mesh.GetBoundaries()) if b != "interface"))
        inner = ng.GridFunction(fs)
        inner.vec.FV().NumPy()[:] = np.array([float(q) for q in fs.FreeDofs()])
        nrm, size = ng.specialcf.normal(3), ng.specialcf.mesh_size
        sq = lambda c: ng.InnerProduct(c, c).real
        ce, de = ng.curl(e), er * e
        jh, jd = ng.Cross(nrm, ce - ce.Other()), nrm * (de - de.Other())
        for xi in x:
            e.vec.FV().NumPy()[:] = xi
            wh, we = ng.Integrate(sq(ce), mesh).real, ng.Integrate(er * sq(e), mesh).real
            err += np.array(ng.Integrate(inner * size / 2 * (sq(jh) / wh + sq(jd) / (er * we)) * ng.dx(element_boundary=True), mesh, element_wise=True)).real
    o = np.argsort(-err)
    n = int(np.searchsorted(np.cumsum(err[o]), SHARE * err.sum())) + 1
    n = min(max(n, int(0.05 * mesh.ne)), int(0.25 * mesh.ne))
    mark = np.zeros(mesh.ne, bool)
    mark[o[:n]] = True
    for el in mesh.Elements(ng.VOL):
        mesh.SetRefinementFlag(el, bool(mark[el.nr]))
    for el in mesh.Elements(ng.BND):
        mesh.SetRefinementFlag(el, False)
    mesh.Refine(onlyonce=True)
    mesh.Curve(2)
    return math.sqrt(err.sum() / (2 * len(PORTS))), n


def main():
    t0 = time.time()
    subprocess.run(["mpicc", "-O2", os.path.join(HERE, "../../mumps_ports.c"), "-o", os.path.join(HERE, "cache/mumps_ports"), "-lzmumps", "-lmumps_common", "-lm"], check=True)
    mesh, meta = start_mesh()
    hist, last, good = [], None, 0
    for k in range(1, MAX_PASS + 1):
        y, fes, recip = solve(mesh, meta, F_ADAPT)
        s = np.array([s50(q) for q in y])
        ds = float(np.abs(s - last).max()) if last is not None else float("nan")
        last, good = s, good + 1 if ds < DS_MAX else 0
        hist.append(dict(tets=mesh.ne, unknowns=fes.ndof, delta_s=ds, reciprocity=float(recip), s=[[[c.real, c.imag] for c in q.ravel()] for q in s]))
        print(f"PASS {k}: {mesh.ne} tetrahedra, {fes.ndof} unknowns, largest change of S {ds:.4f}, reciprocity {recip:.0e}, {time.time()-t0:.0f} s", flush=True)
        if good >= 2 or k == MAX_PASS or mesh.ne > MAX_TETS:
            break
        err, n = refine(mesh, meta, fes)
        hist[-1]["error"] = err
        print(f"  jump indicator {err:.3f}; {n} tetrahedra marked", flush=True)
    print("ADAPTION " + ("CONVERGED" if good >= 2 else "NOT CONVERGED"), flush=True)
    mesh.ngmesh.Save(os.path.join(HERE, f"cache/{TAG}.vol"))
    y, fes, recip = solve(mesh, meta, F_SWEEP)
    np.savez_compressed(os.path.join(HERE, "results/stage05_8port_Y.npz"), f=np.array(F_SWEEP) * 1e9, Y=y, ports=PORTS, z_coax=coax_z0(meta), ndof=fes.ndof, tets=mesh.ne, recip=recip)
    json.dump(dict(f_adapt_ghz=F_ADAPT, ds_max=DS_MAX, converged=good >= 2, passes=hist, seconds=time.time() - t0), open(os.path.join(HERE, "results/adaption.json"), "w"), indent=1)
    print(f"whole run {time.time()-t0:.0f} s")


if __name__ == "__main__":
    main()
