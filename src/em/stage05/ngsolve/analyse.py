"""Report of the field solution of em.py with the capacitors attached (network.py), beside the circuit model. Run: python3 analyse.py"""
import json, math, os
import numpy as np
import network as nw
from network import HERE
run = np.load(os.path.join(HERE, "results/stage05_8port_Y.npz"))
F, Z = run["f"], np.array([np.linalg.inv(y) for y in run["Y"]])
ADAPT = json.load(open(os.path.join(HERE, "results/adaption.json")))
sets = {"circuit model": nw.circuit(F), "EM": [nw.two_port(z, f) for z, f in zip(Z, F)]}
print(f"Mesh: {int(run['tets'])} tetrahedra, {int(run['ndof'])} unknowns, order 3, adaption {'converged' if ADAPT['converged'] else 'NOT converged'}; largest reciprocity error {float(run['recip']):.1e}")
print("Series inductance attached to each port sheet, 1.83 GHz (nH): " + ", ".join(f"{n} {s['series_nh']:.3f}" for n, s in nw.SHEET.items()))
store = {"tets": int(run["tets"]), "unknowns": int(run["ndof"]), "f_ghz": list(F / 1e9), "cases": {}}
met = {}
for nm, ms in sets.items():
    q = [nw.quantities(m, f) for m, f in zip(ms, F)]
    met[nm] = nw.metrics({round(f / nw.F0): v for f, v in zip(F, q) if abs(f / nw.F0 - round(f / nw.F0)) < 1e-6})
    print(f"\n{nm}\n  f GHz    Z at P1 (ohm)          Z at RP_05_INTR (ohm)       loss dB   |S11| dB  |S21| dB")
    for f, (zp, vi, loss, pl), m in zip(F, q, ms):
        s = nw.s_of(m)
        print(f"  {f/1e9:6.3f}  {zp.real:8.2f} {zp.imag:+8.2f}j     {vi.real:8.2f} {vi.imag:+8.2f}j     {loss:7.3f}   {20*math.log10(abs(s[0,0])):7.2f}   {20*math.log10(abs(s[1,0])):7.2f}")
    store["cases"][nm] = dict(z_p1=[[v[0].real, v[0].imag] for v in q], z_intr=[[v[1].real, v[1].imag] for v in q], loss_db=[v[2] for v in q], p_load_w_per_a2=[v[3] for v in q], metrics={k: v[0] for k, v in met[nm].items()})
print("\nConditions          design   circuit model         EM   design    mask (PRD 05-7)")
for k, (v, lim, u) in met["EM"].items():
    ok = v >= lim if k == "Z3f" else v <= lim + 0.005
    mask = nw.net.MASK.get(int(k[0]), lim) if k[1:] == "f" else lim
    acc = v >= mask if k == "Z3f" else v <= mask + 0.005
    print(f"  {k:12s} {lim:12.3f}   {met['circuit model'][k][0]:12.3f} {v:12.3f}   {'met' if ok else 'missed':7s} {mask:8.3g} {'met' if acc else 'MISSED'}   {u}")
with open(os.path.join(HERE, "results/stage05.s2p"), "w") as fh:
    fh.write("! Stage 05 output network, NGSolve order 3, adaptive mesh. Port 1: drain to both source lands. Port 2: board edge, 50 ohm line to ground plane.\n# GHZ S RI R 50\n")
    for f, m in zip(F, sets["EM"]):
        s = nw.s_of(m)
        fh.write(f"{f/1e9:.6f} " + " ".join(f"{v.real:.8e} {v.imag:.8e}" for v in (s[0, 0], s[1, 0], s[0, 1], s[1, 1])) + "\n")
print("\nConvergence over the passes. Remaining error: estimate for the worst of the six goals, in units of its tolerance\n    unknowns   remaining      Z intrinsic, 915 MHz (ohm)   loss dB   |Z| 2f (ohm)   |Z| 3f (ohm)")
store["convergence"] = []
for p in ADAPT["passes"]:
    q = []
    for z, f in zip(p["z"], ADAPT["f_adapt_ghz"]):
        q.append(nw.quantities(nw.two_port(np.array([complex(*c) for c in z]).reshape(8, 8), f * 1e9), f * 1e9))
    r = [p["unknowns"], p["remaining"], q[0][1].real, q[0][1].imag, q[0][2], abs(q[1][1]), abs(q[2][1])]
    store["convergence"].append(r)
    print("  {:9d}    {:8.2f}        {:7.2f} {:+7.2f}j            {:7.3f}     {:8.2f}     {:8.1f}".format(*r))
json.dump(store, open(os.path.join(HERE, "results/stage05_network.json"), "w"), indent=1)
