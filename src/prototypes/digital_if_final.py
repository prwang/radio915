"""Digital IF with a 24 mA logic buffer switching a diode mixer: level, masks and power budget (study 00_system/slim_front_end_study.md,
section 3.10).

Chain: 8 stored one-chip patterns, SPI at 78 Mbit/s, Nexperia 74LVC1G34 buffer on +3.0 V, IF filter of if_filter.py (Coilcraft
0805CS-222 + CS in series, LP || CP across; values from results/if_filter.json), Mini-Circuits MCA1-24LH+ diode mixer whose diodes are switched by the IF, LO stage at reduced power, SAW, SAW, driver,
final.
74LVC1G34 (Nexperia data sheet Rev. 7, Tables 5, 7 and 8), VCC 3.0 V: output levels in if_filter.py; tpd 2.0 ns typical, 4.1 ns
maximum; CPD 15 pF; output current limit +/-50 mA.
MCA1-24LH+ (Mini-Circuits data sheet): level 10 (LO +10 dBm), RF input at 1 dB compression +5 dBm, IF current 40 mA maximum, conversion
loss 7.26 dB and L-R isolation 42.42 dB at 901 MHz.
Inputs, all read from result files:
- results/if_filter.json (if_filter.py): the filter, the buffer's output resistance and current.
- results/diode_ring.json (diode_ring.py, ngspice): output and 3-IF product against LO level. That model
  gives 6.0 dB of conversion loss as an ordinary mixer where the MCA1-24LH+ datasheet gives 7.26 dB at 901 MHz; the difference is taken
  off its output (MODEL_OPTIMISM).
- results/efficiency_budget.txt (efficiency_budget.py): antenna power, the loads, the fixed overhead, the driver at the design point,
  battery-to-RF at 3.0 / 3.7 / 4.2 V for the zero-IF design.
Masks: the chain of digital_if.py with the IF port as a soft limiter tanh(g x), g set so that its 3-IF product equals the ring's at the
chosen LO level; LO leaking through the mixer from its datasheet L-R isolation (42 dB at 901 MHz); two SAWs; hard-limiting final.
"""
import ast
import json
import math
import re
import numpy as np
from scipy.optimize import brentq
import digital_if as D
import digital_if_table as T
import diode_ring as RG
import if_filter as F

K, IF, AMP, SAWS = 78, 15, 1.0, 2
LO_MIXER = 6.0                 # dBm at the mixer's LO port (design point, chosen below from the ring results)
MODEL_OPTIMISM = 7.26 - 6.0    # dB: datasheet conversion loss minus the generic ring's, ordinary mode
LINE_DB = 0.3                  # dB between LO stage and mixer, with the 680 ohm PLL tap (start value)
ETA_LO = 0.44                  # efficiency of the saturated LO stage, as for +13 dBm (PRD 02, start value)
ISO_LR = 42.0                  # dB, MCA1-24LH+ L-R isolation at 901 MHz (datasheet)
CPD = 15e-12                   # F, 74LVC1G34 power dissipation capacitance (data sheet Table 8)
U545_MA = 7.35                 # mA, STM32U545 with its converter, 160 MHz, 3.0 V, typical (DS14216 Table 40); outside SYS-3


def ring_at(lo, rows):
    p = np.array([r[0] for r in rows], float)
    return np.interp(lo, p, [r[1] for r in rows]), np.interp(lo, p, [r[2] for r in rows])


if __name__ == "__main__":
    ring = json.load(open("results/diode_ring.json"))
    out_model, h3 = ring_at(LO_MIXER, ring["rows"])
    out = out_model - MODEL_OPTIMISM
    need = ring["target"]
    print(f"Mixer, LO {LO_MIXER:+.1f} dBm: {out_model:.1f} dBm out in the generic ring model, {out:.1f} dBm with the datasheet's "
          f"{MODEL_OPTIMISM:.2f} dB; the driver needs {need:.1f} dBm: margin {out - need:+.1f} dB; 3-IF product {h3:.1f} dBc")
    print(f"  LO needed for {need:.1f} dBm with the correction: "
          f"{brentq(lambda p: ring_at(p, ring['rows'])[0] - MODEL_OPTIMISM - need, -3, 13):+.1f} dBm")
    flt = json.load(open("results/if_filter.json"))
    v_oc, z_th = RG.thevenin(flt, flt["R_BUF"])
    r_ring = math.sqrt((v_oc / ring["i_if_pk"]) ** 2 - z_th.imag ** 2) - z_th.real   # ring port as a resistance, from |V/I|
    zs, zp = F.arms(np.array([F.F_IF]), flt["CS"], flt["LP"], flt["CP"], xp=np)
    i_buf = flt["E_BUF"] / abs(zs[0] + zp[0] * r_ring / (zp[0] + r_ring))
    print(f"74LVC1G34: output resistance {flt['R_BUF']:.1f} ohm typical, {flt['R_BUF_MAX']:.1f} ohm at the data-sheet limits; no series "
          f"resistor. The ring takes {ring['i_if_pk']*1e3:.1f} mA peak, a port of about {r_ring:.0f} ohm; the buffer then gives "
          f"{i_buf*1e3:.1f} mA peak (characterised at 24 mA, limit +/-50 mA; {flt['I_BUF']*1e3:.1f} mA into 50 ohm)")
    for name, rb in (("typical", flt["R_BUF"]), ("data-sheet limits", flt["R_BUF_MAX"])):
        v_if, z_if = RG.thevenin(flt, rb)
        o = RG.run(LO_MIXER, v_if, z_if.real)
        print(f"  buffer {name}: mixer output {o[0] - MODEL_OPTIMISM:.1f} dBm (after the correction), IF {o[3]*1e3:.1f} mA peak")
    print(f"MCA1-24LH+ cross-check: as an ordinary mixer a +10 dBm LO (about {1e3*math.sqrt(2*10e-3/50):.0f} mA peak) handles +5 dBm of signal "
          f"at 1 dB compression; here the IF pumps the ring with {ring['i_if_pk']*1e3:.0f} mA peak and the LO port carries "
          f"{LO_MIXER:+.0f} dBm ({1e3*math.sqrt(2*10**(LO_MIXER/10)*1e-3/50):.1f} mA peak); IF current limit 40 mA")

    # masks
    D.FS, D.IF, T.K, T.t = float(K), float(IF), K, np.arange(K)

    def lc(f):
        return F.transfer(np.where(f == 0, 1.0, np.abs(f)) * 1e6, (flt["CS"], flt["LP"], flt["CP"]), xp=np)[0]
    D.lc = lc
    tt = np.linspace(0, 2 * np.pi, 4096, endpoint=False)
    h3_of = lambda g: 20 * np.log10(abs(np.fft.rfft(np.tanh(g * np.cos(tt)))[3]) / abs(np.fft.rfft(np.tanh(g * np.cos(tt)))[1]))
    g = brentq(lambda g_: h3_of(g_) - h3, 0.05, 50)
    D.LO_SPLIT, D.leak_dbc = 920, LO_MIXER - ISO_LR - out
    print(f"IF port as tanh(g x / x_peak), g = {g:.2f} (3-IF product {h3:.1f} dBc); LO through the mixer {D.leak_dbc:.1f} dBc")
    print("Columns: channel MHz | before the limiter: in band %, EVM %, outside 902-928 dB, from 960 MHz dBc/MHz | after it: the same")
    tab = T.searched_table(IF, AMP)
    chips = np.random.default_rng(1).choice([-1, 1], 1600)
    x = np.exp(0.5j * np.pi * np.cumsum(np.repeat(chips, K)) / K)
    shape = lambda w: np.tanh(g * w / np.abs(w).max())
    for ch in (903., 909., 915., 920., 921., 924., 927.):
        D.chain("buffer, LC, switched ring, 2 SAW", x, T.play(tab, 0, chips), ch, saws=SAWS, ifshape=shape)

    # power budget
    txt = open("results/efficiency_budget.txt").read()
    p_ant = float(re.search(r"P_ant = (\d+) mW", txt).group(1))
    l28 = ast.literal_eval(re.search(r"2\.8 V loads \[mW\]: (\{.*\})", txt).group(1))
    l30 = ast.literal_eval(re.search(r"3\.0 V loads without the driver \[mW\]: (\{.*\})", txt).group(1))
    cp = float(re.search(r"charge-pump supply from V_PA: [\d.]+ mW -> ([\d.]+) mW from the cell", txt).group(1))
    fixed = float(re.search(r"fixed overhead .*?: (\d+) mW", txt).group(1))
    row = re.search(r"typical part, 8\.28 V, board 25 C, 10 mA\s+([\d.]+) %\s+([\d.]+) mW\s+([\d.]+) dBm\s+(\d+) mW\s+(\d+) mA\s+(\d+) mW"
                    r"\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", txt)
    drv_mw, drv_ma, over = float(row.group(4)), float(row.group(5)), float(row.group(6))
    eta_old = [float(row.group(i)) for i in (7, 8, 9)]
    lo_old = l30["LO output stage (+13 dBm)"]
    lo_new = 10 ** ((LO_MIXER + LINE_DB) / 10) / ETA_LO
    buf = i_buf / math.pi * 3.0 * 1e3                         # rail current = half-wave of the IF current
    buf += CPD * 3.0 ** 2 * K / 4 * 1e6 * 1e3                 # CPD at half a toggle per bit: K/4 MHz of input frequency
    eb = 0.90                                                 # buck efficiency, ETA_BUCK of efficiency_budget.py
    over_new = over + (lo_new + buf - lo_old) / eb
    print("\nPower, design point (+28.0 dBm at the antenna, typical final, 25 C)")
    print(f"  {'load':44s} {'rail':>8s} {'mW on rail':>11s} {'mW from cell':>13s}")
    for k_, v in l28.items():
        print(f"  {k_:44s} {'2.8 V':>8s} {v:11.1f} {v*3.0/2.8/eb:13.1f}")
    print(f"  {'LO stage, +' + format(LO_MIXER + LINE_DB, '.1f') + ' dBm (was +13 dBm, ' + format(lo_old, '.0f') + ' mW)':44s} {'3.0 V':>8s} "
          f"{lo_new:11.1f} {lo_new/eb:13.1f}")
    print(f"  {'74LVC1G34, ' + format(i_buf*1e3, '.0f') + ' mA peak at 15 MHz':44s} {'3.0 V':>8s} {buf:11.1f} {buf/eb:13.1f}")
    print(f"  {'driver GRF2013, ' + format(drv_ma, '.0f') + ' mA':44s} {'3.0 V':>8s} {drv_mw:11.1f} {drv_mw/eb:13.1f}")
    print(f"  {'charge-pump supply':44s} {'V_PA':>8s} {'':>11s} {cp:13.1f}")
    print(f"  {'VRM control, protection, pull-ups':44s} {'cell':>8s} {'':>11s} {2.0:13.1f}")
    print(f"  {'overhead (everything but the final)':44s} {'':>8s} {'':>11s} {over_new:13.1f}   (zero-IF design: {over:.0f})")
    for v_cell, e_old in zip((3.0, 3.7, 4.2), eta_old):
        p_final = p_ant / (e_old / 100) - over               # final through the VRM, from the cell
        p_cell = p_final + over_new
        print(f"  cell {v_cell} V: final {p_final:.0f} mW + overhead {over_new:.0f} mW = {p_cell:.0f} mW, {p_cell/v_cell:.0f} mA; "
              f"battery-to-RF {100*p_ant/p_cell:.1f} % (zero-IF: {e_old:.1f} %)")
    print(f"  outside SYS-3: STM32U545 with its converter, about {U545_MA*2.8:.0f} mW at 2.8 V (typical at 160 MHz, peripherals off)")
