"""Test of the field step of lengths.py from a start the ranges cannot repair, without a field solution, on the synthetic 21-port of synthetic.py.

The C2 tuning trace 1.5 mm longer than designed (OFFSET_B; its range ends a little below the design length, so the step cannot take it back) and the
synthetic's common source inductance 1e-15 H as in test_step.py: the step inside the ranges with the capacitors continuous must still return the least
shortfall it can reach. Passes if the predicted violation is less than the start's and the layout check passes; the rebuilt 21-port's violation and
adoption are reported.
Run: timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python test_shortfall.py
"""
import sys, time
import numpy as np
import jax
import jax.numpy as jnp
import lengths as L
from test_step import field_like

OFFSET_B = np.r_[0.0, 0.0, 1.5, np.zeros(L.N - 3)]                     # mm, lengths.NAMES order: the C2 trace 1.5 mm long

if __name__ == "__main__":
    t0 = time.time()
    zb = np.asarray(field_like(jnp.asarray(OFFSET_B)))
    dzb = np.moveaxis(np.asarray(jax.jacfwd(field_like)(jnp.asarray(OFFSET_B))), -1, 1)
    lo, hi, _ = L.ranges()
    xb = L.step(zb, dzb, lo, hi)[0]
    pb, cb = xb[:L.N], np.asarray(L.caps(jnp.asarray(xb)))
    vb = [L.violation(zb)[0], L.violation(np.asarray(L.lin(jnp.asarray(zb), jnp.asarray(dzb), jnp.asarray(pb))), cb)[0],
          L.violation(np.asarray(field_like(jnp.asarray(OFFSET_B + pb))), cb)[0]]
    _, bad, _, fits = L.geometry(pb)
    ok = vb[1] < vb[0] and not bad and fits
    print(f"start: C2 trace +1.50 mm, the range of C2 ends at {lo[2]:+.2f} mm; step " + L.steps_line(xb))
    print("violation start %.3f, predicted %.3f, rebuilt %.3f" % tuple(vb) + f"; layout {'no clearance violation' if not bad else 'VIOLATION'}, inside the outlines: {fits}; "
          f"adopted: {L.adopt((vb[0], 0.0), (vb[2], 0.0))}")
    print(f"Whole test {time.time() - t0:.0f} s")
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    sys.exit(0 if ok else 2)
