"""Final stage, post-processing: acceptance. The stored field result of the stored design (field.load: the 21-port of both stages at the sweep
frequencies) with the parts attached (network.py), beside the circuit models, and the combined acceptance table of the final stage.
Run: timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python analyse.py   (a readout: no field solution; field.py must have solved the stored design)

Acceptance rows (limit, circuit model, field), the conditions of output_network_printed.py and of the field step lengths.py:
  stage 05     2f ... 7f against the mask (worst channel) as output_network_printed.LIMITS
  final stage  battery-to-RF efficiency on each channel at least SYS-3 (efficiency_budget.SYS3_MIN): drain_hb.py on the network (typical part, design
               point), the drain's DC power through the VRM plus the overhead with the driver at the design's quiescent current (network.battery_to_rf)
  input stage  |Gamma| at RF_OUT on each channel (the GRF2013's data are into 50 ohm, no load pull), drive margin at the design point and hot with
               V_PA low (network.input_rows)
Information rows (no pass or fail): reflection at the die (05-4), |Z(2f)|, |Z(3f)| (05-5), the network loss, the drain efficiency against the budget's
break-even, the input match loss.
  stability    the final from RF_OUT to P2 with the die's small-signal model at the bias point, 10 MHz to the top of the sweep (network.stability_j;
               below the lowest solved frequency the quasi-static extension network.quasi_static, whose error at field.F_CHECK is printed), in its own
               terminations: the loop of the GRF2013's output and the final's input |S22_GRF| |S11| < 1, and |Gamma_in| of the GRF2013 loaded by the final
               < 1; information: the least mu (unconditional stability) at the bias point and at the largest g_m of the design point's load line
  layout       stage 05 inside 12 x 12 mm, no clearance violation (final_stage.check); the outline of both stages with J1 is information
Writes results/final_stage_acceptance.json, results/final_stage_acceptance.txt, results/stage05_network.json (read by stage05_end_to_end.py and
test_drain_hb.py) and results/stage05.s2p.
"""
import json, math, os
import numpy as np
import jax.numpy as jnp
import network as nw
from network import HERE
import field
hb, net, inp, g, eb = nw.hb, nw.net, nw.inp, nw.g, nw.eb
run = field.load()
F, Z = np.asarray(run["f_sweep"]) * 1e9, np.asarray(run["z_sweep"])
ZC = {f: nw.terms(f) for f in F}
at_f = lambda f: int(np.argmin(np.abs(F - f)))
LINES = []


def say(s=""):
    print(s)
    LINES.append(s)


sets = {"circuit model": nw.circuit(F), "EM": [nw.two_port(z, f, ZC[f]) for z, f in zip(Z, F)]}
say(f"Field result of the geometry {field.geometry_key(g.layout())}. Mesh: {int(run['tets'])} tetrahedra, {int(run['ndof'])} unknowns, order {field.ORDER}, adaption {'converged' if run['converged'] else 'NOT converged'}; "
    f"largest reciprocity error {float(run['recip']):.1e}")
say("Series inductance attached to each capacitor's port sheet, 1.83 GHz (nH): " + ", ".join(f"{n} {s['series_nh']:.3f}" for n, s in nw.SHEET.items()))
store = {"tets": int(run["tets"]), "unknowns": int(run["ndof"]), "f_ghz": list(F / 1e9), "cases": {}}
met, quant = {}, {}
for nm, ms in sets.items():
    q = [nw.quantities(m, f) for m, f in zip(ms, F)]
    quant[nm] = q
    met[nm] = nw.band_metrics({c: {k: q[at_f(c * k)] for k in range(1, 8)} for c in nw.CHANNELS})
    say(f"\nStage 05, {nm} (G terminated by the die's gate, RF_OUT by 50 ohm)\n  f GHz    Z at P1 (ohm)          Z at RP_05_INTR (ohm)       loss dB   |S11| dB  |S21| dB")
    for f, (zp, vi, loss, pl), m in zip(F, q, ms):
        s = nw.s_of(m)
        say(f"  {f/1e9:6.3f}  {zp.real:8.2f} {zp.imag:+8.2f}j     {vi.real:8.2f} {vi.imag:+8.2f}j     {loss:7.3f}   {20*math.log10(abs(s[0,0])):7.2f}   {20*math.log10(abs(s[1,0])):7.2f}")
    store["cases"][nm] = dict(z_p1=[[v[0].real, v[0].imag] for v in q], z_intr=[[v[1].real, v[1].imag] for v in q], loss_db=[v[2] for v in q], p_load_w_per_a2=[v[3] for v in q],
                              metrics={k: v[0] for k, v in met[nm].items()})

rows = []                                                               # (group, name, limit, kind, circuit, field)
for k, (v, lim, u) in met["EM"].items():
    rows.append(("stage 05", k + (" (worst channel)" if k[0].isdigit() else " (information)"), lim, "max" if k[0].isdigit() else "info", met["circuit model"][k][0], v))
eff = {}
for nm in sets:
    eff[nm] = []
    for c in nw.CHANNELS:
        z7 = [quant[nm][at_f(c * k)][1] for k in range(1, 8)]
        p7 = [quant[nm][at_f(c * k)][3] for k in range(1, 8)]
        eff[nm].append(hb.operate(z7, p7, f"{nm}, {c / 1e6:.0f} MHz", f0=c))
for i, c in enumerate(nw.CHANNELS):
    e, fi = eff["EM"][i], at_f(c)
    bt = float(nw.battery_to_rf(Z[fi], F[fi], ZC[F[fi]], e["p_dc"], e["p_load"], e["q1"], e["amp"], e["p_ls"])[0])
    ec = eff["circuit model"][i]
    rows.append(("final stage", f"battery-to-RF (SYS-3), {c / 1e6:.0f} MHz", eb.SYS3_MIN, "min", ec["p_load"] * 1e3 / ec["cell_mw"], bt))
for i, c in enumerate(nw.CHANNELS):
    rows.append(("stage 05", f"drain efficiency against its break-even (information), {c / 1e6:.0f} MHz", net.ETA_D_MIN, "info", eff["circuit model"][i]["eta_d"],
                 eff["EM"][i]["eta_d"]))

IS = json.load(open(os.path.join(g.ROOT, "prototypes/results/input_stage.json")))
circ_in = {}
for f, gam, zin, eta, loss_m in IS["B"]["band"]:
    circ_in[f"|Gamma| at RF_OUT, {f / 1e6:.0f} MHz"], circ_in[f"match loss, {f / 1e6:.0f} MHz"] = gam, loss_m
for (label, _), i_ma, key in zip((nw.CASES[0], nw.CASES[-1]), inp.I_DRV_MA, ("design_25mA", "hot_40mA")):
    circ_in[f"drive margin, {label} ({i_ma:.0f} mA)"] = IS["margin_db"][key]
for name, (v, lim, kind) in nw.input_rows(lambda f: Z[at_f(f)], lambda f: ZC[F[at_f(f)]]).items():
    rows.append(("input stage", name, lim, kind, circ_in[name], v))

# stability: the solved frequencies from the lowest point of the log grid up, the quasi-static extension below it
gm_b, gds_b = nw.bias_point()
i0 = [at_f(f * 1e9) for f in field.F_LOW]
zq = lambda f: nw.quasi_static(Z[i0], F[i0], f)
ic = at_f(field.F_CHECK * 1e9)
qs_err = float(np.abs(zq(F[ic]) - Z[ic]).max() / np.abs(Z[ic]).max())
f_low = np.geomspace(10e6, field.F_GRID[0] * 1e9, 40, endpoint=False)
fs = np.r_[f_low, F[F >= field.F_GRID[0] * 1e9 - 1]]
zs = [zq(f) for f in f_low] + [z for z, f in zip(Z, F) if f >= field.F_GRID[0] * 1e9 - 1]
z7 = [quant["EM"][at_f(nw.F0 * k)][1] for k in range(1, 8)]
p7 = [quant["EM"][at_f(nw.F0 * k)][3] for k in range(1, 8)]
gm_l, gds_l = nw.load_line_point(hb.check(hb.point(jnp.asarray(z7), jnp.asarray(p7), hb.params(), hb.U0), "the load line at 915 MHz"), z7)
stab = {}
for tag, (gm, gds) in (("bias point", (gm_b, gds_b)), ("largest g_m on the load line", (gm_l, gds_l))):
    r = [nw.stability_j(z, f, nw.terms(f), gm, gds) for z, f in zip(zs, fs)]
    mu = np.array([float(q[0]) for q in r])
    s11 = np.array([complex(q[4]) for q in r])
    stab[tag] = dict(gm=gm, gds=gds, mu=mu.tolist(), mu_load=[float(q[1]) for q in r], k=[float(q[2]) for q in r], min_mu=float(mu.min()), f_min=float(fs[int(np.argmin(mu))]),
                     grf=nw.grf_gamma_in(fs, s11).tolist(), loop=(np.abs(s11) * nw.grf_s22_max(fs)).tolist())
sb, sl = stab["bias point"], stab["largest g_m on the load line"]
rows.append(("stability", f"loop GRF2013 output - final input |S22 S11|, bias point (g_m {gm_b * 1e3:.0f} mS), 10 MHz - {fs[-1] / 1e9:.1f} GHz", 1.0, "max", float("nan"),
             max(sb["loop"])))
rows.append(("stability", "GRF2013 |Gamma_in| with the final as its load, largest", 1.0, "max", max(r_["max_gin"] for r_ in IS["stability"]["B"].values()), max(sb["grf"])))
rows.append(("stability", f"information: least mu at the bias point (at {sb['f_min'] / 1e9:.3f} GHz)", 1.0, "info", float("nan"), sb["min_mu"]))
rows.append(("stability", f"information: least mu at the largest g_m of the load line, {gm_l * 1e3:.0f} mS (at {sl['f_min'] / 1e9:.3f} GHz)", 1.0, "info", float("nan"),
             sl["min_mu"]))

lay = g.layout()
bad, s5, sa, fits = g.check(lay)
rows.append(("layout", "both stages with J1, larger side [mm] (information)", float("nan"), "info", max(IS["with_stage05_mm"][2] - IS["with_stage05_mm"][0], IS["with_stage05_mm"][3] - IS["with_stage05_mm"][1]), max(sa)))
rows.append(("layout", "stage 05, larger side [mm]", net.OUTLINE, "max", max(json.load(open(os.path.join(g.ROOT, g.PAR["network"])))["stage_outline_mm"]), max(s5)))
rows.append(("layout", "clearance violations at 6 mil", 0, "max", 0, len(bad)))

say(f"\nQuasi-static extension below {field.F_GRID[0]:.1f} GHz (through {', '.join(f'{f:g}' for f in field.F_LOW)} GHz): largest error at {field.F_CHECK} GHz, against the solved Z, "
    f"{qs_err:.1e} of the largest entry")
say("\nAcceptance of the final stage (harmonics: the worst of the 902, 915 and 928 MHz channels)")
say(f"  {'':12s} {'':62s} {'limit':>9s} {'circuit':>11s} {'field':>11s}")
ok_all = True
out_rows = []
for grp, name, lim, kind, c, v in rows:
    ok = {"max": v <= lim + (0.005 if grp == "stage 05" else 1e-6), "min": v >= lim - 1e-6, "info": True}[kind]      # stage-05 rows: 0.005 for the rounding of printed values
    ok_all &= bool(ok)
    say(f"  {grp:12s} {name:62s} {lim:9.3f} {c:11.3f} {v:11.3f}   {'' if kind == 'info' else 'met' if ok else 'MISSED'}")
    out_rows.append(dict(group=grp, row=name, limit=lim, kind=kind, circuit=c, field=v, met=bool(ok)))
say("\nRESULT: " + ("PASS: the field solution accepts both stages" if ok_all else "FAIL: see the rows marked MISSED"))

with open(os.path.join(HERE, "results/stage05.s2p"), "w") as fh:
    fh.write("! Stage 05 output network in the field model of both stages (G: the die's gate, RF_OUT: 50 ohm, parts attached), NGSolve order 3, adaptive mesh.\n"
             "! Port 1: drain to both source lands. Port 2: board edge, 50 ohm line to ground plane.\n# GHZ S RI R 50\n")
    for f, m in zip(F, sets["EM"]):
        s = nw.s_of(m)
        fh.write(f"{f/1e9:.6f} " + " ".join(f"{v.real:.8e} {v.imag:.8e}" for v in (s[0, 0], s[1, 0], s[0, 1], s[1, 1])) + "\n")
say("\nConvergence over the passes (the field's adaption, for its reference-terminated goals), read with the design's parts. Remaining error: the\n"
    "adaption's estimate for the worst of its goals, in units of its tolerance\n"
    "    unknowns   remaining      Z intrinsic, 915 MHz (ohm)   loss dB   |Z| 2f (ohm)   |Z| 3f (ohm)")
store["convergence"] = []
n = len(nw.PORTS)
for p in run["passes"]:
    q = [nw.quantities(nw.two_port(np.array([complex(*c) for c in z]).reshape(n, n), f * 1e9), f * 1e9) for z, f in zip(p["z"], field.F_ADAPT)]
    r = [p["unknowns"], p["remaining"], q[0][1].real, q[0][1].imag, q[0][2], abs(q[1][1]), abs(q[2][1])]
    store["convergence"].append(r)
    say("  {:9d}    {:8.2f}        {:7.2f} {:+7.2f}j            {:7.3f}     {:8.2f}     {:8.1f}".format(*r))
json.dump(store, open(os.path.join(HERE, "results/stage05_network.json"), "w"), indent=1)
json.dump(dict(rows=out_rows, passed=bool(ok_all), quasi_static_error=qs_err, stability={k: dict(v, f_hz=fs.tolist()) for k, v in stab.items()},
               tets=int(run["tets"]), unknowns=int(run["ndof"])), open(os.path.join(HERE, "results/final_stage_acceptance.json"), "w"), indent=1)
open(os.path.join(HERE, "results/final_stage_acceptance.txt"), "w").write("\n".join(LINES) + "\n")
