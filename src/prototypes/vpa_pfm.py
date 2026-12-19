"""V_PA converter (TPS63070, U9) in power save (PS/SYNC high): its burst ripple, what the ripple does to the carrier, the window, the efficiency.

Judged limits (owner, 19 December 2026): 47 CFR 15.247 (6 dB bandwidth >= 500 kHz, <= +30 dBm, PSD <= 8 dBm / 3 kHz, -20 dB outside 902-928 MHz,
the restricted band from 960 MHz), the harmonic mask of PRD 05, and reception: the error vector of SYS-7 (<= 10 %). The ripple itself (06-5) and
the converter's 9 V output range (06-3, SYS-8) are reported.

Sources, all TI datasheet SLVSC58B (June 2016, revised March 2019):
- Power save (section 8.5.1): a comparator holds V_OUT between two thresholds, bursts of switching cycles until the upper one; PWM above about
  650 mA of inductor current; ripple typically 50 mV p-p with 22 uF effective; V_OUT typically 1 % above the PWM value. V_FB -1 / +3 % in PFM
  (V_IN >= 3 V), +/-1 % in PWM (electrical characteristics).
- Figures 32 and 34 (output ripple, PFM, V_OUT 9 V, 0.1 A; V_IN 5 V and 12 V; TI's board, 3 x 22 uF 16 V 0805 at the output): read from the
  scope images at 10 us/div (100 px/div; data/tps63070_slvsc58b_fig32.png, fig34.png): burst period 75 / 87 px, burst length 26 / 15 px, ripple
  47.99 / 53.59 mV p-p and mean inductor current 210.1 / 84.51 mA (the scope's own readouts). No figure exists at V_IN 3.0-4.2 V.
- Figure 13 (efficiency, V_OUT 9 V, PFM/PWM, 25 C, page 21): read from its vector curves on 19 December 2026 (the reader of BACKLOG item 24,
  src/tools in branch vpa-survey; overlay picture data/tps63070_slvsc58b_fig13_read.png), at 110 mA as Figure 14 was read: 86.6 % at V_IN 3.0 V,
  89.1 % at 4.2 V (100 mA: 86.2 / 88.7 %; 121 mA: 87.1 / 89.4 %). Figure 14 (PWM only) read the same way: 85.6 / 86.4 % at 110 mA.
Burst model, calibrated on Figures 32 and 34: during a burst the inductor carries I_LB on average (Figure 32: I_LB = I_OUT T / t_on x V_OUT /
(V_IN eta) = 0.58 A in boost; Figure 34: I_OUT T / t_on = 0.58 A in buck, the same), so the output gets I_BO = I_LB V_IN eta / V_OUT; the
output capacitance C rises by DV in t_on = C DV / (I_BO - I) and falls in t_off = C DV / I; burst rate 1 / (t_on + t_off). TI's board gives
C = I t_off / DV = 10-13 uF effective. This design: 4 x 22 uF (PRD 06 section 2.1): 14-18 uF effective with the derating of TI's parts, 66 uF as
the PRD assumes; DV = 50 mV (TI's typical figure).
Ripple at the drain feed: the triangle at the converter output (rise t_on, fall t_off, DV p-p) in harmonics through the post-filter (1 uH with
its DCR, 22 uF with its ESR) into the final's incremental resistance (harmonic balance).
Carrier: drain_hb.py's harmonic balance at the design point (final_stage_drive.py's idealised network, the gate swing held): the change of the
fundamental's amplitude (AM) and phase (AM-to-PM of the static device model; the model has no memory, so AM-to-PM from the device's dynamics
is not in it) against V_PA and against the gate bias.
Error vector and masks: digital_if.py's chain (as digital_if_chain.py runs it) with the supply modulation applied after the limiter.
Charge pump: V_PA through the +5.0 V VP LDO (no rejection credited: its PSRR is not read yet, 06-CHK-1) and 100 ohm + 10 uF into VP.
Run: timeout 45 python3 vpa_pfm.py (from src/prototypes)
"""
import json
import math
import numpy as np
from scipy.optimize import brentq
import drain_hb as hb
import final_stage_drive as fsd
import digital_if as D
import digital_if_table as T
import if_filter as F
import efficiency_budget as eb
from epc2038_sizing import V_PA_NOM, V_FB, DIV_TOL, R_L, RON_TYP, RON_MAX, LOSS_DB, V_VRM_MAX, VDS_MAX, point

# Window in power save: reference -1 / +3 % (SLVSC58B, PFM, V_IN >= 3 V) and the 0.1 % divider; typically 1 % above the set-point
FB_LO, FB_HI, PFM_TYP = 0.01, 0.03, 0.01
V_LO, V_HI, V_TYP = V_PA_NOM * (1 - FB_LO - DIV_TOL), V_PA_NOM * (1 + FB_HI + DIV_TOL), V_PA_NOM * (1 + PFM_TYP)
# Figures 32 / 34: (V_IN, V_OUT mean, I_OUT, period us, burst us, ripple V p-p, efficiency at that point from Figure 13 (5 V) or buck)
FIG32 = dict(v_in=5.0, v_out=9.023, i=0.100, t=7.5, t_on=2.6, dv=0.04799, eta=0.898)
FIG34 = dict(v_in=12.0, v_out=9.022, i=0.100, t=8.7, t_on=1.5, dv=0.05359)
I_LB = FIG32["i"] * FIG32["t"] / FIG32["t_on"] * FIG32["v_out"] / (FIG32["v_in"] * FIG32["eta"])      # A, inductor current in a burst
I_LB_BUCK = FIG34["i"] * FIG34["t"] / FIG34["t_on"]
C_TI = [f["i"] * (f["t"] - f["t_on"]) * 1e-6 / f["dv"] for f in (FIG32, FIG34)]                 # F, TI's board, effective
DV = 0.050                                                                                       # V p-p, comparator window (TI typical)
C_OUT_EFF = (4 / 3 * min(C_TI), 4 / 3 * max(C_TI), 66e-6)                                         # this design's 4 x 22 uF: TI's derating .. PRD value
# Figure 13 (PFM/PWM, 9 V) and Figure 14 (PWM only, 9 V) at 110 mA, 25 C
ETA_PFM = {3.0: 0.866, 4.2: 0.891}
ETA_PFM[3.7] = ETA_PFM[3.0] + (ETA_PFM[4.2] - ETA_PFM[3.0]) * 0.7 / 1.2
ETA_PFM_RANGE = {3.0: (0.862, 0.871), 4.2: (0.887, 0.894)}                                      # 100 .. 121 mA
# Post-filter to the stage-05 feed (PRD 06 section 2.1): 1 uH + 22 uF; DCR of the (not yet chosen) inductor and ESR of the capacitor
L_PF, C_PF, ESR_PF = 1e-6, 22e-6, 0.003
DCR_PF = (0.02, 0.05)
# Charge-pump supply: +5.0 V VP LDO from V_PA, 100 ohm + 10 uF at the VP pin (PRD 06 section 1)
R_VP, C_VP, V_VP = 100.0, 10e-6, 5.0
# Gate bias: buffer on +5.0 V VP, RC 1 kohm + 1 nF (PRD 06 section 3)
R_GB, C_GB = 1e3, 1e-9
CH = (903.0, 915.0, 927.0)


def burst(v_in, i, c):
    """Burst rate [Hz] and on-fraction at cell v_in, load i [A], effective output capacitance c [F]."""
    i_bo = I_LB * v_in * ETA_PFM[min(ETA_PFM, key=lambda k: abs(k - v_in))] / V_PA_NOM
    if i >= i_bo:
        return None, None
    t_on, t_off = c * DV / (i_bo - i), c * DV / i
    return 1 / (t_on + t_off), t_on / (t_on + t_off)


def tri(n, d):
    """Amplitude of harmonic n of a triangle of 1 V p-p rising for the fraction d of the period."""
    return abs(math.sin(math.pi * n * d)) / (math.pi ** 2 * n ** 2 * d * (1 - d))


def h_pf(f, dcr, r_load, c=C_PF):
    """Post-filter: converter output -> drain feed, into the final's incremental resistance r_load."""
    w = 2 * np.pi * f
    zc = ESR_PF + 1 / (1j * w * c)
    zp = zc * r_load / (zc + r_load)
    return zp / (zp + dcr + 1j * w * L_PF)


def carrier(amp, v_pa, dvb=0.0):
    """Fundamental at the load (complex, from I_1) and DC current at gate swing amp, supply v_pa, gate bias shifted by dvb."""
    p = hb.params(v_pa=v_pa, idq=hb.I_DQ, vgs_peak=hb.bias(1.0, 1.0, hb.I_DQ) + amp)
    p["vb"] = p["vb"] + dvb
    r = hb.check(hb.point(fsd.Z_IDEAL, fsd.PL_IDEAL, p, hb.U0), "supply sensitivity")
    u = np.asarray(r["u"])
    return complex(u[0], u[7]), float(r["i_dc"])


if __name__ == "__main__":
    print(f"Window in power save, 0.1 % divider: {V_LO:.3f} ... {V_HI:.3f} V (reference -1 / +3 %, divider +/-{DIV_TOL*100:.2f} %); typically "
          f"{V_TYP:.3f} V (+1 %); forced PWM would be {V_PA_NOM*(1-0.01-DIV_TOL):.3f} ... {V_PA_NOM*(1+0.01+DIV_TOL):.3f} V")
    print(f"Burst calibration: Figure 32 (5 V in, boost) inductor current in a burst {I_LB:.3f} A; Figure 34 (12 V in, buck) {I_LB_BUCK:.3f} A; "
          f"TI board's effective output capacitance {C_TI[0]*1e6:.1f} / {C_TI[1]*1e6:.1f} uF; rates {1e3/FIG32['t']:.0f} / {1e3/FIG34['t']:.0f} kHz")

    # carrier sensitivities at the design point
    ref = fsd.at_power(hb.P_ANT_MIN, V_PA_NOM, hb.I_DQ, hb.T_BOARD, {})
    amp = ref["amp"]
    dv = 0.02
    (a0, i0), (ap, ip), (am, im) = carrier(amp, V_PA_NOM), carrier(amp, V_PA_NOM + dv), carrier(amp, V_PA_NOM - dv)
    s_am = (abs(ap) - abs(am)) / (2 * dv) / abs(a0)                              # 1/V, relative amplitude per volt of V_PA
    k_pm = (np.angle(ap / am)) / (2 * dv)                                          # rad/V
    r_inc = 2 * dv / (ip - im)
    (bp, _), (bm, _) = carrier(amp, V_PA_NOM, 0.005), carrier(amp, V_PA_NOM, -0.005)
    s_am_g, k_pm_g = (abs(bp) - abs(bm)) / 0.01 / abs(a0), np.angle(bp / bm) / 0.01
    print(f"\nFinal at the design point (gate swing {amp:.3f} V held, {V_PA_NOM:.3f} V): AM {s_am*100:.2f} %/V of V_PA ({20*math.log10(1+s_am*0.1)/0.1:.3f} dB/V), "
          f"AM-to-PM {math.degrees(k_pm):.3f} deg/V (the static model gives none); incremental load on V_PA {r_inc:.1f} ohm ({V_PA_NOM/i0:.1f} ohm DC)")
    print(f"  gate bias: AM {s_am_g*100:.1f} %/V, AM-to-PM {math.degrees(k_pm_g):.2f} deg/V")

    # burst rate and ripple over the cell, the load and the output capacitance
    print(f"\nBursts (DV = {DV*1e3:.0f} mV p-p at the converter output) and the ripple at the drain feed (post-filter {L_PF*1e6:.0f} uH + "
          f"{C_PF*1e6:.0f} uF, DCR {DCR_PF[0]*1e3:.0f} / {DCR_PF[1]*1e3:.0f} mohm, ESR {ESR_PF*1e3:.0f} mohm, into {r_inc:.0f} ohm; resonance "
          f"{1/(2*np.pi*math.sqrt(L_PF*C_PF))/1e3:.1f} kHz)")
    print("  cell  load   C_out    rate   on    feed ripple pk [mV]   first sideband [dBc]")
    rows = []
    for v_in in (3.0, 3.7, 4.2):
        for i in (0.090, 0.100, 0.110):
            for c in C_OUT_EFF:
                fb, d = burst(v_in, i, c)
                if fb is None:
                    print(f"  {v_in:.1f}  {i*1e3:3.0f}  PWM: the load needs more than a burst gives"); continue
                feed = []
                for dcr in DCR_PF:
                    b = [DV * tri(n, d) * abs(h_pf(n * fb, dcr, r_inc)) for n in range(1, 40)]
                    feed.append(b)
                sb = 20 * math.log10(math.hypot(s_am, k_pm) * feed[0][0] / 2)
                rows.append(dict(v_in=v_in, i=i, c=c, fb=fb, d=d, feed=feed))
                print(f"  {v_in:.1f}  {i*1e3:3.0f}  {c*1e6:5.1f} uF {fb/1e3:6.1f} kHz {d:4.2f}   {sum(feed[0])*1e3:6.1f} / {sum(feed[1])*1e3:6.1f}           "
                      f"{sb:6.1f}")
    # whatever the capacitance: the worst burst rate is the post-filter's resonance
    fgrid = np.linspace(5e3, 150e3, 2901)
    worst = max(((dcr, f, abs(h_pf(f, dcr, r_inc))) for dcr in DCR_PF for f in fgrid), key=lambda q: q[2])
    q_pk = {dcr: max(abs(h_pf(f, dcr, r_inc)) for f in fgrid) for dcr in DCR_PF}
    fb_lo, fb_hi = min(r["fb"] for r in rows), max(r["fb"] for r in rows)
    print(f"  burst rates {fb_lo/1e3:.0f} ... {fb_hi/1e3:.0f} kHz: the post-filter's resonance lies inside; its peak gain {q_pk[DCR_PF[0]]:.1f} "
          f"(DCR {DCR_PF[0]*1e3:.0f} mohm) / {q_pk[DCR_PF[1]]:.1f} ({DCR_PF[1]*1e3:.0f} mohm)")
    a_res = DV * tri(1, 0.5) * worst[2]                     # fundamental at resonance, on-fraction 0.5 (largest fundamental near 0.5)
    m_res = math.hypot(s_am, k_pm) * a_res
    sb_res = 20 * math.log10(m_res / 2)
    print(f"  worst case: a burst rate at the resonance, {a_res*1e3:.1f} mV pk at the feed -> {sb_res:.1f} dBc per sideband "
          f"(AM {20*math.log10(s_am*a_res/2):.1f}, PM {20*math.log10(abs(k_pm)*a_res/2):.1f} dBc)")
    r20 = 0.020
    print(f"  06-5 (ripple at the feed <= {r20*1e3:.0f} mV pk; set for the forced-PWM spur figure): {'met' if a_res <= r20 else 'NOT MET'} at the resonance "
          f"({a_res*1e3:.0f} mV); damping the post-filter to Q = 1 needs about {math.sqrt(L_PF/C_PF):.2f} ohm in series "
          f"({0.105**2*math.sqrt(L_PF/C_PF)*1e3:.1f} mW at 105 mA)")
    # within a burst: switching at 2.1-2.7 MHz, as in forced PWM, through the post-filter
    h_sw = abs(h_pf(2.1e6, DCR_PF[0], r_inc))
    sw_pp = 0.65 * (1 - 3.0 / V_PA_NOM) / (2.1e6 * min(C_OUT_EFF))
    print(f"  switching inside a burst (2.1-2.7 MHz, 0.65 A peak): {sw_pp*1e3:.1f} mV p-p at the converter, x{h_sw:.1e} -> "
          f"{20*math.log10(math.hypot(s_am, k_pm)*sw_pp/2*h_sw/2):.0f} dBc at +/-2.1-2.7 MHz")

    # charge pump: V_PA -> 5.0 V LDO (no rejection credited) -> 100 ohm + 10 uF -> VP
    h_vp = 1 / abs(1 + 2j * np.pi * fb_lo * R_VP * C_VP)
    vp = a_res * h_vp
    print(f"\nCharge-pump supply: at most {a_res*1e3:.0f} mV at the LDO, through {R_VP:.0f} ohm + {C_VP*1e6:.0f} uF (x{h_vp:.3f} at {fb_lo/1e3:.0f} kHz and above): "
          f"{vp*1e6:.0f} uV pk = {vp/V_VP*1e6:.0f} ppm of VP. In lock the phase detector's output is the phase error times I_CP; even with I_CP following "
          f"VP one to one this modulates the correction by {vp/V_VP*1e6:.0f} ppm of the residual error (<= 1 deg rms, 01-5): "
          f"{20*math.log10(vp/V_VP*math.radians(1.0)/2):.0f} dBc")
    # gate bias: LDO and buffer rejection needed so that the gate path stays 20 dB under the drain path
    need = 20 * math.log10(math.hypot(s_am_g, k_pm_g) * a_res / abs(1 + 2j * np.pi * fb_lo * R_GB * C_GB) / (m_res / 10))
    print(f"Gate bias (buffer on +5.0 V VP, {R_GB/1e3:.0f} kohm + {C_GB*1e9:.0f} nF): the same ripple on the gate would give "
          f"{20*math.log10(math.hypot(s_am_g, k_pm_g)*a_res/2):.1f} dBc; LDO + buffer supply rejection >= {need:.0f} dB at {fb_lo/1e3:.0f}-{fb_hi/1e3:.0f} kHz keeps "
          f"it 20 dB under the drain's sidebands (a requirement on the buffer, PRD 06 open question 7)")

    # error vector and masks: the chain of digital_if_chain.py with the worst supply modulation after the limiter
    chain = json.load(open("results/digital_if_chain.json"))
    tt = np.linspace(0, 2 * np.pi, 4096, endpoint=False)
    h3_of = lambda g: 20 * np.log10(abs(np.fft.rfft(np.tanh(g * np.cos(tt)))[3]) / abs(np.fft.rfft(np.tanh(g * np.cos(tt)))[1]))
    g = brentq(lambda g_: h3_of(g_) - chain["h3_dbc"], 0.05, 50)
    tab = T.load()
    chips = np.random.default_rng(1).choice([-1, 1], 1600)
    x = np.exp(0.5j * np.pi * np.cumsum(np.repeat(chips, T.K)) / T.K)
    v = T.play(tab, chips)
    shape = lambda w: np.tanh(g * w / np.abs(w).max())
    # worst supply: burst at the resonance, harmonics of a triangle at on-fraction 0.5 through the post-filter at its peak (DCR low)
    f_res = worst[1]
    harm = [(n, DV * tri(n, 0.5) * abs(h_pf(n * f_res, worst[0], r_inc))) for n in range(1, 30)]
    supply = lambda t: ((1 + s_am * sum(a * np.cos(2 * np.pi * n * f_res * 1e-6 * t) for n, a in harm))
                        * np.exp(1j * k_pm * sum(a * np.cos(2 * np.pi * n * f_res * 1e-6 * t) for n, a in harm)))
    print("\nChain (digital_if_chain.py's), columns: channel | before the limiter | after the final: in band %, EVM %, outside 902-928 dB, "
          "from 960 MHz dBc/MHz")
    res = {}
    for ch in CH:
        base = D.chain("supply constant", x, v, ch, F.lc, shape, chain["leak_dbc"], 2)[1]
        pfm = D.chain(f"power save, {f_res/1e3:.0f} kHz bursts", x, v, ch, F.lc, shape, chain["leak_dbc"], 2, supply)[1]
        res[ch] = dict(base=base, pfm=pfm)
    evm = max(r["pfm"][1] for r in res.values())
    oob = max(r["pfm"][2] for r in res.values())
    r960 = max(r["pfm"][3] for r in res.values())

    # power at the top of the window and with the ripple's crest; PSD
    # crest at the converter: the -1 / +3 % may hold the lower comparator threshold, so the crest is the window top plus the whole ripple; a load
    # release inside a burst adds the inductor's energy (L I_LB^2 / 2) to the output capacitance
    crest = V_HI + DV + 0.5 * 1.5e-6 * I_LB ** 2 / (min(C_OUT_EFF) * V_HI)
    v_top = V_HI + DV / 2 + a_res
    p_top = 10 * math.log10(point(v_top, RON_TYP, R_L)["p_c"] * 1e3) - LOSS_DB
    psd_3k = -23.1                                                     # dB of total power in the peak 3 kHz, 1 Mchip/s MSK (fcc_psd.py)
    print(f"\nWindow top {V_HI:.3f} V; converter output crest {crest:.3f} V with the whole ripple above it and a load release inside a burst "
          f"(06-3 / SYS-8: <= {V_VRM_MAX} V, the converter's output range; {(V_VRM_MAX - crest)*1e3:.0f} mV left); at the feed, mean plus the "
          f"resonant ripple, {v_top:.3f} V (the EPC2038 is rated {VDS_MAX:.0f} V, the VP LDO's input 25 V)")
    print(f"  output with the gate fully driven, typical RDS(on), at {v_top:.3f} V: {p_top:+.2f} dBm (<= +30 dBm); "
          f"{10*math.log10(point(v_top, RON_MAX, R_L)['p_c']*1e3)-LOSS_DB:+.2f} dBm with RDS(on) maximum")
    print(f"  PSD at that power: {p_top + psd_3k:+.1f} dBm / 3 kHz (<= 8 dBm)")
    # harmonics of the stored network at the typical and top V_PA (information: the mask is held at the set-point)
    net = json.load(open("results/output_network_printed.json"))
    print("  harmonics of the stored network at +28.0 dBm (drain_hb, network of output_network_printed.json), change from the set-point "
          f"{V_PA_NOM:.3f} V, dB at 2f..7f:")
    for e in net["efficiency"]:
        z = np.array([complex(a, b) for a, b in e["z_ohm"]])
        pl = np.r_[0.5 * z[0].real * 10 ** (-e["loss_db"] / 10), np.zeros(6)]
        rat = {}
        for vv in (V_PA_NOM, V_TYP, V_HI):
            r = hb.operate(z, pl, "harmonics", f0=e["channel_mhz"] * 1e6, v_pa=vv)
            rat[vv] = 20 * np.log10(np.asarray(r["ratio"][1:]))
        print(f"    {e['channel_mhz']:.0f} MHz: {V_TYP:.2f} V " + " ".join(f"{d:+5.2f}" for d in rat[V_TYP] - rat[V_PA_NOM])
              + f";  {V_HI:.2f} V " + " ".join(f"{d:+5.2f}" for d in rat[V_HI] - rat[V_PA_NOM]))

    # efficiency and battery-to-RF per channel (the stored network's operating points)
    print(f"\nEfficiency, Figure 13 (PFM/PWM) against Figure 14 (PWM only) at 110 mA: " + ", ".join(
        f"{ETA_PFM[c]*100:.1f} % against {eb.ETA_VRM_READ[c]*100:.1f} % at {c:.1f} V" for c in (3.0, 3.7, 4.2)))
    print("Battery-to-RF per channel of the stored network (output_network_printed.json; its overhead), power save / forced PWM:")
    gain = []
    for e in net["efficiency"]:
        over = e["cell_mw"] - e["p_dc_mw"] / eb.ETA_VRM_READ[3.7]
        p_ant = hb.P_ANT_MIN * 1e3
        b2 = {c: (p_ant / (e["p_dc_mw"] / ETA_PFM[c] + over), p_ant / (e["p_dc_mw"] / eb.ETA_VRM_READ[c] + over)) for c in (3.0, 3.7, 4.2)}
        gain.append(b2[3.7][0] - b2[3.7][1])
        print(f"  {e['channel_mhz']:.0f} MHz: " + ", ".join(f"{b2[c][0]*100:.1f} / {b2[c][1]*100:.1f} % at {c:.1f} V" for c in (3.0, 3.7, 4.2)))

    bites = []
    if evm > 10: bites.append(f"error vector {evm:.1f} % > 10 %")
    if oob > -20: bites.append(f"outside 902-928 MHz {oob:.1f} dB > -20 dB")
    if r960 > -69.2: bites.append(f"from 960 MHz {r960:.1f} dBc/MHz > -69.2")
    if p_top > 30: bites.append(f"output {p_top:.2f} dBm > +30 dBm")
    if p_top + psd_3k > 8: bites.append("PSD > 8 dBm / 3 kHz")
    if crest > V_VRM_MAX: bites.append(f"converter crest {crest:.3f} V above 9 V")
    print(f"\nJudged limits, worst channel, worst burst rate: error vector {evm:.1f} % (constant supply "
          f"{max(r['base'][1] for r in res.values()):.1f} %; <= 10 %), outside 902-928 MHz {oob:.1f} dB (<= -20), from 960 MHz {r960:.1f} dBc/MHz "
          f"(<= -69.2), output {p_top:+.2f} dBm (<= +30), PSD {p_top + psd_3k:+.1f} dBm / 3 kHz (<= 8), 6 dB bandwidth 820 kHz (sidebands "
          f"{sb_res:.0f} dBc do not move it), converter crest {crest:.3f} V (<= 9.0)")
    json.dump(dict(window_v=[V_LO, V_HI], v_typ=V_TYP, eta_pfm=ETA_PFM, burst_khz=[fb_lo / 1e3, fb_hi / 1e3], c_out_eff_uf=[c * 1e6 for c in C_OUT_EFF],
                   s_am_per_v=s_am, k_pm_rad_per_v=float(k_pm), r_inc_ohm=r_inc, feed_ripple_res_mv=a_res * 1e3, sideband_res_dbc=sb_res,
                   post_filter_peak_gain=q_pk, evm_pct=evm, oob_db=oob, r960_dbc_mhz=r960, p_top_dbm=p_top, crest_v=crest,
                   b2rf_gain_pts_37=[g_ * 100 for g_ in gain], chain=res, bites=bites),
              open("results/vpa_pfm.json", "w"), indent=1, default=float)
    print("\nRESULT: " + ("PASS: no judged limit bites in power save" if not bites else "FAIL: " + "; ".join(bites)))
