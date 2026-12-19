"""Test of the field step of lengths.py without a field solution, on the synthetic 21-port of synthetic.py (the circuit models of both stages).

Its unknowns are those of lengths.py: the five tuning lengths, the three loop heights, the height of L_D and the length of the gate trace. As lengths.py does
with a field solution:
  0. the motion of each unknown (lengths.motion) against the layout: every corner of the copper of the start point, moved by 0.05 mm of one unknown
     (0.1 mm of the L_D height), lies on the outline of the copper of final_stage.layout at that change (the gate trace: the die and stage 05 move to +x,
     the layout moves the input stage to -x, the same relative change); corners near the edges of the board region are left out (the region follows the
     copper, the motion keeps its outer faces);
  1. a start point that is off the design (OFFSET, as a field solution is off the circuit model), Z and its exact derivative dZ/dp there (jax.jacfwd).
     The synthetic's common source inductance l_c is 1e-15 H: its drain view is then the circuit model exactly, as this test has always used it; its
     gate loop lacks the field's share of r_ls, so the input match starts off (|Gamma| at RF_OUT over its limit), for the L_D height to repair;
  2. the derivative of the step's objective and conditions (Z linear in p, circuit, drain_hb, input stage, the driver-final loop) against central
     differences (only here);
  3. ranges() (the layout check of both stages: clearances, 12 x 12 mm and 15 x 15 mm), the step without and with bounds, the layout check;
  4. the synthetic 21-port rebuilt at the step (the analogue of the mesh built and adapted at the step): prediction against result, and adopt().
  5. a start the ranges cannot repair: the step must still return the least shortfall it can reach (less violation than the start), inside the layout.
Passes if the motion follows the layout, the derivatives agree, the step meets every condition as predicted (violation below 1e-6) and rebuilt (below
1e-4: the model is linear in Z), the layout check passes, the step is adopted, and the predicted and rebuilt power from the cell agree within 0.5 mW.
Only the step logic is tested: the 21-port is synthetic, not a field solution. Run: timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python test_step.py
"""
import sys, time
import numpy as np
import jax
import jax.numpy as jnp
from shapely.geometry import Point
import synthetic as S
import lengths as L

nw, g = L.nw, L.g
OFFSET = np.array([0.25, 0.0, 0.0, 0.0, -0.4, 0.0, 0.15, 0.0, 0.0, 0.0])        # mm: lH, l1, l2, l3, l4, LF, L2, L3 heights, L_D height, gate trace
OFFSET_B = np.array([0.0, 0.0, 1.5, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])         # C2 trace 1.5 mm long: its range does not reach back
field_like = lambda p: S.field_like(p, L.FREQ, 1e-15)


def motion_check():
    """Largest distance [mm] of a moved corner from the outline of the copper at the change, for each unknown."""
    lay0 = g.layout(dict(zip(L.NAMES, L.START)))
    rg = lay0["region"]
    pts = np.array([c for q in lay0["copper"].geoms for c in q.exterior.coords[:-1]])
    keep = (pts[:, 0] > rg["x0"] + 0.5) & (pts[:, 1] > rg["y0"] + 0.5) & (pts[:, 1] < rg["y1"] - 0.5)
    pts = pts[keep]
    p3 = np.c_[pts, np.full(len(pts), 0.02)]
    vel = L.motion(p3, lay0, rg)
    out = {}
    for i, (nm, (ax, v)) in enumerate(vel.items()):
        d = 0.1 if nm == "hD_mm" else 0.05
        moved = pts.copy()
        moved[:, ax] += d * v
        if nm == "lg_mm":
            moved[:, 0] -= d
        new = g.layout(dict(zip(L.NAMES, L.START + d * np.eye(L.N)[i])))["copper"].boundary
        out[L.NAMES[nm]] = max(new.distance(Point(*q)) for q in moved)
    return out


if __name__ == "__main__":
    t0, ok = time.time(), True
    mc = motion_check()
    ok &= max(mc.values()) < 1e-6
    print("0. motion against the layout, largest distance of a moved copper corner from the copper at the change (mm): "
          + ", ".join(f"{n} {v:.1e}" for n, v in mc.items()))
    a = np.array([np.asarray(q) for q in nw.two_port(np.asarray(S.synthetic(jnp.zeros(L.N), 915e6, 1e-15)), 915e6)])
    c = np.array(nw.circuit([915e6])[0])
    e1 = np.abs(a - c).max() / np.abs(c).max()
    ok &= e1 < 1e-9
    print(f"1. synthetic 21-port with the parts attached against the circuit model (ABCD at 915 MHz): largest relative error {e1:.1e}")
    z = np.asarray(field_like(jnp.asarray(OFFSET)))
    dz = np.moveaxis(np.asarray(jax.jacfwd(field_like)(jnp.asarray(OFFSET))), -1, 1)
    print(f"   start point off the design by " + ", ".join(f"{n} {v:+.2f}" for n, v in zip(L.NAMES.values(), OFFSET) if v) + " mm")
    m0, cell0, op0 = L.conditions(z)
    print(f"   there: {cell0:.1f} mW from the cell, drain efficiency " + ", ".join(f"{q*100:.2f}" for q in op0["eta_d"]) + f" %, violation {L.violation(z)[0]:.3f}")
    p0 = 0.02 * np.arange(1, L.N + 1) / L.N * np.array([1, -1] * (L.N // 2))
    v, gr = L._obj(jnp.asarray(p0), jnp.asarray(z), jnp.asarray(dz))
    jc = np.asarray(L._conj(jnp.asarray(p0), jnp.asarray(z), jnp.asarray(dz)))
    h, gf, jf = 1e-5, np.zeros(L.N), np.zeros_like(jc)
    for i in range(L.N):
        d = np.zeros(L.N); d[i] = h
        gf[i] = (float(L._obj(jnp.asarray(p0 + d), jnp.asarray(z), jnp.asarray(dz))[0]) - float(L._obj(jnp.asarray(p0 - d), jnp.asarray(z), jnp.asarray(dz))[0])) / (2 * h)
        jf[:, i] = (np.asarray(L._con(jnp.asarray(p0 + d), jnp.asarray(z), jnp.asarray(dz))) - np.asarray(L._con(jnp.asarray(p0 - d), jnp.asarray(z), jnp.asarray(dz)))) / (2 * h)
    e2, e3 = np.abs(np.asarray(gr) - gf).max() / np.abs(gf).max(), np.abs(jc - jf).max() / np.abs(jf).max()
    ok &= e2 < 1e-4 and e3 < 1e-4
    print(f"2. derivative of the step's objective / conditions against central differences (+-{h} mm): largest relative error {e2:.1e} / {e3:.1e}")
    lo, hi, why = L.ranges()
    print("3. ranges (mm): " + ", ".join(f"{n} {a:+.3f}..{b:+.3f}" for n, a, b in zip(L.NAMES.values(), lo, hi)))
    pu = L.step(z, dz)
    p = L.step(z, dz, lo, hi, start=pu)
    _, bad, size, fits = L.geometry(p)
    ok &= not bad and fits
    print("   step without bounds: " + ", ".join(f"{n} {v:+.3f}" for n, v in zip(L.NAMES.values(), pu)))
    print("   step taken:          " + ", ".join(f"{n} {v:+.3f}" for n, v in zip(L.NAMES.values(), p)) + f"; layout: {'no clearance violation' if not bad else 'VIOLATION'}, "
          f"stage 05 {size[0][0]:.2f} x {size[0][1]:.2f} mm, both stages {size[1][0]:.2f} x {size[1][1]:.2f} mm")
    zp = np.asarray(L.lin(jnp.asarray(z), jnp.asarray(dz), jnp.asarray(p)))
    zr = np.asarray(field_like(jnp.asarray(OFFSET + p)))
    rows = L.efficiency_rows([("start point", z), ("step, predicted", zp), ("step, synthetic 21-port rebuilt", zr)])
    L.input_table([("start point", z), ("step, predicted", zp), ("step, synthetic 21-port rebuilt", zr)])
    viol = [L.violation(q)[0] for q in (z, zp, zr)]
    print("   violation: start %.3f, predicted %.3f, rebuilt %.3f" % tuple(viol))
    gain_pred, gain_real = rows[0]["cell_mw"] - rows[1]["cell_mw"], rows[0]["cell_mw"] - rows[2]["cell_mw"]
    adopted = L.adopt((viol[0], rows[0]["cell_mw"]), (viol[2], rows[2]["cell_mw"]))
    ok &= viol[1] < 1e-6 and viol[2] < L.ADOPT_TOL and adopted and abs(gain_pred - gain_real) < 0.5
    print(f"4. power from the cell: {gain_pred:+.1f} mW less predicted, {gain_real:+.1f} mW less on the rebuilt 21-port; adopted: {adopted}")
    print(f"   offset recovered: step + offset = " + ", ".join(f"{n} {v:+.3f}" for n, v in zip(L.NAMES.values(), p + OFFSET)) + " mm")
    zb = np.asarray(field_like(jnp.asarray(OFFSET_B)))
    dzb = np.moveaxis(np.asarray(jax.jacfwd(field_like)(jnp.asarray(OFFSET_B))), -1, 1)
    pb = L.step(zb, dzb, lo, hi, start=L.step(zb, dzb))
    vb = [L.violation(q)[0] for q in (zb, np.asarray(L.lin(jnp.asarray(zb), jnp.asarray(dzb), jnp.asarray(pb))), np.asarray(field_like(jnp.asarray(OFFSET_B + pb))))]
    _, badb, _, fitsb = L.geometry(pb)
    ok &= vb[1] < vb[0] and not badb and fitsb
    print("5. a start the ranges cannot repair (" + ", ".join(f"{n} {v:+.2f}" for n, v in zip(L.NAMES.values(), OFFSET_B) if v) + " mm; the range of C2 ends at "
          f"{lo[2]:+.2f} mm): step " + ", ".join(f"{n} {v:+.3f}" for n, v in zip(L.NAMES.values(), pb)) + "; violation start %.3f, predicted %.3f, rebuilt %.3f" % tuple(vb)
          + f"; adopted: {L.adopt((vb[0], 0.0), (vb[2], 0.0))}")
    print(f"Whole test {time.time()-t0:.0f} s")
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    sys.exit(0 if ok else 2)
