"""A synthetic 21-port of the final stage built from the circuit models of both stages, in the port order of network.PORTS: the stand-in for a field
solution in test_network.py and test_step.py (no field solution is made by either).

Stage 05 (as test_step.py has always built it): the circuit model's network of output_network_printed.py (lines, loops, T1, the field calibration) with a
port at each capacitor site, at P1 (before the board's drain inductance) and at P2. Input stage: input_stage.py's network B (RF_OUT trace, L_D as its
calibrated line to the cold end, C_BYP and C_DEC to ground, C_BLK, the gate trace, R_BIAS from the gate node to ground). In series with each part's
port lies the difference between the circuit model's part and the one network.py attaches, so that the synthetic 21-port with network.py's terminations
is the circuit models exactly. The ports with no counterpart in the circuit models (C_IN, R_EN and the five feeds) sit on nodes of their own, with
0.1 pF to ground.
Source inductance: P1 and G are referenced to a node 'src' that reaches ground through l_c, the common inductance of the source path that the field holds
(network.py: drain_hb.L_S less L_S_DIE). The drain branch and the gate branch carry -l_c and -(L_S_DIE + l_c) in series, so that the drain loop is the
circuit model's and the gate loop has no reactance of the source path, as input_stage.py's gate model; with l_c = L_S - L_S_DIE the resistance the
drain current makes in the gate loop (L_S_DIE in the die, l_c in the synthetic) is input_stage.py's r_ls.
Unknowns p [mm], lengths.py's order: the five tuning lengths (line lengths of the model), the three loop heights (a loop's line grows by twice the
height), the height of L_D (its line grows by the change), the length of the gate trace, and the T1 fold (no change in the circuit model: T1 keeps
its length; the closer legs' coupling is in the calibration of T1 on its field solution, output_network_printed.calibrate, not in the synthetic).
The capacitor sites of the input stage have no entry in src/em/cap0402/sheet.json until cap0402_sheet.py has been run for them; here they take CBY's
(the same 0402 body, the same sheet width), for the tests only: the tests check the algebra, not the part models.
"""
import json
import numpy as np
import jax
import jax.numpy as jnp
import network as nw
for _n in nw.SITES:
    nw.SHEET.setdefault(_n, dict(nw.SHEET["CBY"]))
net, inp, hb = nw.net, nw.inp, nw.hb
X = jnp.asarray([nw.VAL[n] for n in net.NAMES])
CAL, FC = jnp.asarray(nw.RES["calibration"]), net.FIELD["v"]
KL = net.KL0 * FC[9]
IS = json.load(open("results/input_stage.json"))["B"]
XB, CAL_B = jnp.asarray([IS["values"][n] for n in inp.NB]), jnp.asarray(IS["calibration"])
L_C = hb.L_S - nw.L_S_DIE
S05 = ["n0", "n0p", "n1", "sCH", "tCH", "vCH", "c1", "sBY", "a0", "nA", "s2", "t2", "v2", "a2", "sCB", "nB", "s3", "t3", "v3", "nC", "s4", "t4", "v4"]
INN = ["src", "R", "D", "cold", "cb", "cd", "bk", "gt", "gn", "gx", "rb"]
ISO = ["C_IN", "R_EN", "VPA", "VDD", "VG", "SAW", "TRIM"]
NODES = S05 + INN + ["iso " + n for n in ISO]
IX = {n: i for i, n in enumerate(NODES)}
PORT_NODES = {"P1": ("n0p", "src"), "P2": ("nC", None), "G": ("gx", "src"), "RF_OUT": ("R", None), "CH": ("sCH", "tCH"), "C2": ("s2", "t2"), "C3": ("s3", "t3"),
              "C4": ("s4", "t4"), "CB": ("sCB", "nB"), "CBY": ("sBY", None), "C_BLK": ("bk", "gt"), "C_BYP": ("cb", None), "C_DEC": ("cd", None),
              "R_BIAS": ("rb", None), **{n: ("iso " + n, None) for n in ISO}}


def synthetic(p, f, l_c=L_C, r_bias=None):
    """21-port impedance matrix of the circuit models at f [Hz] for the unknowns p [mm] (lengths.py's order), ports in network.PORTS order. r_bias: None,
    or the termination that R_BIAS is attached as (the input stage's check attaches 470 ohm itself, so that the whole bias feed is in the termination
    whose power is counted, as input_stage.py counts it)."""
    ch, lh, l1, c2, l2, c3, l3, cb, lf, ls2, ls3, c4, l4, wf, w2, w3, w1, d1 = X[:net.IDRV]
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
    # ---- stage 05
    y = shunt(y, "src", 1 / (1j * w * l_c))
    y = series(y, "n0p", "n0", -1j * w * l_c)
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
    # ---- input stage (input_stage.net_b): RF_OUT trace, L_D to the cold end, C_BYP and C_DEC, C_BLK, gate trace, R_BIAS
    ld_nh, wd, lo, lg, wg, cblk, cbyp = XB[0], XB[1], XB[2], XB[3], XB[4], XB[5], XB[6]
    y = two(y, "R", "D", inp.trace(inp.W_O, lo * 1e-3, f).ravel())
    y = two(y, "D", "cold", inp.loop(ld_nh + CAL_B[0] * inp.per_length(wd * 1e-3)[0] * p[8] * 1e-3 * 1e9, wd * 1e-3, CAL_B, f).ravel())
    y = series(y, "cold", "cb", inp.z_cap(cbyp, f, inp.L_VIAS) - nw.z_cap("C_BYP", f))
    y = series(y, "cold", "cd", inp.z_cap(inp.C_DEC_PF, f, inp.L_VIAS) - nw.z_cap("C_DEC", f))
    y = series(y, "D", "bk", inp.z_cap(cblk, f) - nw.z_cap("C_BLK", f))
    y = two(y, "gt", "gn", inp.trace(wg * 1e-3, (lg + p[9]) * 1e-3, f).ravel())
    y = series(y, "gn", "gx", -1j * w * (nw.L_S_DIE + l_c))
    y = series(y, "gn", "rb", inp.R_BIAS - nw.z_res("R_BIAS", f) if r_bias is None else 1e-6)         # 1 uohm: a joint, R_BIAS all in the termination
    for n in ISO:
        y = shunt(y, "iso " + n, 1j * w * 0.1e-12)
    e = jnp.zeros((len(NODES), len(nw.PORTS)))
    for k, n in enumerate(nw.PORTS):
        a, b = PORT_NODES[n]
        e = e.at[IX[a], k].set(1.0)
        if b:
            e = e.at[IX[b], k].set(-1.0)
    return e.T @ jnp.linalg.solve(y, e.astype(complex))


def field_like(p, freqs, l_c=L_C):
    """The synthetic 21-port at the frequencies freqs [GHz]."""
    return jnp.stack([synthetic(p, f * 1e9, l_c) for f in freqs])
