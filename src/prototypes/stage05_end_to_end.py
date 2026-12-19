"""Stage 05 end to end: the EPC2038 (datasheet curves) working into the output network as solved in 3D, all harmonics together.

The harmonic balance is drain_hb.py (k = 1 ... 7, self-heating, gate swing for +28.0 dBm at the load, drive as in final_stage_drive.py). The network is
not idealised here: at f0 to 7f0 the drain sees the complex impedance of the field solution at the intrinsic drain (C_OUT and the die inductance
included), and the power at the load follows from the drain current of each harmonic and the solved transfer. So the loss, the detuning and the
harmonic currents are results, not assumptions. The drive is computed at the channel's own frequency.
Reads ../em/stage05/ngsolve/results/stage05_network.json (em.py, analyse.py) and the mask from results/output_network_printed.json. The typical part runs on
the 915 MHz channel at every corner and on the 902 and 928 MHz channels at the design point; the mask is judged on all three. The gate swing is set for +28.0 dBm at the load.
Run: timeout 45 python3 stage05_end_to_end.py
"""
import json, os
import numpy as np
import final_stage_drive as fd
import drain_hb as hb
from epc2038_sizing import V_PA_NOM, V_PA_MIN
from efficiency_budget import overhead_at_drive_mw
HERE = os.path.dirname(os.path.abspath(__file__))
EM = json.load(open(os.path.join(HERE, "../em/stage05/ngsolve/results/stage05_network.json")))
KS = hb.KS
CASE, FG = EM["cases"]["EM"], np.array(EM["f_ghz"])
CHANNELS = (0.915, 0.902, 0.928)                                               # GHz; the sweep holds f0 to 7f0 of each exactly


def network(ch):
    """Z at the intrinsic drain and power at 50 ohm for 1 A (peak) of drain current, f0 to 7f0 of the channel ch [GHz]."""
    idx = [int(np.argmin(np.abs(FG - ch * k))) for k in KS]
    assert max(abs(FG[i] - ch * k) for i, k in zip(idx, KS)) < 1e-6, "the field solution lacks a harmonic of this channel"
    return np.array([complex(*CASE["z_intr"][i]) for i in idx]), np.array([CASE["p_load_w_per_a2"][i] for i in idx])


Z, PL = network(0.915)
MASK = {int(k[0]): v for k, v in json.load(open(os.path.join(HERE, "results/output_network_printed.json")))["mask_dbc"].items()}     # PRD 05 criterion 05-7


def at_power(v_pa, t_board, dev, cs, ch=0.915):
    """Operating point for +28.0 dBm at the load (drain_hb: the gate swing is one of its unknowns)."""
    z, pl = network(ch)
    return hb.operate(z, pl, f"channel {ch*1e3:.0f} MHz, {v_pa:.2f} V, {t_board:.0f} C", f0=ch * 1e9, v_pa=v_pa, t_board=t_board, dev=dev, c_scale=cs)


if __name__ == "__main__":
    print("Network (field solution) at the intrinsic drain: " + ", ".join(f"{k}f {z.real:.1f}{z.imag:+.1f}j" for k, z in zip(KS, Z)) + " ohm")
    print("\ncase                                         gate swing  drain eff  DC to load  I_DC    V_DS peak  T_J    drive     harmonics at the load 2f..7f (dBc)")
    out, vrm = [], hb.ETA_VRM
    for name, (dev, cs) in fd.CORNERS.items():
        for v, t in ((V_PA_NOM, 25.0), (V_PA_MIN, 60.0)) if not out else ((V_PA_NOM, 25.0),):
            r = at_power(v, t, dev, cs)
            tag = f"{name[:30]:30s} {v:.2f} V {t:3.0f} C"
            print(f"{tag}  +/-{r['amp']:.2f} V   {r['eta_d']*100:5.1f} %    {r['eta_load']*100:5.1f} %  {r['i_dc']*1e3:5.1f} mA  {r['vds_pk']:5.1f} V  {r['tj']:4.0f} C  {r['drive']*1e3:5.1f} mW   "
                  + " ".join(f"{h:6.1f}" for h in r["hd"]))
            out.append(dict(case=name, v_pa=v, t_board=t, **r))
    edges = []
    for ch in CHANNELS[1:]:
        dev, cs = next(iter(fd.CORNERS.values()))
        q = at_power(V_PA_NOM, 25.0, dev, cs, ch)
        print(f"typical part, channel {ch*1e3:.0f} MHz  {V_PA_NOM:.2f} V  25 C  +/-{q['amp']:.2f} V   {q['eta_d']*100:5.1f} %    {q['eta_load']*100:5.1f} %  {q['i_dc']*1e3:5.1f} mA  {q['vds_pk']:5.1f} V  {q['tj']:4.0f} C  {q['drive']*1e3:5.1f} mW   "
              + " ".join(f"{h:6.1f}" for h in q["hd"]))
        edges.append(dict(channel_ghz=ch, **q))
    r = out[0]
    over, cell = float(overhead_at_drive_mw(r["drive"] * 1e3)), r["cell_mw"]
    worst = np.max([r["hd"]] + [e["hd"] for e in edges], axis=0)                 # each harmonic at its worst channel, design point
    ok = all(h <= MASK[k] + 0.005 for k, h in zip(range(2, 8), worst))
    print("\nHarmonic currents of the drain over the fundamental, 2f..7f: " + " ".join(f"{q:.3f}" for q in r["ratio"][1:]) + "   (the mask conditions assume 0.424 0.1 0.085 0.1 0.036 0.1)")
    print(f"Whole transmitter at the first case: {r['p_dc']*1e3:.0f} mW into the drain, VRM {vrm*100:.1f} %, everything else {over:.0f} mW: {cell:.0f} mW from the cell for {r['p_load']*1e3:.0f} mW, {r['p_load']*1e3/cell*100:.1f} %")
    print("Mask at the load on the three channels, typical part at the design point (" + ", ".join(f"{k}f {v:g}" for k, v in MASK.items()) + " dBc): "
          + ("met" if ok else "MISSED at " + ", ".join(f"{k}f" for k, h in zip(range(2, 8), worst) if h > MASK[k] + 0.005)))
    json.dump(dict(cases=out, edge_channels=edges, cell_mw=cell, system_efficiency=r["p_load"] * 1e3 / cell, mask_met=ok), open(os.path.join(HERE, "results/stage05_end_to_end.json"), "w"), indent=1)
