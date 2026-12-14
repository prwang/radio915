"""Stage 05 output network, 3D finite elements (PRD 05 task 05-EM-2): NGSolve, H(curl) elements of order 2.

Formulation (exp(+jwt), E in V/mm): curl curl E - k0^2 er (1 - j tand) E = -j w mu0 J, with
  copper, ground    surface impedance (rough + j) sqrt(w mu0 / 2 sigma); copper is 35 um thick and meshed as a hollow solid
  outer faces       first-order absorbing condition
  P2                matched annular sheet, eta0/sqrt(er): an exact match to the TEM wave of the coax
  ports             current sheet J = I/w along the port; the voltage is the mean over the port width of the line integral of E
All frequency dependence is in four scalars, so the matrices are assembled once. One factorisation per frequency serves all ports.
State: the mesh passes its checks and the matrices are assembled; no factorisation has finished, so `solve` is untested.

Steps (FEM runs: outside the 45 s limit of src/CLAUDE.md rule 1; meshes, matrices and solutions are kept in cache/):
  em.py mesh [size]               mesh and check of boundary areas
  em.py solve <GHz,GHz,...> [size]  one factorisation per frequency with parallel MUMPS (../../mumps_ports.c); stores Y of the 8 ports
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
SIZES = {"coarse": (0.28, 0.16, 2.5), "fine": (0.18, 0.11, 2.0)}             # copper, ports, air [mm]


def make_mesh(size):
    import ngsolve as ng
    from netgen.occ import OCCGeometry
    import stage05 as g
    t0 = time.time()
    os.chdir(os.path.join(g.ROOT, "prototypes"))
    lay = g.layout()
    shape, info = g.solid(lay)
    hc, hp, ha = SIZES[size]
    for f in shape.faces:
        if f.name == "cu":
            f.maxh = hc
        elif f.name in PORTS and f.name != "P2":
            f.maxh = hp
        elif f.name == "P2":
            f.maxh = 0.6
        elif f.name == "gnd":
            f.maxh = 1.5
    print(f"geometry {time.time()-t0:.1f} s", flush=True)
    with ng.TaskManager():
        m = OCCGeometry(shape).GenerateMesh(maxh=ha, grading=0.4)
    m.Save(os.path.join(HERE, f"cache/{size}.vol"))
    mesh = ng.Mesh(m)
    mesh.Curve(2)
    print(f"mesh {mesh.ne} tetrahedra, {mesh.nv} points, {time.time()-t0:.1f} s; materials {mesh.GetMaterials()}")
    areas = {b: ng.Integrate(1, mesh, ng.BND, definedon=mesh.Boundaries(b)) for b in sorted(set(mesh.GetBoundaries()))}
    for b, a in areas.items():
        print(f"  {b:10s} {a:9.4f} mm2")
    want = {n: sum(p.area for p, *_ in v) for n, v in lay["ports"].items()}
    want["P2"] = math.pi * (g.SHIELD_R**2 - g.PIN_R**2)
    top = lay["copper"].area
    side = lay["copper"].length * g.PAR["copper_mm"]
    print(f"  expected copper: at least {2*top + side + len(lay['vias'])*(math.pi*g.PAR['via_drill_mm']*g.H_SUB - 2*math.pi*(g.PAR['via_drill_mm']/2)**2*0.5):.3f} mm2 + coax pin")
    bad = [n for n, a in want.items() if abs(areas.get(n, 0) / a - 1) > 0.02]
    print("AREA CHECK " + ("PASS" if not bad else "FAIL " + str(bad)))
    json.dump(dict(ports={n: [(list(d), w) for _, d, w, _ in v] for n, v in lay["ports"].items()}, zc=info["zc"], ratio=g.SHIELD_R / g.PIN_R,
                   er_coax=g.COAX["er"], er=g.ER, tand=g.TAND, elements=mesh.ne, areas=areas), open(os.path.join(HERE, f"cache/{size}.json"), "w"), indent=1)


def assemble(size, order=2):
    """The four matrices on one sparsity pattern (lower triangle) and the port vectors, written for mumps_ports."""
    import ngsolve as ng
    from ngsolve import CF, BilinearForm, LinearForm, HCurl, curl, dx, ds, y, z
    t0 = time.time()
    meta = json.load(open(os.path.join(HERE, f"cache/{size}.json")))
    mesh = ng.Mesh(os.path.join(HERE, f"cache/{size}.vol"))
    mesh.Curve(2)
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

        key, kv = lower(curl(u) * curl(v) * dx + 0.0 * u * v * dx)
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
    tmp = os.path.join(HERE, f"cache/sys_{size}_{order}")
    os.makedirs(tmp, exist_ok=True)
    put = lambda n, arr: arr.tofile(os.path.join(tmp, n + ".bin"))
    put("irn", (key // fes.ndof + 1).astype(np.int32)); put("jcn", (key % fes.ndof + 1).astype(np.int32))
    for n, arr in parts.items():
        put(n, arr)
    put("rhs", np.array(rhs))
    print(f"{fes.ndof} unknowns, {len(key)} entries, assembled and written in {time.time()-t0:.1f} s", flush=True)
    return tmp, fes.ndof, len(key), meta


def solve(freqs, size, order=2, ranks=16, eps=1e-9):
    """Y of the 8 ports at each frequency [GHz]."""
    tmp, n, nz, meta = assemble(size, order)
    w = 2 * np.pi * np.array(freqs) * 1e9
    k0, zs = w / C0, (ROUGH + 1j) * np.sqrt(w * MU0 / (2 * SIGMA))
    np.stack([-k0**2 + 0j, 1j * w * MU0 / zs, 1j * k0], axis=1).tofile(os.path.join(tmp, "coef.bin"))
    np.array([n, nz, len(PORTS), len(freqs)], dtype=np.int64).tofile(os.path.join(tmp, "head.bin"))
    exe = os.path.join(HERE, "cache/mumps_ports")
    subprocess.run(["mpicc", "-O2", os.path.join(HERE, "../../mumps_ports.c"), "-o", exe, "-lzmumps", "-lmumps_common", "-lm"], check=True)
    t0 = time.time()
    subprocess.run(["mpirun", "--bind-to", "none", "-n", str(ranks), exe, tmp, str(eps)], check=True, env=dict(os.environ, OPENBLAS_NUM_THREADS=str(max(1, 32 // ranks)), OMP_NUM_THREADS="1"))
    q = np.fromfile(os.path.join(tmp, "zout.bin"), complex).reshape(len(freqs), len(PORTS), len(PORTS))
    z_coax = 376.730313 / math.sqrt(meta["er_coax"]) * math.log(meta["ratio"]) / (2 * math.pi)
    for k, f in enumerate(freqs):
        zl = 1j * w[k] * MU0 * q[k]                                # V = -b.E and E = -j w mu0 A^-1 b
        recip = np.abs(zl - zl.T).max() / np.abs(zl).max()
        ym = np.linalg.inv((zl + zl.T) / 2)
        ym[1, 1] -= 1 / z_coax                                     # remove the matched sheet of P2
        np.savez(os.path.join(HERE, f"cache/Y_{size}_{order}_{f:.4f}.npz"), f=f * 1e9, Y=ym, z_coax=z_coax, ndof=n, recip=recip)
        print(f"  {f} GHz: reciprocity error {recip:.1e}")
    print(f"solver {time.time()-t0:.1f} s for {len(freqs)} frequencies")


if __name__ == "__main__":
    size = next((a for a in sys.argv[1:] if a in SIZES), "coarse")
    if sys.argv[1] == "mesh":
        make_mesh(size)
    else:
        solve([float(a) for a in sys.argv[2].split(",")], size)
