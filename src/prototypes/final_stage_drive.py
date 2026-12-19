"""Gate drive, gain and efficiency of the EPC2038 class F final into an idealised network, from the datasheet's typical curves.

The operating point is drain_hb.py's harmonic balance (static device, harmonics 1 ... 7, self-heating, the drive power of R_G, the source inductance
and the bias feed through the input match loss), here with an idealised network:
  Z(f0) = R_L                  R_L from epc2038_sizing.py
  Z(3f0) = |Z3|                the output network's impedance at the die at 3 f0, read from results/output_network_printed.json
  Z(2f0), Z(4f0) ... Z(7f0) = 0  shorted
  power at the antenna = drain power at f0 less the LOSS_DB allowance of epc2038_sizing.py
It answers how much gate swing and drive the stage needs, against the gate swing, the corners and the bias, before the network is solved; the
network as designed (output_network_printed.py) and as field-solved (stage05_end_to_end.py) use the same harmonic balance.
Assumptions that are NOT datasheet data (drain_hb.py): source inductance L_S (0.25 nH from the via geometry, +/-0.1 nH), input match loss 0.3 dB,
the bias feed, and the two process corners (CORNERS).
Run: timeout 45 python3 final_stage_drive.py
"""
import json
import os
import numpy as np
import jax.numpy as jnp
import drain_hb as hb
from drain_hb import CORNERS, I_DQ, L_S, R_BIAS, R_G, C_LO, C_HI, V_PLATEAU, IN_MATCH_LOSS_DB, V_GS_LIMIT, C_ISS_SCALE_MAX
from epc2038_sizing import R_L, V_PA_NOM, V_PA_MIN, LOSS_DB

Z3 = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "output_network_printed.json")))["z3_ohm"]   # ohm, |Z| at the die at 3 f0
Z_IDEAL = jnp.asarray([R_L, 0, Z3, 0, 0, 0, 0], complex)
PL_IDEAL = jnp.asarray([0.5 * R_L * 10 ** (-LOSS_DB / 10), 0, 0, 0, 0, 0, 0])        # W/A^2: antenna power per drain current squared, f0 only
AMP_MAX = 3.4                                                                          # V: largest gate swing searched


def _out(r, what):
    r = hb.check(r, what)
    f = {k: float(v) for k, v in r.items() if np.ndim(v) == 0}
    return dict(amp=f["amp"], vb=f["vb"], vgs_pk=f["vgs_pk"], p_drain=f["p_drain"], p_ant=f["p_load"], i_dc=f["i_dc"], eta_d=f["eta_d"], tj=f["tj"],
                i_pk=f["i_pk"], vds_min=f["vds_min"], vds_pk=f["vds_pk"], v3_over_v1=f["v3_over_v1"], p_rg=f["p_rg"], p_ls=f["p_ls"], p_bias=f["p_bias"],
                p_drive=f["drive"], gain_db=10 * np.log10(f["p_drain"] / f["drive"]), c_in=f["q1"] / f["amp"])


def solve(v_pa, amp, idq, t_board, dev, c_scale=1.0, l_s=L_S, r_bias=R_BIAS):
    """Steady state for one gate swing amp [V] (drain_hb with the gate swing fixed)."""
    vb = hb.bias(dev.get("ron_scale", 1.0), dev.get("gm_scale", 1.0), idq)
    p = hb.params(v_pa=v_pa, t_board=t_board, dev=dev, c_scale=c_scale, idq=idq, l_s=l_s, r_bias=r_bias, vgs_peak=vb + amp)
    return _out(hb.point(Z_IDEAL, PL_IDEAL, p, hb.U0), f"gate swing {amp} V")


def at_power(p_ant, v_pa, idq, t_board, dev, c_scale=1.0, l_s=L_S, r_bias=R_BIAS):
    """Steady state for the antenna power p_ant [W] (drain_hb solves the gate swing); None if it needs more than AMP_MAX of gate swing."""
    r = hb.point(Z_IDEAL, PL_IDEAL, hb.params(v_pa=v_pa, t_board=t_board, dev=dev, c_scale=c_scale, idq=idq, l_s=l_s, r_bias=r_bias, p_load=p_ant), hb.U0)
    if not float(r["residual"]) < hb.TOL_A or float(r["amp"]) > AMP_MAX:
        return None
    return _out(r, f"{p_ant*1e3:.0f} mW at the antenna")


def line(r):
    return (f"   +/-{r['amp']:.2f} V  {r['vgs_pk']:.2f} V   {10*np.log10(r['p_ant']*1e3):5.2f} dBm  {r['eta_d']*100:4.1f} %  "
            f"{r['i_dc']*1e3:5.1f} mA  {r['i_pk']*1e3:3.0f} mA  {r['vds_min']:4.2f} V  {r['tj']:3.0f} C   "
            f"{r['p_rg']*1e3:4.1f} + {r['p_ls']*1e3:4.1f} + {r['p_bias']*1e3:3.1f} mW -> {r['p_drive']*1e3:5.1f} mW  "
            f"{10*np.log10(r['p_drive']*1e3):5.2f} dBm  {r['gain_db']:4.1f} dB")


HEAD = ("   gate swing  peak V_GS  antenna    drain eff  I_DC     I_pk    V_DS min  T_J     R_G + L_S + bias feed, with match loss"
        "   at driver  gain")

if __name__ == "__main__":
    IDQ = I_DQ
    print(f"EPC2038 class F final at 915 MHz: R_L = {R_L:.1f} ohm, |Z(3f)| = {Z3:.0f} ohm, network loss {LOSS_DB:.2f} dB")
    print(f"Gate: R_G {R_G} ohm, C {C_LO*1e12:.2f} / {C_HI*1e12:.2f} pF below / above {V_PLATEAU} V, L_S {L_S*1e9:.2f} nH, "
          f"bias feed {R_BIAS:.0f} ohm, input match loss {IN_MATCH_LOSS_DB} dB; quiescent current {IDQ*1e3:.0f} mA")
    print(f"\n1. Typical part, V_PA = {V_PA_NOM:.2f} V, board at 25 C: output against gate swing")
    print(HEAD)
    for a in (0.8, 1.0, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2, 2.4, 2.6, 2.8):
        print(line(solve(V_PA_NOM, a, IDQ, 25.0, {})))
    print("\n2. Gate swing needed for a fixed antenna power (+28.0 dBm is the requirement, +28.7 dBm the sizing's typical figure)")
    print("   case                                              " + HEAD.strip())
    rows = []
    for name, (dev, cs) in CORNERS.items():
        for v_pa, tb, p_dbm in ((V_PA_NOM, 25.0, 28.0), (V_PA_NOM, 25.0, 28.7), (V_PA_NOM, 60.0, 28.0), (V_PA_MIN, 60.0, 28.0), (V_PA_NOM, -20.0, 28.0)):
            p = 10 ** (p_dbm / 10) / 1e3
            r = at_power(p, v_pa, IDQ, tb, dev, cs)
            tag = f"{name[:36]:36s} {v_pa:.2f} V {tb:3.0f} C {p_dbm:.1f} dBm"
            if r is None:
                r = solve(v_pa, AMP_MAX, IDQ, tb, dev, cs)
                print(f"   {tag}: not reached; at +/-3.4 V the antenna power is {10*np.log10(r['p_ant']*1e3):.2f} dBm")
                rows.append((name, v_pa, tb, p_dbm, None))
                continue
            flag = "  > 6 V gate rating" if r["vgs_pk"] > V_GS_LIMIT else ""
            print(f"   {tag}" + line(r) + flag)
            rows.append((name, v_pa, tb, p_dbm, r))
    print(f"\n3. What moves the gain (typical part, {V_PA_NOM:.2f} V, board 25 C, +28.0 dBm at the antenna)")
    base = at_power(0.631, V_PA_NOM, IDQ, 25.0, {})
    print(f"   reference                                   {base['p_drive']*1e3:5.1f} mW  {base['gain_db']:4.1f} dB")
    for label, kw in (("source inductance 0.15 nH", dict(l_s=0.15e-9)), ("source inductance 0.35 nH", dict(l_s=0.35e-9)),
                      ("bias feed 2.2 kohm instead of 470 ohm", dict(r_bias=2200.0)), ("gate capacitance at its maximum (x1.2)", dict(c_scale=C_ISS_SCALE_MAX))):
        r = at_power(0.631, V_PA_NOM, IDQ, 25.0, {}, **kw)
        print(f"   {label:43s} {r['p_drive']*1e3:5.1f} mW  {r['gain_db']:4.1f} dB")
    for idq in (0.002, 0.005, 0.020, 0.030):
        r = at_power(0.631, V_PA_NOM, idq, 25.0, {})
        print(f"   quiescent current {idq*1e3:2.0f} mA (bias {r['vb']:.2f} V)        {r['p_drive']*1e3:5.1f} mW  {r['gain_db']:4.1f} dB   "
              f"drain eff {r['eta_d']*100:.1f} % (reference {base['eta_d']*100:.1f} %), gate swing +/-{r['amp']:.2f} V")
    json.dump({"reference": {k: float(v) for k, v in base.items()},
               "cases": [dict(case=n, v_pa=v, t_board=t, p_ant_dbm=p, **({k: float(x) for k, x in r.items()} if r else {"reached": False}))
                         for n, v, t, p, r in rows]},
              open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "final_stage_drive.json"), "w"), indent=1)
