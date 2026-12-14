"""Attach the capacitors to the 8-port field solution of em.py and compare the two-port P1 -> P2 with the circuit model.

Field solution and circuit model are compared at the same plane: the drain land against the source lands (P1). On the circuit side
that is RP_05_PAD plus the drain neck L_BOARD. The intrinsic impedance adds the die inductance L_DIE and the output capacitance.

Capacitors: Murata's measured impedance of each part (src/circuit/murata_caps.py) across the gap of its site. Murata removes its lands and
vias, so the data is the part alone. Two readings, neither exact, until the body itself is modelled (task 05-EM-1 b); Murata's
fixture has its ground 0.10 to 0.16 mm below the part and our board 0.762 mm, which neither reading corrects:
  "part"       the whole measured impedance is put across the gap. The field solution also holds the inductance of the flat
               sheet across that gap, so this counts some inductance twice
  "part-gap"   the line inductance of that sheet (its length and width over our ground) is taken off
The V_PA bypass has no part number yet: 100 pF with the impedance of the 47 pF part's inductance and resistance.
Run: python3 analyse.py
"""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../../../geometry"))
import stage05 as g
os.chdir(os.path.join(g.ROOT, "prototypes")); sys.path.insert(0, ".")
import output_network_printed as net
from epc2038_sizing import R_L, C_OUT, L_DIE, L_BOARD
PORTS = ["P1", "P2", "CH", "C2", "C3", "C4", "CB", "CBY"]
res = json.load(open(os.path.join(g.ROOT, g.PAR["network"])))
VAL = res["values"]
CAPS = [VAL["CH_pF"], VAL["C2_pF"], VAL["C3_pF"], VAL["C4_pF"], VAL["CB_pF"], g.PAR["bypass_pF"]]
run = np.load(os.path.join(HERE, "results/stage05_8port_Y.npz"))
F, YF = run["f"], run["Y"]
ADAPT = json.load(open(os.path.join(HERE, "results/adaption.json")))
MUR = json.load(open("data/murata_gjm1555.json"))["parts"]
LAY = g.layout()["ports"]
SITES = list(zip(PORTS[2:], CAPS))
GAP = {n: float(net.per_length(LAY[n][0][2] * 1e-3)[0]) * LAY[n][0][3] * 1e-3 for n, c in SITES}       # H
CASES = {"part": 0.0, "part-gap": 1.0}


def z_cap(n, c, f, off):
    w, m = 2 * math.pi * f, MUR[f"{c:g}" if f"{c:g}" in MUR else "47"]
    # interpolate the smooth parts (resistance and inductance), not the reactance itself
    fr = np.array(m["f_hz"]); wr = 2 * math.pi * fr
    ind = (np.array(m["x_ohm"]) + 1 / (wr * m["c_pf"] * 1e-12)) / wr
    cap = m["c_pf"] if f"{c:g}" in MUR else c
    return np.interp(f, fr, m["r_ohm"]) + 1j * (w * (np.interp(f, fr, ind) - off * GAP[n]) - 1 / (w * cap * 1e-12))


def two_port(y, f, off):
    z = [z_cap(n, c, f, off) for n, c in SITES]
    yii = y[2:, 2:] + np.diag(1 / np.array(z))
    return y[:2, :2] - y[:2, 2:] @ np.linalg.solve(yii, y[2:, :2])


def abcd_y(y):
    return -y[1, 1] / y[1, 0], -1 / y[1, 0], -(y[0, 0] * y[1, 1] - y[0, 1] * y[1, 0]) / y[1, 0], -y[0, 0] / y[1, 0]


def circuit(f):
    import jax.numpy as jnp
    x = jnp.array([VAL[n] for n in net.NAMES])
    a, b, c, d = (np.asarray(q) for q in net.network(x, jnp.asarray(res["calibration"]), net.KL0, net.TOL0, jnp.asarray(f)))
    zs = 2j * np.pi * f * L_BOARD
    return [(a[i] + zs[i] * c[i], b[i] + zs[i] * d[i], c[i], d[i]) for i in range(len(f))]


def s_of(m):
    a, b, c, d = m
    n = a + b / 50 + c * 50 + d
    return np.array([[a + b / 50 - c * 50 - d, 2 * (a * d - b * c)], [2, -a + b / 50 - c * 50 + d]]) / n


def quantities(ms, f):
    """Per frequency: Z at P1 with 50 ohm at P2, Z at the intrinsic drain, loss [dB], |V_load / I_drain|^2 measure."""
    out = []
    for (a, b, c, d), fi in zip(ms, f):
        w = 2 * math.pi * fi
        zp = (a * 50 + b) / (c * 50 + d)
        vi = 1 / (1j * w * C_OUT + 1 / (1j * w * L_DIE + zp))
        pl = abs(vi * zp / (1j * w * L_DIE + zp) / (a + b / 50)) ** 2 / 100
        loss = 10 * math.log10(((a + b / 50) * np.conj(c + d / 50)).real * 50)
        out.append((zp, vi, loss, pl))
    return out


def harmonics(q):
    at = {round(fi / net.F0): qi for fi, qi in zip(F, q) if abs(fi / net.F0 - round(fi / net.F0)) < 1e-6}
    hd = {}
    for k, r, lim in net.LIMITS:
        if k in at and 1 in at:
            clamp = min(1.0, abs(at[1][1]) / 3 / (r * abs(at[k][1])))
            hd[k] = 20 * math.log10(r * clamp) + 10 * math.log10(at[k][3] / at[1][3])
    return hd


sets = {"circuit model": circuit(F)}
for nm, off in CASES.items():
    sets[f"EM, Murata {nm}"] = [abcd_y(two_port(y, f, off)) for y, f in zip(YF, F)]
print(f"Mesh: {int(run['tets'])} tetrahedra, {int(run['ndof'])} unknowns, order 2, adaption {'converged' if ADAPT['converged'] else 'NOT converged'}; largest reciprocity error {float(run['recip']):.1e}")
print("Line inductance of the sheet across each gap (nH): " + ", ".join(f"{n} {v*1e9:.3f}" for n, v in GAP.items()))
store = {"tets": int(run["tets"]), "unknowns": int(run["ndof"]), "f_ghz": list(F / 1e9), "cases": {}}
for nm, ms in sets.items():
    q = quantities(ms, F); hd = harmonics(q)
    print(f"\n{nm}\n  f GHz    Z at P1 (ohm)          Z at RP_05_INTR (ohm)       loss dB   |S11| dB  |S21| dB")
    for fi, (zp, vi, loss, pl), m in zip(F, q, ms):
        s = s_of(m)
        print(f"  {fi/1e9:6.3f}  {zp.real:8.2f} {zp.imag:+8.2f}j     {vi.real:8.2f} {vi.imag:+8.2f}j     {loss:7.3f}   {20*math.log10(abs(s[0,0])):7.2f}   {20*math.log10(abs(s[1,0])):7.2f}")
    print("  harmonics at the load (dBc): " + ", ".join(f"{k}f {v:.1f}" for k, v in hd.items()))
    store["cases"][nm] = dict(z_p1=[[z[0].real, z[0].imag] for z in q], z_intr=[[z[1].real, z[1].imag] for z in q], loss_db=[z[2] for z in q], harmonics_dbc=hd)
json.dump(store, open(os.path.join(HERE, f"results/stage05_network.json"), "w"), indent=1)
for nm, tag in (("EM, Murata part", "murata_part"), ("EM, Murata part-gap", "murata_part_minus_gap")):
    with open(os.path.join(HERE, f"results/stage05_{tag}.s2p"), "w") as fh:
        fh.write(f"! Stage 05 output network, NGSolve order 2, adaptive mesh. Port 1: drain to both source lands. Port 2: board edge, 50 ohm line to ground plane. {nm}.\n# GHZ S RI R 50\n")
        for fi, m in zip(F, sets[nm]):
            s = s_of(m)
            fh.write(f"{fi/1e9:.6f} " + " ".join(f"{v.real:.8e} {v.imag:.8e}" for v in (s[0, 0], s[1, 0], s[0, 1], s[1, 1])) + "\n")
print("\nConvergence of the network quantities over the passes (Murata part):\n  tetrahedra   Z at P1, 915 MHz (ohm)   loss dB   Z at P1, 2745 MHz (ohm)")
conv = []
for p in ADAPT["passes"]:
    ms = []
    for q, f in zip(p["s"], ADAPT["f_adapt_ghz"]):
        sm = np.array([complex(*c) for c in q]).reshape(8, 8)
        ms.append(abcd_y(two_port(np.linalg.solve(np.eye(8) + sm, np.eye(8) - sm) / 50, f * 1e9, CASES["part"])))
    q = quantities(ms, [f * 1e9 for f in ADAPT["f_adapt_ghz"]])
    conv.append([p["tets"], q[0][0].real, q[0][0].imag, q[0][2], q[1][0].real, q[1][0].imag])
    print("  {:9d}    {:7.2f} {:+7.2f}j        {:7.3f}     {:6.2f} {:+7.2f}j".format(*conv[-1]))
store["convergence"] = conv
json.dump(store, open(os.path.join(HERE, "results/stage05_network.json"), "w"), indent=1)
