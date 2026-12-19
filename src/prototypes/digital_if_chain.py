"""Digital IF modulator (PRD 03): level, gain budget of the driver, masks, and the supply of the buffer and the LO stage.

Chain: 8 stored one-chip patterns (digital_if_table.py), SPI of the STM32U545 at 78 Mbit/s, Nexperia 74LVC1G34 buffer on +3.3 V RF, IF
filter of if_filter.py (Coilcraft 0805CS-222 + 47 pF in series, Coilcraft 0603CS-R10 || 1000 pF across), Mini-Circuits MCA1-24LH+
diode mixer whose diodes are switched by the IF, LO at the mixer at the level output_network_printed.py chooses (its LO_dBm variable, read
from results/output_network_printed.json), SAW, SAW, driver, final.
74LVC1G34 (Nexperia data sheet Rev. 7, Tables 5, 7 and 8) on 3.3 V: output resistance in if_filter.py; tpd 2.0 ns typical, 4.1 ns
maximum; CPD 15 pF; output current limit +/-50 mA.
MCA1-24LH+ (Mini-Circuits data sheet): level 10 (LO +10 dBm), RF input at 1 dB compression +5 dBm, IF current 40 mA maximum, conversion
loss 7.26 dB and L-R isolation 42.42 dB at 901 MHz.
Inputs, all read from result files:
- results/if_filter.json (if_filter.py): the filter, the buffer's output resistance and current.
- results/digital_if_table.json (digital_if_table.py): the 8 patterns.
- results/diode_ring.json (diode_ring.py, ngspice): output, 3-IF product and IF current against LO level (a table, made smooth by
  diode_ring.curve), the level the driver needs, and the generic ring's conversion loss as an ordinary mixer; the difference to the
  MCA1-24LH+ datasheet's 7.26 dB is taken off the ring's output.
- results/output_network_printed.json (output_network_printed.py): the LO level at the mixer chosen with the network and the driver current.
- results/final_stage_drive.json (final_stage_drive.py): drive of the final at the design point and with the board at 60 C and V_PA
  at its minimum.
Masks, at the chosen LO level: the chain of digital_if.py with the IF port as a soft limiter tanh(g x), g set so that its 3-IF product
equals the ring's at that level; and the same at the top of the LO range (information: whether the masks bound the LO level); LO leaking through the mixer from its datasheet L-R isolation; two SAWs; hard-limiting final. The same check with one
SAW shows why the chain has two.
Writes results/digital_if_chain.json: the driver's input from the SAWs against the LO level at the mixer over the ring's table (typical
buffer, typical SAW loss: drv_in_table) and the LO range of the design variable (+6 dBm to the MCA1-24LH+'s level 10, +10 dBm); at the
chosen LO, the LO at the mixer and at the LO stage, buffer current and supply, mixer output and the driver's input. Read by
efficiency_budget.py, which gives the driver's input as a function of the LO level to output_network_printed.py.
"""
import json
import math
import numpy as np
from scipy.optimize import brentq
import digital_if as D
import digital_if_table as T
import diode_ring as RG
import if_filter as F
import grf2013

LO_MIXER = json.load(open("results/output_network_printed.json"))["lo_mixer_dbm"]   # dBm at the mixer's LO port, chosen by output_network_printed.py
CL_DATASHEET = 7.26            # dB, MCA1-24LH+ conversion loss at 901 MHz (datasheet)
LINE_DB = 0.3                  # dB between LO stage and mixer, with the PLL tap (start value; tap and line: tasks 01-EM-1, 02-EM-2)
ISO_LR = 42.0                  # dB, MCA1-24LH+ L-R isolation at 901 MHz (datasheet)
CPD = 15e-12                   # F, 74LVC1G34 power dissipation capacitance (data sheet Table 8)
SAW_MAX_DB = 3.0               # dB, SF2098H maximum insertion loss (datasheet)


def ring_at(lo, rows):
    """Ring output [dBm], 3-IF product [dBc] and IF current peak [A] at the LO level lo, from the table by diode_ring.curve."""
    p = [r[0] for r in rows]
    return tuple(float(RG.curve(p, [r[k] for r in rows])(lo)) for k in (1, 2, 3))


if __name__ == "__main__":
    ring = json.load(open("results/diode_ring.json"))
    flt = json.load(open("results/if_filter.json"))
    drive = json.load(open("results/final_stage_drive.json"))
    optimism = CL_DATASHEET - ring["conv_loss_ordinary"]
    out_model, h3, i_if_pk = ring_at(LO_MIXER, ring["rows"])
    out = out_model - optimism
    need = ring["target"]
    print(f"Generic ring as an ordinary mixer: {ring['conv_loss_ordinary']:.2f} dB conversion loss against {CL_DATASHEET} dB in the "
          f"MCA1-24LH+ datasheet: {optimism:.2f} dB taken off the ring's output")
    print(f"Mixer, LO {LO_MIXER:+.1f} dBm: {out_model:.1f} dBm out in the generic ring model, {out:.1f} dBm after the correction; "
          f"the driver needs {need:.1f} dBm: margin {out - need:+.1f} dB; 3-IF product {h3:.1f} dBc")
    print(f"  LO needed for {need:.1f} dBm: {brentq(lambda p: ring_at(p, ring['rows'])[0] - optimism - need, ring['rows'][0][0], ring['rows'][-1][0]):+.1f} dBm; "
          f"with LO +10 dBm the output is {ring_at(10.0, ring['rows'])[0] - optimism:.1f} dBm")
    v_oc, z_th = RG.thevenin(flt, flt["R_BUF"])
    r_ring = math.sqrt((v_oc / i_if_pk) ** 2 - z_th.imag ** 2) - z_th.real   # ring port as a resistance, from |V/I|
    zs, zp = F.arms(np.array([F.F_IF]))
    i_buf = flt["E_BUF"] / abs(zs[0] + zp[0] * r_ring / (zp[0] + r_ring))
    print(f"74LVC1G34: output resistance {flt['R_BUF']:.1f} ohm typical, {flt['R_BUF_MAX']:.1f} ohm at the data-sheet limits; no series "
          f"resistor. The ring takes {i_if_pk*1e3:.1f} mA peak, a port of about {r_ring:.0f} ohm; the buffer then gives "
          f"{i_buf*1e3:.1f} mA peak (characterised at 24 mA, limit +/-50 mA; {flt['I_BUF']*1e3:.1f} mA into 50 ohm)")
    outs = {"typical": out}
    for name, rb in (("typical", flt["R_BUF"]), ("data-sheet limits", flt["R_BUF_MAX"])):
        v_if, z_if = RG.thevenin(flt, rb)
        o = RG.run(LO_MIXER, v_if, z_if.real)                            # the ring at this LO level directly
        if name == "typical":
            print(f"  buffer typical: mixer output {out:.2f} dBm (after the correction) from the table's curve, {o[0] - optimism:.2f} dBm from the ring "
                  f"run at {LO_MIXER:+.2f} dBm directly; IF {o[3]*1e3:.1f} mA peak")
        else:
            outs[name] = o[0] - optimism
            print(f"  buffer {name}: mixer output {outs[name]:.2f} dBm (after the correction), IF {o[3]*1e3:.1f} mA peak")
    print(f"MCA1-24LH+ cross-check: as an ordinary mixer a +10 dBm LO (about {1e3*math.sqrt(2*10e-3/50):.0f} mA peak) handles +5 dBm of signal "
          f"at 1 dB compression; here the IF pumps the ring with {i_if_pk*1e3:.0f} mA peak and the LO port carries "
          f"{LO_MIXER:+.1f} dBm ({1e3*math.sqrt(2*10**(LO_MIXER/10)*1e-3/50):.1f} mA peak); IF current limit 40 mA")

    # gain budget of the driver (PRD 04)
    hot = [c for c in drive["cases"] if c["case"] == "typical part" and c["t_board"] == 60.0 and c["p_ant_dbm"] == 28.0]
    hot = min(hot, key=lambda c: c["v_pa"])
    print(f"\nGain the driver needs (compressed) and margin against the GRF2013's compressed gain at that drive at {grf2013.I_DRV_HI_MA:.0f} mA, "
          f"the top of its current range (grf2013.py, 3.3 V data); {ring['n_saw']} SAWs")
    print(f"  {'drive of the final':48s} {'mixer':>18s}  SAWs {ring['saw_il']:.1f} dB each   SAWs {SAW_MAX_DB:.1f} dB each")
    for label, p_mw in (("design point", drive["reference"]["p_drive"] * 1e3),
                        (f"board 60 C, V_PA {hot['v_pa']:.2f} V", hot["p_drive"] * 1e3)):
        p = 10 * math.log10(p_mw)
        for name, o in outs.items():
            cells = []
            for il in (ring["saw_il"], SAW_MAX_DB):
                g = p - (o - ring["n_saw"] * il)
                cells.append(f"{g:5.1f} dB ({float(grf2013.gain_db(grf2013.I_DRV_HI_MA, p)) - g:+.1f})")
            print(f"  {label + ': ' + format(p_mw, '.1f') + ' mW, ' + format(p, '+.2f') + ' dBm':48s} {name:>18s}  {cells[0]:>16s}   {cells[1]:>16s}")

    # masks
    tt = np.linspace(0, 2 * np.pi, 4096, endpoint=False)
    h3_of = lambda g: 20 * np.log10(abs(np.fft.rfft(np.tanh(g * np.cos(tt)))[3]) / abs(np.fft.rfft(np.tanh(g * np.cos(tt)))[1]))
    g = brentq(lambda g_: h3_of(g_) - h3, 0.05, 50)
    leak = LO_MIXER - ISO_LR - out
    print(f"\nIF port as tanh(g x / x_peak), g = {g:.2f} (3-IF product {h3:.1f} dBc); LO through the mixer {leak:.1f} dBc; "
          f"LO below the carrier up to {D.LO_SPLIT} MHz, above it from the next channel")
    print("Columns: channel MHz | before the limiter: in band %, EVM %, outside 902-928 dB, from 960 MHz dBc/MHz | after it: the same")
    print("Limits: EVM 10 % (SYS-7); outside 902-928 MHz -20 dB (47 CFR 15.247(d)); from 960 MHz -69.2 dBc/MHz")
    tab = T.load()
    chips = np.random.default_rng(1).choice([-1, 1], 1600)
    x = np.exp(0.5j * np.pi * np.cumsum(np.repeat(chips, T.K)) / T.K)
    v = T.play(tab, chips)
    shape = lambda w: np.tanh(g * w / np.abs(w).max())
    masks = {}
    for ch in (903., 909., 915., 920., 921., 924., 927.):
        masks[ch] = D.chain("buffer, LC, switched ring, 2 SAW", x, v, ch, F.lc, shape, leak, 2)[1]
    for ch in (920., 924., 927.):
        D.chain("buffer, LC, switched ring, 1 SAW", x, v, ch, F.lc, shape, leak, 1)
    worst = lambda ms, k: max(m[k] for m in ms.values())
    ok_of = lambda ms: worst(ms, 1) <= 10 and worst(ms, 2) <= -20 and worst(ms, 3) <= -69.2
    masks_ok = ok_of(masks)
    print(f"Two SAWs, after the limiter, worst channel: EVM {worst(masks, 1):.1f} %, outside 902-928 MHz {worst(masks, 2):.1f} dB, "
          f"from 960 MHz {worst(masks, 3):.1f} dBc/MHz ({'all pass' if masks_ok else 'FAIL'})")
    lo_top = ring["lo_design_range_dbm"][1]                     # the top of the LO variable's range: do the masks bound the LO level?
    out_t, h3_t, _ = ring_at(lo_top, ring["rows"])
    out_t -= optimism
    g_t, leak_t = brentq(lambda g_: h3_of(g_) - h3_t, 0.05, 50), lo_top - ISO_LR - out_t
    print(f"\nAt the top of the LO range, {lo_top:+.1f} dBm: g = {g_t:.2f} (3-IF product {h3_t:.1f} dBc); LO through the mixer {leak_t:.1f} dBc")
    top = {ch: D.chain(f"2 SAW, LO {lo_top:+.0f} dBm", x, v, ch, F.lc, lambda w: np.tanh(g_t * w / np.abs(w).max()), leak_t, 2)[1]
           for ch in (903., 909., 915., 920., 921., 924., 927.)}
    print(f"Two SAWs at LO {lo_top:+.1f} dBm, worst channel: EVM {worst(top, 1):.1f} %, outside 902-928 MHz {worst(top, 2):.1f} dB, "
          f"from 960 MHz {worst(top, 3):.1f} dBc/MHz ({'all pass' if ok_of(top) else 'FAIL'}; information: the masks "
          f"{'do not bound' if ok_of(top) else 'bound'} the LO level)")

    # supply of the buffer and the LO stage (efficiency_budget.py)
    buf = i_buf / math.pi * F.V_BUF * 1e3                       # rail current = half-wave of the IF current
    buf += CPD * F.V_BUF ** 2 * T.K / 4 * 1e6 * 1e3             # CPD at half a toggle per bit: K/4 MHz of input frequency
    print(f"\n74LVC1G34 supply: {buf:.1f} mW on +{F.V_BUF:.1f} V ({i_buf*1e3:.1f} mA peak at 15 MHz, with the CPD term); "
          f"LO stage output {LO_MIXER + LINE_DB:+.1f} dBm for {LO_MIXER:+.1f} dBm at the mixer")
    p_in = out - ring["n_saw"] * ring["saw_il"]
    lo_rows = [r[0] for r in ring["rows"]]
    drv_in = [r[1] - optimism - ring["n_saw"] * ring["saw_il"] for r in ring["rows"]]
    lo_range = ring["lo_design_range_dbm"]
    print(f"Driver input against the LO level at the mixer (typical buffer, {ring['n_saw']} SAWs at {ring['saw_il']:.1f} dB), the range of the design "
          f"variable {lo_range[0]:+.1f} to {lo_range[1]:+.1f} dBm (the top: the MCA1-24LH+'s level 10): "
          + ", ".join(f"{p:+.1f} dBm {q:.2f}" for p, q in zip(lo_rows, drv_in) if p >= lo_range[0]))
    print(f"Driver input (efficiency_budget.py, output_network_printed.py): {p_in:.2f} dBm (typical buffer, {ring['n_saw']} SAWs at "
          f"{ring['saw_il']:.1f} dB); {outs['data-sheet limits'] - ring['n_saw'] * SAW_MAX_DB:.2f} dBm with the buffer at its data-sheet limits "
          f"and the SAWs at {SAW_MAX_DB:.1f} dB (information, src/CLAUDE.md rule 4)")
    json.dump(dict(p_drv_in_dbm=p_in, drv_in_table=dict(lo_mixer_dbm=lo_rows, p_drv_in_dbm=drv_in), lo_range_dbm=lo_range, lo_mixer_dbm=LO_MIXER, lo_stage_dbm=LO_MIXER + LINE_DB, line_db=LINE_DB, mixer_out_dbm=out,
                   mixer_out_limits_dbm=outs["data-sheet limits"], i_buf_pk=i_buf, buffer_mw=buf, buffer_v=F.V_BUF, leak_dbc=leak,
                   h3_dbc=h3), open("results/digital_if_chain.json", "w"), indent=1)
    print("\nRESULT: " + (f"PASS: the masks are met with two SAWs at LO {LO_MIXER:+.2f} dBm" if masks_ok else f"FAIL: a mask is not met at LO {LO_MIXER:+.2f} dBm"))
