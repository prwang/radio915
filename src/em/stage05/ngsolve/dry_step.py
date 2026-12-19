"""The field step of lengths.py on a stored field run, without a field solution: what the next step would do and predict (lengths.plan and its report).

Data, read only from a runs database (runs.py; src/em/cache of the worktree that made the run, given as the argument): the last finished lengths
run's 21-port Z and its adjoint gradient dZ/dp at the 21 frequencies ("solution and adjoint gradient" steps, at that run's start point) and the
21-port Z of the mesh built and adapted at its step ("solution at the step"). The step is planned from the second: the stored design now (the trims
the run adopted, lengths.START, and the stored capacitors, lengths.C_START), with the gradient of the first, one step old (the field step makes it
anew at its start point). Checks before the plan: the run's start Z against results/final_stage_Y.npz when that file is the run's start point,
and the run's step against the stored trims.
Writes nothing but its report (stdout). Run: timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python dry_step.py /path/to/src/em
"""
import json, os, sqlite3, sys, time
import numpy as np
import jax.numpy as jnp
import lengths as L
from network import HERE

nw = L.nw


def stored(em_dir):
    """Z, dZ at the start point of the last finished lengths run and Z at its step, from the runs database in em_dir/cache."""
    c = sqlite3.connect(f"file:{os.path.join(em_dir, 'cache/runs.sqlite')}?mode=ro", uri=True)
    run = c.execute("select id from runs where program='lengths' and status='done' order by id desc limit 1").fetchone()[0]
    keys = c.execute("select s.key, s.name from uses u join steps s on s.key = u.key where u.run = ? order by u.at", (run,)).fetchall()
    load = lambda k: np.load(os.path.join(em_dir, "cache/runs", k, "arrays.npz"))
    grad = [load(k) for k, n in keys if n.startswith("solution and adjoint gradient")]
    at = [load(k) for k, n in keys if n.startswith("solution at the step")]
    return run, np.concatenate([q["z"] for q in grad]), np.concatenate([q["dz"] for q in grad]), np.concatenate([q["z"] for q in at])


if __name__ == "__main__":
    t0 = time.time()
    run, z0, dz, z1 = stored(sys.argv[1])
    assert z0.shape == z1.shape == (len(L.FREQ), len(nw.PORTS), len(nw.PORTS)) and dz.shape[1] == L.N, "the stored run is not of this model"
    y = np.load(os.path.join(HERE, "results/final_stage_Y.npz"))
    zy = np.array([np.linalg.inv(y["Y"][int(np.argmin(np.abs(y["f"] - f * 1e9)))]) for f in L.FREQ])
    res = json.load(open(os.path.join(HERE, "results/lengths.json")))
    print(f"Lengths run {run}: start Z against results/final_stage_Y.npz, largest relative difference {np.abs(zy - z0).max() / np.abs(z0).max():.1e}; "
          f"the run's step against the stored trims, largest difference "
          f"{max(abs(res['point_mm'][n] - v) for n, v in zip(L.NAMES.values(), L.START)):.1e} mm")
    lo, hi, why = L.ranges()
    print("Ranges of the lengths (mm): " + ", ".join(f"{n} {a:+.3f}..{b:+.3f}" for n, a, b in zip(L.NAMES.values(), lo, hi)))
    print("Capacitors (pF): " + ", ".join(f"{n} {c:g} ({a:g} to {b:g})" for n, c, a, b in zip(L.CAPS, L.C_START, L.C_LO, L.C_HI)))
    xu, xc, xs, log = L.plan(z1, dz, lo, hi)
    lin = lambda x: np.asarray(L.lin(jnp.asarray(z1), jnp.asarray(dz), jnp.asarray(x[:L.N])))
    cap = lambda x: np.asarray(L.caps(jnp.asarray(x)))
    print("\nStep without bounds (lengths inside +-2 mm, capacitors continuous): " + L.steps_line(xu))
    print("Step inside the ranges, capacitors continuous: " + L.steps_line(xc))
    print("Standard capacitors, one at a time: " + "; ".join(f"{n} {a:.3f} -> {b:g} pF" for n, a, b in log))
    print("Step: " + L.steps_line(xs))
    _, bad, size, fits = L.geometry(xs[:L.N])
    print(f"Layout at the step: {'no clearance violation' if not bad else 'VIOLATION'}, stage 05 {size[0][0]:.2f} x {size[0][1]:.2f} mm, both stages "
          f"{size[1][0]:.2f} x {size[1][1]:.2f} mm")
    L.report([("stored design (field)", z1, L.C_START), ("step, predicted", lin(xs), cap(xs)), ("capacitors continuous, predicted", lin(xc), cap(xc)),
              ("without bounds, predicted", lin(xu), cap(xu))])
    print(f"\nWhole run {time.time() - t0:.0f} s")
