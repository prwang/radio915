"""Test of the field step of lengths.py without a field solution: a synthetic 8-port built from the circuit model of output_network_printed.py.

The 8-port: the circuit model's network (lines, loops, T1, the field calibration) with a port at each capacitor site, at P1 (before the board's drain
inductance) and at P2; in series with each capacitor port the difference between the circuit model's capacitor and the one network.py attaches, so
that network.two_port of the synthetic 8-port with the capacitors attached is the circuit model exactly (checked first). Its unknowns are those of
lengths.py: the five tuning lengths (line lengths of the model) and the three loop heights (a loop's line grows by twice the height).
Then, as lengths.py does with a field solution:
  1. a start point that is off the design (OFFSET, as a field solution is off the circuit model), Z and its exact derivative dZ/dp there (jax.jacfwd);
  2. the derivative of the step's objective and conditions (Z linear in p, circuit, drain_hb) against central differences (only here);
  3. ranges(), the step without and with bounds, the layout check;
  4. the synthetic 8-port rebuilt at the step (the analogue of the mesh built and adapted at the step): prediction against result, and adopt().
  5. a start the ranges cannot repair: the step must still return the least shortfall it can reach (less violation than the start), inside the layout.
Passes if the derivatives agree, the step meets every condition as predicted (violation below 1e-6) and rebuilt (below 1e-4: the model is linear in Z), the layout check passes, the step is adopted, and the
predicted and rebuilt power from the cell agree within 0.5 mW.
Only the step logic is tested: the 8-port is synthetic, not a field solution. Run: timeout 45 ~/opt/ngsolve-venv/bin/python test_step.py
"""
import sys, time
import numpy as np
import jax
import jax.numpy as jnp
import lengths as L

nw, net = L.nw, L.net
X = jnp.asarray([nw.VAL[n] for n in net.NAMES])
CAL, FC = jnp.asarray(nw.RES["calibration"]), net.FIELD["v"]
KL = net.KL0 * FC[9]
OFFSET = np.array([0.25, 0.0, 0.0, 0.0, -0.4, 0.0, 0.15, 0.0])            # mm: lH, l1, l2, l3, l4, LF, L2, L3 heights
OFFSET_B = np.array([0.0, 0.0, 1.5, 0.0, 0.0, 0.0, 0.0, 0.0])             # C2 trace 1.5 mm long: its range does not reach back
NODES = ["n0", "n1", "sCH", "tCH", "vCH", "c1", "sBY", "a0", "nA", "s2", "t2", "v2", "a2", "sCB", "nB", "s3", "t3", "v3", "nC", "s4", "t4", "v4"]
IX = {n: i for i, n in enumerate(NODES)}
PORT_NODES = {"P1": ("n0", None), "P2": ("nC", None), "CH": ("sCH", "tCH"), "C2": ("s2", "t2"), "C3": ("s3", "t3"), "C4": ("s4", "t4"), "CB": ("sCB", "nB"), "CBY": ("sBY", None)}


def synthetic(p, f):
    """8-port impedance matrix of the circuit model at f [Hz] for the unknowns p [mm] (lengths.py's order), ports in network.PORTS order."""
    ch, lh, l1, c2, l2, c3, l3, cb, lf, ls2, ls3, c4, l4, wf, w2, w3, w1 = X
    w, cs = 2 * jnp.pi * f, FC[8]
    y = jnp.zeros((len(NODES), len(NODES)), complex)

    def series(y, a, b, z):
        i, j = IX[a], IX[b]
        return y.at[i, i].add(1 / z).at[j, j].add(1 / z).at[i, j].add(-1 / z).at[j, i].add(-1 / z)

    def two(y, a, b, m):
        A, B, C, D = m
        i, j = IX[a], IX[b]
        return y.at[i, i].add(D / B).at[i, j].add(-(A * D - B * C) / B).at[j, i].add(-1 / B).at[j, j].add(A / B)

    def shunt(y, a, adm):
        return y.at[IX[a], IX[a]].add(adm)

    def zc_circuit(c_pf, k_loss, extra_nh):
        return k_loss * net.ESR_1G * jnp.sqrt(f / 1e9) + 1j * (w * (net.ESL + extra_nh * 1e-9) - 1 / (w * c_pf * 1e-12))

    def dl(lp, cal, mm):                                                 # inductance [nH] of 2 mm of a loop's line per mm of height
        return cal[0] * lp * 2 * mm * 1e-3 * 1e9
    y = series(y, "n0", "n1", 1j * w * nw.L_BOARD)
    for node, s_, t_, v_, c, l, dp, kl, fi, name in (("n1", "sCH", "tCH", "vCH", ch, lh, p[0], KL[0], 0, "CH"), ("nA", "s2", "t2", "v2", c2, l2, p[2], KL[3], 1, "C2"),
                                                     ("nB", "s3", "t3", "v3", c3, l3, p[3], KL[6], 2, "C3"), ("nC", "s4", "t4", "v4", c4, l4, p[4], KL[8], 3, "C4")):
        y = series(y, node, s_, zc_circuit(c, kl, FC[fi]) - nw.z_cap(name, f))
        y = two(y, t_, v_, net.tline(net.STUB_W, (l + dp) * 1e-3, f, kl))
        y = shunt(y, v_, 1 / (1j * w * net.L_VIAS))
    y = two(y, "n1", "c1", net.loop_line(lf * FC[5] + dl(net.per_length(wf * 1e-3)[0], CAL[0], p[5]), wf, CAL[0], f, KL[1], cs))
    y = series(y, "c1", "sBY", 1j * w * net.L_COLD - nw.z_cap("CBY", f))
    lp1 = net.per_length(w1 * 1e-3)[0]
    y = two(y, "n1", "a0", net.loop_line(CAL[3][0] * lp1 * (l1 + p[1]) * 1e-3 * 1e9, w1, CAL[3], f, KL[2], FC[8]))
    y = series(y, "a0", "nA", 1j * w * FC[4] * 1e-9)
    y = two(y, "nA", "a2", net.loop_line(ls2 * FC[6] + dl(net.per_length(w2 * 1e-3)[0], CAL[1], p[6]), w2, CAL[1], f, KL[4], cs))
    y = series(y, "a2", "sCB", KL[5] * net.ESR_1G * jnp.sqrt(f / 1e9) + 1j * (w * net.ESL - 1 / (w * cb * 1e-12)) - nw.z_cap("CB", f))
    y = two(y, "nB", "nC", net.loop_line(ls3 * FC[7] + dl(net.per_length(w3 * 1e-3)[0], CAL[2], p[7]), w3, CAL[2], f, KL[7], cs))
    e = jnp.zeros((len(NODES), 8))
    for k, n in enumerate(nw.PORTS):
        a, b = PORT_NODES[n]
        e = e.at[IX[a], k].set(1.0)
        if b:
            e = e.at[IX[b], k].set(-1.0)
    return e.T @ jnp.linalg.solve(y, e.astype(complex))


def field_like(p):
    return jnp.stack([synthetic(p, f * 1e9) for f in L.FREQ])


if __name__ == "__main__":
    t0, ok = time.time(), True
    a = np.array([np.asarray(q) for q in nw.two_port(synthetic(jnp.zeros(8), 915e6), 915e6)])
    c = np.array(nw.circuit([915e6])[0])
    e1 = np.abs(a - c).max() / np.abs(c).max()
    ok &= e1 < 1e-9
    print(f"1. synthetic 8-port with the capacitors attached against the circuit model (ABCD at 915 MHz): largest relative error {e1:.1e}")
    z = np.asarray(field_like(jnp.asarray(OFFSET)))
    dz = np.moveaxis(np.asarray(jax.jacfwd(field_like)(jnp.asarray(OFFSET))), -1, 1)
    print(f"   start point off the design by " + ", ".join(f"{n} {v:+.2f}" for n, v in zip(L.NAMES.values(), OFFSET)) + " mm")
    m0, cell0, op0 = L.conditions(z)
    print(f"   there: {cell0:.1f} mW from the cell, drain efficiency " + ", ".join(f"{q*100:.2f}" for q in op0["eta_d"]) + f" %, violation {L.violation(z)[0]:.3f}")
    p0 = 0.02 * np.arange(1, 9) / 8 * np.array([1, -1, 1, -1, 1, -1, 1, -1])
    v, g = L._obj(jnp.asarray(p0), jnp.asarray(z), jnp.asarray(dz))
    jc = np.asarray(L._conj(jnp.asarray(p0), jnp.asarray(z), jnp.asarray(dz)))
    h, gf, jf = 1e-5, np.zeros(8), np.zeros_like(jc)
    for i in range(8):
        d = np.zeros(8); d[i] = h
        gf[i] = (float(L._obj(jnp.asarray(p0 + d), jnp.asarray(z), jnp.asarray(dz))[0]) - float(L._obj(jnp.asarray(p0 - d), jnp.asarray(z), jnp.asarray(dz))[0])) / (2 * h)
        jf[:, i] = (np.asarray(L._con(jnp.asarray(p0 + d), jnp.asarray(z), jnp.asarray(dz))) - np.asarray(L._con(jnp.asarray(p0 - d), jnp.asarray(z), jnp.asarray(dz)))) / (2 * h)
    e2, e3 = np.abs(np.asarray(g) - gf).max() / np.abs(gf).max(), np.abs(jc - jf).max() / np.abs(jf).max()
    ok &= e2 < 1e-4 and e3 < 1e-4
    print(f"2. derivative of the step's objective / conditions against central differences (+-{h} mm): largest relative error {e2:.1e} / {e3:.1e}")
    lo, hi, why = L.ranges()
    print("3. ranges (mm): " + ", ".join(f"{n} {a:+.2f}..{b:+.2f}" for n, a, b in zip(L.NAMES.values(), lo, hi)))
    pu = L.step(z, dz)
    p = L.step(z, dz, lo, hi, start=pu)
    _, bad, size, fits = L.geometry(p)
    ok &= not bad and fits
    print("   step without bounds: " + ", ".join(f"{n} {v:+.3f}" for n, v in zip(L.NAMES.values(), pu)))
    print("   step taken:          " + ", ".join(f"{n} {v:+.3f}" for n, v in zip(L.NAMES.values(), p)) + f"; layout: {'no clearance violation' if not bad else 'VIOLATION'}, outline {size[0]:.2f} x {size[1]:.2f} mm")
    zp = np.asarray(L.lin(jnp.asarray(z), jnp.asarray(dz), jnp.asarray(p)))
    zr = np.asarray(field_like(jnp.asarray(OFFSET + p)))
    rows = L.efficiency_rows([("start point", z), ("step, predicted", zp), ("step, synthetic 8-port rebuilt", zr)])
    viol = [L.violation(q)[0] for q in (z, zp, zr)]
    print("   violation: start %.3f, predicted %.3f, rebuilt %.3f" % tuple(viol))
    gain_pred, gain_real = rows[0]["cell_mw"] - rows[1]["cell_mw"], rows[0]["cell_mw"] - rows[2]["cell_mw"]
    adopted = L.adopt((viol[0], rows[0]["cell_mw"]), (viol[2], rows[2]["cell_mw"]))
    ok &= viol[1] < 1e-6 and viol[2] < L.ADOPT_TOL and adopted and abs(gain_pred - gain_real) < 0.5
    print(f"4. power from the cell: {gain_pred:+.1f} mW less predicted, {gain_real:+.1f} mW less on the rebuilt 8-port (the start breaks conditions: the step "
          f"buys them back); adopted: {adopted}")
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
