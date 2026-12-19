"""Test of the standard capacitor values of the field step (lengths.snap) without a field solution, on the synthetic 21-port of synthetic.py.

From the synthetic 21-port at the design (the circuit models' lengths; the synthetic's common source inductance 1e-15 H as in test_step.py) with the
capacitors moved off their stocked values to C_OFF, as a step with continuous capacitors leaves them, snap(): one capacitor at a time, the one
nearest to a stocked value first, at its nearest stocked value, every other unknown (the lengths inside their ranges, the capacitors not yet fixed)
re-optimised, Z linear in the lengths; the other neighbour too if the conditions are not met. Then the synthetic 21-port rebuilt at the step with its
capacitors. (lengths.plan starts snap from its step with continuous capacitors, which test_step.py tests; starting from C_OFF keeps this test inside
its 45 s.)
Passes if every capacitor ends on a value of its stock (lengths.STOCK: inside the design programs' bounds), the first one fixed is the one nearest to
its stock at the start, the lengths were re-optimised (they moved), the step has no more violation than the start, prediction and rebuilt 21-port
agree (violation within a tenth of the predicted plus 1e-4, power from the cell within 0.5 mW), the layout check passes, and the rebuilt step is
adopted against the start point. Whether standard values can meet every condition depends on the start; the test reports it.
Run: timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python test_snap.py
"""
import math, sys, time
import numpy as np
import jax
import jax.numpy as jnp
import lengths as L
from test_step import field_like

C_OFF = np.array([2.85, 1.72, 2.33, 1.91, 40.0, 52.5, 64.0])           # pF, CAPS order: each between two stocked values, nearer to one

if __name__ == "__main__":
    t0 = time.time()
    z = np.asarray(field_like(jnp.zeros(L.N)))
    dz = np.moveaxis(np.asarray(jax.jacfwd(field_like)(jnp.zeros(L.N))), -1, 1)
    lo, hi, _ = L.ranges()
    x0, c0 = np.r_[np.zeros(L.N), np.log(C_OFF / L.C_START)], C_OFF
    t1 = time.time()
    xs, log = L.snap(z, dz, x0, lo, hi)
    p, cs = xs[:L.N], np.asarray(L.caps(jnp.asarray(xs)))
    print("standard values one at a time (name: value when fixed -> taken, pF): " + "; ".join(f"{n} {a:.3f} -> {b:g}" for n, a, b in log) + f" ({time.time() - t1:.1f} s)")
    print("step taken: " + L.steps_line(xs))
    stocked = all(any(abs(q - v) < 1e-9 for v in L.STOCK[n]) for n, q in zip(L.CAPS, cs))
    first = L.CAPS[int(np.argmin([min(abs(math.log(v / c)) for v in L.STOCK[n]) for n, c in zip(L.CAPS, c0)]))] == log[0][0]
    moved = np.abs(p).max() > 1e-3
    _, bad, size, fits = L.geometry(p)
    zp = np.asarray(L.lin(jnp.asarray(z), jnp.asarray(dz), jnp.asarray(p)))
    zr = np.asarray(field_like(jnp.asarray(p)))
    zs = [("start point, capacitors C_OFF", z, C_OFF), ("step, predicted", zp, cs), ("step, synthetic 21-port rebuilt", zr, cs)]
    rows = L.efficiency_rows(zs)
    L.input_table(zs)
    viol = [L.violation(q, c)[0] for _, q, c in zs]
    lossv = [L.met(q, c)["loss"][0] for _, q, c in zs]
    vg = L.violation(zp, cs)[1]
    adopted = L.adopt((viol[0], rows[0]["cell_mw"]), (viol[2], rows[2]["cell_mw"]))
    print("violation: start %.3f, predicted %.3f, rebuilt %.3f; loss at 915 MHz %.4f, %.4f, %.4f dB" % tuple(viol + lossv))
    print("   predicted, by group (those not met): " + (", ".join(f"{k} {v:.3f}" for k, v in vg.items() if v > 0) or "none"))
    print(f"capacitors on stocked values: {stocked}; first fixed the nearest to its stock: {first}; lengths re-optimised: {moved}; "
          f"layout: {'no clearance violation' if not bad else 'VIOLATION'}, inside the outlines: {fits}; adopted: {adopted}")
    ok = (stocked and first and moved and not bad and fits and viol[1] <= viol[0] + 1e-9 and abs(viol[1] - viol[2]) < 0.1 * viol[1] + 1e-4
          and abs(rows[1]["cell_mw"] - rows[2]["cell_mw"]) < 0.5 and adopted)
    print(f"Whole test {time.time() - t0:.0f} s")
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    sys.exit(0 if ok else 2)
