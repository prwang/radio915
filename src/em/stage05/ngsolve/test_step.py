"""Test of the field step of lengths.py without a field solution, on the synthetic 21-port of synthetic.py (the circuit models of both stages).

Its unknowns are those of lengths.py: the five tuning lengths, the three loop heights, the height of L_D, the length of the gate trace, the T1 fold, and the
capacitors CH C2 C3 C4 CB C_BLK C_BYP. As lengths.py does with a field solution:
  0. the motion of each length (field.motion) against the layout: every corner of the copper of the start point, moved by 0.05 mm of one length
     (0.1 mm of the L_D height), lies on the outline of the copper of final_stage.layout at that change (the gate trace: the die and stage 05 move to +x,
     the layout moves the input stage to -x, the same relative change); corners near the edges of the board region are left out (the region follows the
     copper, the motion keeps its outer faces);
  1. the synthetic 21-port with the parts attached against the circuit model; the capacitor model (network.z_cap) at every fitted value against
     Murata's data directly; a start point that is off the design (OFFSET, as a field solution is off the circuit model), Z and its exact derivative
     dZ/dp there (jax.jacfwd). The synthetic's common source inductance l_c is 1e-15 H: its drain view is then the circuit model exactly, as this test
     has always used it; its gate loop lacks the field's share of r_ls, so the input match starts off (|Gamma| at RF_OUT over its limit);
  2. the derivative of the step's objective and conditions (Z linear in p, the parts, circuit, drain_hb, input stage, the driver-final loop) with respect
     to every unknown against central differences (only here), at capacitor values between the fitted ones (the model is piecewise linear in the
     value); the battery-to-RF condition against its own computation from the operating point and network.input_j; the width of both stages, linear
     in the gate trace and the T1 fold (lengths.W_SLOPE), against the layout;
  3. ranges() (the layout check of both stages: clearances, 12 x 12 mm and 15 x 15 mm), the step inside them with the capacitors continuous, the
     layout check (the standard values, lengths.snap, are test_snap.py's);
  4. the synthetic 21-port rebuilt at the step with its capacitors (the analogue of the mesh built and adapted at the step): prediction against
     result, and adopt();
Passes if the motion follows the layout, the capacitor model is Murata's data at the fitted values, the derivatives agree, every capacitor of the step
is inside its bounds, the step meets every condition as predicted (violation below 1e-6), the rebuilt 21-port has less violation than the start
and the step is adopted, the layout check passes, and the predicted and rebuilt power from the cell agree within 0.5 mW. The synthetic 21-port is
not linear in the lengths: a step of some tenths of a millimetre on a loop moves a harmonic near its trap by more than the 0.3 dB of margin, and the
rebuilt violation is printed by condition. A start the ranges cannot repair is test_shortfall.py's.
Only the step logic is tested: the 21-port is synthetic, not a field solution. Run: timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python test_step.py
"""
import sys, time
import numpy as np
import jax
import jax.numpy as jnp
from shapely.geometry import Point
import synthetic as S
import lengths as L
import field

nw, g, net = L.nw, L.g, L.net
OFFSET = np.array([0.25, 0.0, 0.0, 0.0, -0.4, 0.0, 0.15, 0.0, 0.0, 0.0, 0.0])   # mm: lH, l1, l2, l3, l4, LF, L2, L3 heights, L_D height, gate trace, T1 fold
field_like = lambda p: S.field_like(p, L.FREQ, 1e-15)


def motion_check():
    """Largest distance [mm] of a moved corner from the outline of the copper at the change, for each unknown."""
    lay0 = g.layout(dict(zip(L.NAMES, L.START)))
    rg = lay0["region"]
    pts = np.array([c for q in lay0["copper"].geoms for c in q.exterior.coords[:-1]])
    keep = (pts[:, 0] > rg["x0"] + 0.5) & (pts[:, 1] > rg["y0"] + 0.5) & (pts[:, 1] < rg["y1"] - 0.5)
    pts = pts[keep]
    p3 = np.c_[pts, np.full(len(pts), 0.02)]
    vel = field.motion(p3, lay0)
    out = {}
    for i, (nm, comp) in enumerate(vel.items()):
        d = 0.1 if nm == "hD_mm" else 0.05
        moved = pts.copy()
        for ax, v in comp.items():
            moved[:, ax] += d * v
        if nm == "lg_mm":
            moved[:, 0] -= d
        new = g.layout(dict(zip(L.NAMES, L.START + d * np.eye(L.N)[i])))["copper"].boundary
        out[L.NAMES[nm]] = max(new.distance(Point(*q)) for q in moved)
    return out

def cap_check():
    """Largest relative difference of network.z_cap at each fitted value from Murata's measured impedance with the site's inductance offset, taken
    directly from the data (the measured capacitance, resistance and inductance interpolated in frequency), at the 21 frequencies of the step."""
    worst = 0.0
    for v in nw.FITTED:
        m = nw.MUR[f"{v:g}"]
        fr = np.array(m["f_hz"]); wr = 2 * np.pi * fr
        ind = (np.array(m["x_ohm"]) + 1 / (wr * m["c_pf"] * 1e-12)) / wr
        off = (nw.SHEET["CH"]["murata_nh"] - nw.SHEET["CH"]["series_nh"]) * 1e-9
        for f in np.array(L.FREQ) * 1e9:
            w = 2 * np.pi * f
            ref = np.interp(f, fr, m["r_ohm"]) + 1j * (w * (np.interp(f, fr, ind) - off) - 1 / (w * m["c_pf"] * 1e-12))
            worst = max(worst, abs(complex(nw.z_cap("CH", f, v)) - ref) / abs(ref))
    return worst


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
    ec = cap_check()
    ok &= ec < 1e-12
    print(f"   capacitor model at the fitted values {', '.join(f'{v:g}' for v in nw.FITTED)} pF against Murata's data, 0.9 to 6.5 GHz: largest relative error {ec:.1e}")
    z, jvp = jax.linearize(field_like, jnp.asarray(OFFSET))              # Z and dZ/dp from one pass through the synthetic
    z, dz = np.asarray(z), np.moveaxis(np.asarray(jax.vmap(jvp, out_axes=-1)(jnp.eye(L.N))), -1, 1)
    zj, dzj = jnp.asarray(z), jnp.asarray(dz)
    print(f"   start point off the design by " + ", ".join(f"{n} {v:+.2f}" for n, v in zip(L.NAMES.values(), OFFSET) if v) + " mm")
    m0, cell0, op0 = L.conditions(z)
    print(f"   there: {cell0:.1f} mW from the cell, drain efficiency " + ", ".join(f"{q*100:.2f}" for q in op0["eta_d"]) + f" %, violation {L.violation(z)[0]:.3f}")
    nx = L.N + L.NC
    x0 = np.r_[0.02 * np.arange(1, L.N + 1) / L.N * np.resize([1, -1], L.N), 0.04 * np.array([1, -1, 1, 1, -1, 1, -1])]   # capacitors 4 % off: between fitted values
    v, gr, _ = L._fgc(jnp.asarray(x0), zj, dzj)
    jc = np.asarray(L._conj(jnp.asarray(x0), zj, dzj))
    h, gf, jf = 1e-5, np.zeros(nx), np.zeros_like(jc)
    for i in range(nx):
        d = np.zeros(nx); d[i] = h
        (vp, _, cp), (vm, _, cm) = L._fgc(jnp.asarray(x0 + d), zj, dzj), L._fgc(jnp.asarray(x0 - d), zj, dzj)
        gf[i], jf[:, i] = (float(vp) - float(vm)) / (2 * h), (np.asarray(cp) - np.asarray(cm)) / (2 * h)
    err = lambda a, b: np.abs(a - b).max() / np.abs(b).max()
    e2, e3 = err(np.asarray(gr), gf), err(jc, jf)
    e2c, e3c = err(np.asarray(gr)[L.N:], gf[L.N:]), err(jc[:, L.N:], jf[:, L.N:])
    ok &= max(e2, e3, e2c, e3c) < 1e-4
    print(f"2. derivative of the step's objective / conditions against central differences (+-{h}): largest relative error {e2:.1e} / {e3:.1e}; "
          f"the capacitor columns alone {e2c:.1e} / {e3c:.1e} (at " + ", ".join(f"{n} {q:.3f}" for n, q in zip(L.CAPS, np.asarray(L.caps(jnp.asarray(x0))))) + " pF)")
    eb, hb = L.eb, L.hb
    ib = L.COND.index("battery-to-RF " + L.CH[0])
    w = 2 * np.pi * L.FREQ[0] * 1e9
    q1, amp, pls = float(op0["q1"][0]), float(op0["amp"][0]), float(op0["p_ls"][0])
    drv = float(nw.input_j(z[0], L.FREQ[0] * 1e9, L.ZC0[0], q1 / amp, q1, 2 * pls / (w * w * hb.L_S * q1))[3])
    bt = net.P_ANT_MIN * 1e3 / (float(op0["p_dc"][0]) * 1e3 / hb.ETA_VRM + float(eb.overhead_mw(eb.I_DRV_MA)))
    el = abs(m0[ib] - (bt - eb.SYS3_MIN) / 0.01)
    ok &= el < 1e-6
    print(f"   battery-to-RF condition at 915 MHz: {bt * 100:.2f} % from P_load / (P_DC / eta_VRM + overhead with the driver at {eb.I_DRV_MA:.1f} mA; the field's drive {drv * 1e3:.2f} mW), "
          f"SYS-3 {eb.SYS3_MIN * 100:.0f} %: margin {m0[ib]:+.4f} (error {el:.1e})")
    w_lin = L.width_both(np.r_[0.3 * np.eye(L.N)[9] + 0.2 * np.eye(L.N)[10], np.zeros(L.NC)])
    w_lay = L.geometry(0.3 * np.eye(L.N)[9] + 0.2 * np.eye(L.N)[10])[2][1][0]
    ok &= abs(w_lin - w_lay) < 1e-6
    print(f"   width of both stages, gate trace +0.3 and T1 fold +0.2 mm: linear {w_lin:.4f} mm, layout {w_lay:.4f} mm")
    lo, hi, why = L.ranges()
    print("3. ranges (mm): " + ", ".join(f"{n} {a:+.3f}..{b:+.3f}" for n, a, b in zip(L.NAMES.values(), lo, hi)))
    t1 = time.time()
    xc = L.step(z, dz, lo, hi)[0]
    p, cs = xc[:L.N], np.asarray(L.caps(jnp.asarray(xc)))
    _, bad, size, fits = L.geometry(p)
    inside = bool(np.all(cs >= L.C_LO - 1e-9) and np.all(cs <= L.C_HI + 1e-9))
    ok &= not bad and fits and inside
    print("   step inside the ranges, capacitors continuous: " + L.steps_line(xc) + f" ({time.time() - t1:.1f} s); capacitors inside their bounds: {inside}; "
          f"layout: {'no clearance violation' if not bad else 'VIOLATION'}, stage 05 {size[0][0]:.2f} x {size[0][1]:.2f} mm, both stages {size[1][0]:.2f} x {size[1][1]:.2f} mm")
    zp = np.asarray(L.lin(zj, dzj, jnp.asarray(p)))
    zr = np.asarray(field_like(jnp.asarray(OFFSET + p)))
    zs = [("start point", z, L.C_START), ("step, predicted", zp, cs), ("step, synthetic 21-port rebuilt", zr, cs)]
    rows = L.efficiency_rows(zs)
    L.input_table(zs)
    viol = [L.violation(q, cv)[0] for _, q, cv in zs]
    print("   violation: start %.3f, predicted %.3f, rebuilt %.3f" % tuple(viol))
    gain_pred, gain_real = rows[0]["cell_mw"] - rows[1]["cell_mw"], rows[0]["cell_mw"] - rows[2]["cell_mw"]
    adopted = L.adopt((viol[0], rows[0]["cell_mw"]), (viol[2], rows[2]["cell_mw"]))
    ok &= viol[1] < 1e-6 and viol[2] < viol[0] and adopted and abs(gain_pred - gain_real) < 0.5
    print("   rebuilt, squared violation by condition: " + (", ".join(f"{k} {v:.3f}" for k, v in L.violation(zr, cs)[1].items() if v > 0) or "none"))
    print(f"4. power from the cell: {gain_pred:+.1f} mW less predicted, {gain_real:+.1f} mW less on the rebuilt 21-port; adopted: {adopted}")
    print(f"   offset recovered: step + offset = " + ", ".join(f"{n} {v:+.3f}" for n, v in zip(L.NAMES.values(), p + OFFSET)) + " mm")
    print(f"Whole test {time.time()-t0:.0f} s")
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    sys.exit(0 if ok else 2)
