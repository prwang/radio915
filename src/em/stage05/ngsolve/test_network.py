"""Test of the network algebra of network.py on the synthetic 21-port of synthetic.py (the circuit models of both stages; no field solution).

  1. Stage 05: network.two_port of the synthetic 21-port with network.py's terminations (G by the die's gate, RF_OUT by 50 ohm) against
     output_network_printed.py's circuit model, f0 to 7f0 of the three channels (the common source inductance l_c set to 1e-15 H: the gate loop then
     does not reach the drain loop).
  2. Input stage: network.input_j with l_c = drain_hb.L_S - L_S_DIE (the field's share of the source inductance) against input_stage.py
     (its network B at the stored values of results/input_stage.json, its gate model computed here from the drive cases, without the field's further
     drain-to-gate term K_X, which the synthetic does not have): |Gamma| at RF_OUT and match loss on the three channels, Z_in, the drive of each case and
     the margins. The source
     inductance is counted once: L_S_DIE in the die plus the synthetic's mutual term equal the L_S of input_stage.py's r_ls; with the whole L_S
     lumped in the die as well the drive would differ (printed).
  3. The goals of the field layer's adaption (field.py, the 21-port in its reference termination set): the first-order changes of the impedance at the
     drain node, the transfer to P2, the impedance at the gate node, at RF_OUT and the drain-to-gate transfer for a small change dZ equal i' dZ j with
     the currents of field.loaded (relative error below 1e-4).
  4. Stability: the die's admittance (network.die_y) is reciprocal with g_m = 0 and gives g_m as its transadmittance at low frequency; the final
     with g_m = 0 is passive, so mu > 1 at every frequency of field.F_GRID; network.quasi_static recovers an exact A / jw + B + jw C. The bias-point
     mu and the GRF2013's |Gamma_in| of the synthetic final are printed (information: the synthetic has no couplings).
Run: timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python test_network.py
"""
import json, math, sys, time
import numpy as np
import jax.numpy as jnp
import synthetic as S
import network as nw
import field
t0, ok = time.time(), True
inp, hb = nw.inp, nw.hb
P0 = jnp.zeros(10)

f_all = [c * k for c in nw.CHANNELS for k in range(1, 8)]
e1 = 0.0
for f, c in zip(f_all, nw.circuit(f_all)):
    a = np.array([np.asarray(q) for q in nw.two_port(np.asarray(S.synthetic(P0, f, 1e-15)), f)])
    e1 = max(e1, np.abs(a - np.array(c)).max() / np.abs(np.array(c)).max())
ok &= e1 < 1e-8
print(f"1. stage 05: two_port of the synthetic 21-port against the circuit model, f0 to 7f0 of three channels: largest relative error {e1:.1e}")

IS = json.load(open("results/input_stage.json"))
inp.K_X = 0.0                                                      # the synthetic has the common source path only: input_stage.py's gate model without the
#                                                                    field's further drain-to-gate term (set before its jitted model is first traced)
XB_IS, CAL_IS = [IS["B"]["values"][n] for n in inp.NB], IS["B"]["calibration"]


def ref_band(f, gate=None):
    """input_stage.py's network B at its stored values, at f: |Gamma|, Z_in, match loss [dB] (without the 470 ohm feed), eta to the gate resistance."""
    gam, zin, eta, eta_gb, _ = (v[0] for v in inp.evaluate("B", XB_IS, CAL_IS, f, gate=gate))
    return abs(complex(gam)), complex(zin), -10 * math.log10(float(eta_gb)), float(eta)


def zc_470(f):
    zc = nw.terms(f)
    zc[nw.IP["R_BIAS"] - 2] = inp.R_BIAS
    return zc


zs = {f: np.asarray(S.synthetic(P0, f, r_bias=inp.R_BIAS)) for f in nw.CHANNELS}
worst = 0.0
print("2. input stage against input_stage.py:      |Gamma|              Z_in (ohm)                 match loss dB")
for fb in (902e6, 915e6, 928e6):
    gam_c, zin_c, loss_c, _ = ref_band(fb)
    gam, zin, loss, _, _ = (complex(v) for v in nw.input_j(zs[fb], fb, zc_470(fb), **nw.CASES[0][1]))
    err = max(abs(abs(gam) - gam_c), abs(zin - zin_c) / abs(zin_c), abs(loss.real - loss_c))
    worst = max(worst, err)
    print(f"   {fb / 1e6:4.0f} MHz   field algebra {abs(gam):.5f} / input_stage {gam_c:.5f}   {zin.real:7.3f}{zin.imag:+7.3f}j / {zin_c.real:7.3f}{zin_c.imag:+7.3f}j   "
          f"{loss.real:.5f} / {loss_c:.5f}")
b_mw = []
for label, cs in inp.drive_cases():
    gg = inp.gate_of(cs)
    b_mw.append((cs["p_rg"] + cs["p_ls"]) / ref_band(nw.F0, gg)[3] * 1e3)
for (label, cs), d in zip(nw.CASES, b_mw):
    drive = float(nw.input_j(zs[nw.F0], nw.F0, zc_470(nw.F0), **cs)[3]) * 1e3
    worst = max(worst, abs(drive / d - 1))
    print(f"   drive, {label:28s} {drive:8.4f} mW / input_stage {d:8.4f} mW")
margin = dict(design_25mA=inp.op1(inp.I_DRV_MA[0]) - 10 * math.log10(b_mw[0]), hot_40mA=inp.op1(inp.I_DRV_MA[1]) - 10 * math.log10(b_mw[-1]))
rows = nw.input_rows(lambda f: zs[f], zc_470)
for key, (name, v) in zip(("design_25mA", "hot_40mA"), [(k, v) for k, v in rows.items() if k.startswith("drive margin")]):
    worst = max(worst, abs(v[0] - margin[key]))
    print(f"   {name:50s} {v[0]:+.4f} dB / input_stage {margin[key]:+.4f} dB")
z_dbl = np.asarray(S.synthetic(P0, nw.F0, hb.L_S, r_bias=inp.R_BIAS))
d_dbl = float(nw.input_j(z_dbl, nw.F0, zc_470(nw.F0), **nw.CASES[0][1])[3]) * 1e3
print(f"   (the whole L_S in the field as well as L_S_DIE in the die, counted twice: the design point's drive would be {d_dbl:.3f} mW)")
ok &= worst < 1e-5
print(f"   largest difference {worst:.1e} (|Gamma|, relative Z_in and drive, dB)")

rng = np.random.default_rng(3)
e3 = 0.0
lay = field.g.layout()
z0 = field.feed_z0(lay)
for f in (nw.F0, 2 * nw.F0):
    z = np.asarray(S.synthetic(P0, f))
    dz = rng.normal(size=z.shape) + 1j * rng.normal(size=z.shape)
    dz = (dz + dz.T) * 1e-9 * np.abs(z).max()
    t = field.ref_terms(f, z0)
    q0, q1 = field.loaded(z, f, t), field.loaded(z + dz, f, t)
    pred = np.array([i @ dz @ j for i, j in field.goal_pairs(q0, f)])
    real = field.goal_values(q1, f) - field.goal_values(q0, f)
    e3 = max(e3, float(np.max(np.abs(real - pred) / np.maximum(np.abs(pred), 1e-30))))
ok &= e3 < 1e-4
print(f"3. goals of the field layer's adaption (reference terminations): first-order change i' dZ j against the change of the quantities, 915 and 1830 MHz: "
      f"largest relative error {e3:.1e}")

y0 = np.asarray(nw.die_y(1e3, 0.0, 1e-5))
yl = np.asarray(nw.die_y(1e3, 0.05, 1e-5))
e4 = abs(y0[0, 1] - y0[1, 0]) / abs(y0).max()
e5 = abs((yl[1, 0] - yl[0, 1]) / 0.05 - 1)
mus = []
for fg in field.F_GRID:
    f = fg * 1e9
    mus.append(float(nw.stability_j(np.asarray(S.synthetic(P0, f)), f, nw.terms(f), 0.0, 1e-5)[0]))
a, b, c = (rng.normal(size=(21, 21)) + 1j * rng.normal(size=(21, 21)) for _ in range(3))
zq = lambda f: a / (2j * np.pi * f) + b + 2j * np.pi * f * c
fl = [1e8, 2e8, 3e8]
e6 = np.abs(nw.quasi_static([zq(f) for f in fl], fl, 1e7) - zq(1e7)).max() / np.abs(zq(1e7)).max()
ok &= e4 < 1e-12 and e5 < 1e-3 and min(mus) > 1 and e6 < 1e-9
print(f"4. die admittance with g_m = 0: reciprocity error {e4:.1e}; with g_m = 50 mS, (Y21 - Y12) / g_m at 1 kHz off by {e5:.1e}; "
      f"final with g_m = 0: least mu {min(mus):.3f} (> 1, passive); quasi-static extension at 10 MHz: error {e6:.1e}")
gm, gds = nw.bias_point()
st = [nw.stability_j(np.asarray(S.synthetic(P0, fg * 1e9)), fg * 1e9, nw.terms(fg * 1e9), gm, gds) for fg in field.F_GRID]
mu = np.array([float(q[0]) for q in st])
grf = nw.grf_gamma_in(np.array(field.F_GRID) * 1e9, np.array([complex(q[4]) for q in st]))
print(f"   information, the synthetic final at the bias point (g_m {gm * 1e3:.1f} mS): least mu {mu.min():.3f} at {field.F_GRID[int(np.argmin(mu))]:.3f} GHz; "
      f"GRF2013 |Gamma_in| at most {grf.max():.3f}")
print(f"Whole test {time.time() - t0:.0f} s")
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 2)
