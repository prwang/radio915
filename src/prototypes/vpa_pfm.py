"""V_PA converter (TPS63070, U9) in power save (PS/SYNC high): its burst ripple, what the ripple does to the carrier, the window, the efficiency
(PRD 06 section 2.1, task 06-SIM-3 (b)).

Judged limits (owner, 19 December 2026): 47 CFR 15.247 (6 dB bandwidth >= 500 kHz, <= +30 dBm, PSD <= 8 dBm / 3 kHz, -20 dB outside 902-928 MHz,
the restricted band from 960 MHz), the harmonic mask of PRD 05, and reception: the error vector of SYS-7 (<= 10 %). The ripple itself (06-5) and
the converter's 9 V output range (06-3, SYS-8) are reported.

Sources, all TI datasheet SLVSC58B (June 2016, revised March 2019):
- Power save (section 8.5.1): a comparator holds V_OUT between two thresholds, bursts of switching cycles until the upper one; PWM above about
  650 mA of inductor current; ripple typically 50 mV p-p with 22 uF effective; V_OUT typically 1 % above the PWM value. V_FB -1 / +3 % in PFM
  (V_IN >= 3 V) (electrical characteristics).
- Figures 32 and 34 (output ripple, PFM, V_OUT 9 V, 0.1 A; V_IN 5 V and 12 V; TI's board, 3 x 22 uF 16 V 0805 at the output): read from the
  scope images at 10 us/div (100 px/div; data/tps63070_slvsc58b_fig32.png, fig34.png): burst period 75 / 87 px, burst length 26 / 15 px, ripple
  47.99 / 53.59 mV p-p and mean inductor current 210.1 / 84.51 mA (the scope's own readouts). No figure exists at V_IN 3.0-4.2 V.
- Figure 13 (efficiency, V_OUT 9 V, PFM/PWM, 25 C, page 21): read from its vector curves on 19 December 2026 (the reader of BACKLOG item 24,
  src/tools in branch vpa-survey; overlay picture data/tps63070_slvsc58b_fig13_read.png), at 110 mA: 86.6 % at V_IN 3.0 V,
  89.1 % at 4.2 V (efficiency_budget.ETA_VRM_READ).
Burst model, calibrated on Figures 32 and 34: during a burst the inductor carries I_LB on average (Figure 32: I_LB = I_OUT T / t_on x V_OUT /
(V_IN eta) = 0.58 A in boost; Figure 34: I_OUT T / t_on = 0.58 A in buck, the same), so the output gets I_BO = I_LB V_IN eta / V_OUT; TI's
board's output capacitance follows from its fall, C = I t_off / DV = 10-13 uF effective. This design: 4 x 22 uF (PRD 06 section 2.1), 14-66 uF
effective (TI's derating .. the PRD's figure); comparator window DV = 50 mV (TI's typical ripple).
The loop in time (loop()): the comparator on the converter output switches I_BO into C_OUT; the post-filter (1 uH with its DCR, 22 uF with its
ESR) runs from there to the drain feed, loaded by the final (V_PA / I_DC); exact steps of the linear circuit between switchings (matrix
exponential, 0.2 us). Burst rate, ripple at the converter and at the feed come from the steady state, so the post-filter's resonance acts
with the current the bursts can give.
Carrier: drain_hb.py's harmonic balance at the design point on the stored network (results/output_network_printed.json, 915 MHz, the gate
swing held): the change of the fundamental's amplitude (AM) and phase (AM-to-PM of the static device model; the model has no memory, so
AM-to-PM from the device's dynamics is not in it) against V_PA and against the gate bias.
Harmonic mask (judged at nominal values, src/CLAUDE.md rule 4): the harmonic balance on the stored network at the set-point and at the typical
power-save level (+1 %); with the loops' stray capacitance x 0.8 and x 1.2 and at the window's top for information.
Error vector and masks: digital_if.py's chain (as digital_if_chain.py runs it) with the supply modulation applied after the limiter.
Charge pump: V_PA through the +5.0 V VP LDO (no rejection credited: its PSRR is not read yet, 06-CHK-1) and 100 ohm + 10 uF into VP; what
reaches VTUNE from there is not published (ADF4106), so the rejection it needs is stated, for SYS-7 and against the PLL's Kvco.
Run: timeout 45 python3 vpa_pfm.py (from src/prototypes)
"""
import json
import math
import numpy as np
from scipy.linalg import expm
from scipy.optimize import brentq
import drain_hb as hb
import jax.numpy as jnp
import output_network_printed as onp
import digital_if as D
import digital_if_table as T
import if_filter as F
import efficiency_budget as eb
from epc2038_sizing import V_PA_NOM, V_PA_MIN as V_LO, V_PA_MAX as V_HI, DIV_TOL, R_L, RON_TYP, RON_MAX, LOSS_DB, V_VRM_MAX, VDS_MAX, point

# Window in power save: reference -1 / +3 % (SLVSC58B, PFM, V_IN >= 3 V) and the 0.1 % divider (epc2038_sizing.py); typically 1 % above the set-point
PFM_TYP = 0.01
V_TYP = V_PA_NOM * (1 + PFM_TYP)
# Figures 32 / 34: (V_IN, V_OUT mean, I_OUT, period us, burst us, ripple V p-p, efficiency at that point from Figure 13 (5 V) or buck)
FIG32 = dict(v_in=5.0, v_out=9.023, i=0.100, t=7.5, t_on=2.6, dv=0.04799, eta=0.898)
FIG34 = dict(v_in=12.0, v_out=9.022, i=0.100, t=8.7, t_on=1.5, dv=0.05359)
I_LB = FIG32["i"] * FIG32["t"] / FIG32["t_on"] * FIG32["v_out"] / (FIG32["v_in"] * FIG32["eta"])      # A, inductor current in a burst
I_LB_BUCK = FIG34["i"] * FIG34["t"] / FIG34["t_on"]
C_TI = [f["i"] * (f["t"] - f["t_on"]) * 1e-6 / f["dv"] for f in (FIG32, FIG34)]                 # F, TI's board, effective
DV = 0.050                                                                                       # V p-p, comparator window (TI typical)
C_OUT_EFF = (4 / 3 * min(C_TI), 4 / 3 * max(C_TI), 66e-6)                                         # this design's 4 x 22 uF: TI's derating .. PRD value
ETA_PFM = eb.ETA_VRM_READ                                                                         # Figure 13 (PFM/PWM, 9 V) at 110 mA, 25 C
# Post-filter to the stage-05 feed (PRD 06 section 2.1): 1 uH + 22 uF; DCR of the (not yet chosen) inductor and ESR of the capacitor
L_PF, C_PF, ESR_PF = 1e-6, 22e-6, 0.003
DCR_PF = (0.02, 0.05)
# Charge-pump supply: +5.0 V VP LDO from V_PA, 100 ohm + 10 uF at the VP pin (PRD 06 section 1)
R_VP, C_VP, V_VP = 100.0, 10e-6, 5.0
# Gate bias: buffer on +5.0 V VP, RC 1 kohm + 1 nF (PRD 06 section 3)
R_GB, C_GB = 1e3, 1e-9
CH = (903.0, 915.0, 927.0)
MASK_TOL = 0.004               # dB: output_network_printed.py calls a condition met at a margin above -0.004; the stored network sits on its active ones


def loop(v_in, i, c, dcr, dt=0.2e-6, t_end=4e-3):
    """The power-save loop in time at cell v_in, load i [A], effective output capacitance c [F], post-filter DCR [ohm]. Returns the burst rate
    [Hz], the converter output's peak-to-peak [V], the feed's ripple (half its peak-to-peak) [V], its mean [V] and the feed's waveform over
    the second half [V] (time step dt)."""
    r = V_PA_NOM / i
    i_bo = I_LB * v_in * ETA_PFM[min(ETA_PFM, key=lambda k: abs(k - v_in))] / V_PA_NOM
    k = 1 / (1 + ESR_PF / r)                                            # feed voltage = k (v_C2 + ESR i_L)
    a = np.zeros((4, 4))                                                # states v_out, i_L, v_C2; the fourth column carries the source
    a[0, 1], a[0, 3] = -1 / c, 1 / c
    a[1, :3] = [1 / L_PF, -(dcr + k * ESR_PF) / L_PF, -k / L_PF]
    a[2, 1:3] = [(1 - k * ESR_PF / r) / C_PF, -k / (r * C_PF)]
    e = expm(a * dt)
    ad, bd = e[:3, :3], e[:3, 3]
    x, on, n = np.array([V_PA_NOM, i, V_PA_NOM]), False, int(t_end / dt)
    v1, v2, ons = np.empty(n), np.empty(n), np.zeros(n, bool)
    for s in range(n):
        on = True if x[0] < V_PA_NOM - DV / 2 else (False if x[0] > V_PA_NOM + DV / 2 else on)
        x = ad @ x + bd * (i_bo if on else 0.0)
        v1[s], v2[s], ons[s] = x[0], k * (x[2] + ESR_PF * x[1]), on
    h = n // 2
    starts = np.flatnonzero(ons[h + 1:] & ~ons[h:-1])
    fb = (len(starts) - 1) / ((starts[-1] - starts[0]) * dt)
    return fb, float(np.ptp(v1[h:])), float(np.ptp(v2[h:])) / 2, float(v2[h:].mean()), v2[h:]


def h_pf(f, dcr, r_load, c=C_PF):
    """Post-filter: converter output -> drain feed, into the final's incremental resistance r_load."""
    w = 2 * np.pi * f
    zc = ESR_PF + 1 / (1j * w * c)
    zp = zc * r_load / (zc + r_load)
    return zp / (zp + dcr + 1j * w * L_PF)


NET = json.load(open("results/output_network_printed.json"))
_X, _CAL = jnp.asarray([NET["values"][n] for n in onp.NAMES]), jnp.asarray(NET["calibration"])
KW = dict(i_drv=NET["i_drv_ma"], lo=NET["lo_mixer_dbm"])
LIM = [lim for k, r, lim in onp.LIMITS]


def view(stray=1.0):
    """The stored network as the intrinsic drain sees it at f0 ... 7f0 of 915, 902, 928 MHz (rows): impedance and load power per A^2."""
    vi, pl, _ = onp.drain_view(_X, _CAL, onp.KL0, onp.TOL0.at[9].set(stray))
    return np.asarray(vi).reshape(3, 7), np.asarray(pl).reshape(3, 7)


def carrier(amp, v_pa, dvb=0.0):
    """Fundamental at the load (complex, from I_1) and DC current at 915 MHz, gate swing amp, supply v_pa, gate bias shifted by dvb."""
    vi, pl = view()
    p = hb.params(f0=onp.CHANNELS[0], v_pa=v_pa, idq=hb.I_DQ, vgs_peak=hb.bias(1.0, 1.0, hb.I_DQ) + amp, **KW)
    p["vb"] = p["vb"] + dvb
    r = hb.check(hb.point(jnp.asarray(vi[0]), jnp.asarray(pl[0]), p, hb.U0), "supply sensitivity")
    u = np.asarray(r["u"])
    return complex(u[0], u[7]), float(r["i_dc"])


if __name__ == "__main__":
    print(f"Window in power save, 0.1 % divider: {V_LO:.3f} ... {V_HI:.3f} V (reference -1 / +3 %, divider +/-{DIV_TOL*100:.2f} %); typically "
          f"{V_TYP:.3f} V (+1 %)")
    print(f"Burst calibration: Figure 32 (5 V in, boost) inductor current in a burst {I_LB:.3f} A; Figure 34 (12 V in, buck) {I_LB_BUCK:.3f} A; "
          f"TI board's effective output capacitance {C_TI[0]*1e6:.1f} / {C_TI[1]*1e6:.1f} uF; rates {1e3/FIG32['t']:.0f} / {1e3/FIG34['t']:.0f} kHz")

    # carrier sensitivities at the design point
    vi0, pl0 = view()
    amp = hb.operate(vi0[0], pl0[0], "design point", f0=onp.CHANNELS[0], **KW)["amp"]
    dv = 0.02
    (a0, i0), (ap, ip), (am, im) = carrier(amp, V_PA_NOM), carrier(amp, V_PA_NOM + dv), carrier(amp, V_PA_NOM - dv)
    s_am = (abs(ap) - abs(am)) / (2 * dv) / abs(a0)                              # 1/V, relative amplitude per volt of V_PA
    k_pm = (np.angle(ap / am)) / (2 * dv)                                          # rad/V
    r_inc = 2 * dv / (ip - im)
    (bp, _), (bm, _) = carrier(amp, V_PA_NOM, 0.005), carrier(amp, V_PA_NOM, -0.005)
    s_am_g, k_pm_g = (abs(bp) - abs(bm)) / 0.01 / abs(a0), np.angle(bp / bm) / 0.01
    print(f"\nFinal at the design point, 915 MHz, stored network (gate swing {amp:.3f} V held, {V_PA_NOM:.3f} V): AM {s_am*100:.2f} %/V of V_PA ({20*math.log10(1+s_am*0.1)/0.1:.3f} dB/V), "
          f"AM-to-PM {math.degrees(k_pm):.3f} deg/V (static model); incremental load on V_PA {r_inc:.1f} ohm ({V_PA_NOM/i0:.1f} ohm DC)")
    print(f"  gate bias: AM {s_am_g*100:.1f} %/V, AM-to-PM {math.degrees(k_pm_g):.2f} deg/V")

    # the loop in time over the cell, the load, the output capacitance and the post-filter's DCR
    print(f"\nBursts in time (comparator window {DV*1e3:.0f} mV, post-filter {L_PF*1e6:.0f} uH + {C_PF*1e6:.0f} uF, ESR {ESR_PF*1e3:.0f} mohm, "
          f"resonance {1/(2*np.pi*math.sqrt(L_PF*C_PF))/1e3:.1f} kHz):")
    print("  cell  load   C_out    DCR      rate   converter p-p   feed ripple pk   first sideband bound [dBc]")
    rows = []
    for v_in in (3.0, 3.7, 4.2):
        for i in (0.090, 0.100, 0.110):
            for c in np.geomspace(C_OUT_EFF[0], C_OUT_EFF[-1], 7):
                for dcr in DCR_PF:
                    fb, p1, a2, m2, w = loop(v_in, i, c, dcr)
                    rows.append(dict(v_in=v_in, i=i, c=c, dcr=dcr, fb=fb, p1=p1, a2=a2, w=w))
                    print(f"  {v_in:.1f}  {i*1e3:3.0f}  {c*1e6:5.1f} uF {dcr*1e3:3.0f} mohm {fb/1e3:6.1f} kHz   {p1*1e3:5.1f} mV        "
                          f"{a2*1e3:5.1f} mV        {20*math.log10(math.hypot(s_am, k_pm)*a2/2):6.1f}")
    fb_lo, fb_hi = min(r["fb"] for r in rows), max(r["fb"] for r in rows)
    wr = max(rows, key=lambda r: r["a2"])
    a_res, p1_max = wr["a2"], max(r["p1"] for r in rows)
    m_res = math.hypot(s_am, k_pm) * a_res
    sb_res = 20 * math.log10(m_res / 2)
    print(f"  burst rates {fb_lo/1e3:.0f} ... {fb_hi/1e3:.0f} kHz (below the post-filter's resonance the bursts see C_OUT and its 22 uF together)")
    print(f"  largest feed ripple {a_res*1e3:.1f} mV pk at {wr['v_in']:.1f} V, {wr['i']*1e3:.0f} mA, {wr['c']*1e6:.1f} uF, {wr['dcr']*1e3:.0f} mohm, "
          f"{wr['fb']/1e3:.1f} kHz -> {sb_res:.1f} dBc per sideband at most (AM {20*math.log10(s_am*a_res/2):.1f}, PM {20*math.log10(abs(k_pm)*a_res/2):.1f} dBc)")
    r20 = 0.020
    print(f"  06-5 (ripple at the feed <= {r20*1e3:.0f} mV pk): {'met' if a_res <= r20 else 'NOT MET'} ({a_res*1e3:.0f} mV); damping the post-filter "
          f"to Q = 1 needs about {math.sqrt(L_PF/C_PF):.2f} ohm in series ({0.105**2*math.sqrt(L_PF/C_PF)*1e3:.1f} mW at 105 mA)")
    # within a burst: switching at 2.1-2.7 MHz, through the post-filter
    h_sw = abs(h_pf(2.1e6, DCR_PF[0], r_inc))
    sw_pp = 0.65 * (1 - 3.0 / V_PA_NOM) / (2.1e6 * min(C_OUT_EFF))
    print(f"  switching inside a burst (2.1-2.7 MHz, 0.65 A peak): {sw_pp*1e3:.1f} mV p-p at the converter, x{h_sw:.1e} -> "
          f"{20*math.log10(math.hypot(s_am, k_pm)*sw_pp/2*h_sw/2):.0f} dBc at +/-2.1-2.7 MHz")

    # charge pump: V_PA -> 5.0 V LDO (no rejection credited) -> 100 ohm + 10 uF -> VP; what reaches VTUNE is not published: the rejection needed
    h_vp = 1 / abs(1 + 2j * np.pi * fb_lo * R_VP * C_VP)
    vp = a_res * h_vp
    kvco = max(max(c["kvco_01_1_mhz_per_v"]) for c in json.load(open("results/pll_loop_filter.json"))["channels"]) * 1e6
    beta = math.sqrt(2) * math.sqrt(0.10 ** 2 - 0.036 ** 2)             # peak PM [rad] that alone takes the error vector from 3.6 % to SYS-7's 10 %
    v_tune = beta * fb_lo / kvco
    print(f"\nCharge-pump supply: at most {a_res*1e3:.0f} mV at the LDO, through {R_VP:.0f} ohm + {C_VP*1e6:.0f} uF (x{h_vp:.3f} at {fb_lo/1e3:.0f} kHz and above): "
          f"{vp*1e6:.0f} uV pk at VP. VTUNE ripple that would take the error vector to 10 %: {beta:.2f} rad x {fb_lo/1e3:.0f} kHz / {kvco/1e6:.0f} MHz/V = "
          f"{v_tune*1e6:.0f} uV pk (no credit for the loop, whose crossover is above the bursts): VP-to-VTUNE rejection of the LDO, the ADF4106 and the "
          f"loop together >= {20*math.log10(vp/v_tune):.0f} dB at {fb_lo/1e3:.0f}-{fb_hi/1e3:.0f} kHz (a requirement: 06-CHK-1, 06-MEAS-1)")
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
    # worst supply: the feed's waveform of the case with the largest ripple, through the final's AM and AM-to-PM
    wave = wr["w"] - wr["w"].mean()
    supply = lambda t: (1 + s_am * np.interp(t * 1e-6, np.arange(len(wave)) * 0.2e-6, wave, period=len(wave) * 0.2e-6)) * \
        np.exp(1j * k_pm * np.interp(t * 1e-6, np.arange(len(wave)) * 0.2e-6, wave, period=len(wave) * 0.2e-6))
    print("\nChain (digital_if_chain.py's), columns: channel | before the limiter | after the final: in band %, EVM %, outside 902-928 dB, "
          "from 960 MHz dBc/MHz")
    res = {}
    for ch in CH:
        base = D.chain("supply constant", x, v, ch, F.lc, shape, chain["leak_dbc"], 2)[1]
        pfm = D.chain(f"power save, {wr['fb']/1e3:.0f} kHz bursts", x, v, ch, F.lc, shape, chain["leak_dbc"], 2, supply)[1]
        res[ch] = dict(base=base, pfm=pfm)
    evm = max(r["pfm"][1] for r in res.values())
    oob = max(r["pfm"][2] for r in res.values())
    r960 = max(r["pfm"][3] for r in res.values())

    # power at the top of the window and with the ripple's crest; PSD
    # crest at the converter: the -1 / +3 % may hold the lower comparator threshold, so the crest is the window top plus the whole ripple; a load
    # release inside a burst adds the inductor's energy (L I_LB^2 / 2) to the output capacitance
    crest = V_HI + p1_max + 0.5 * 1.5e-6 * I_LB ** 2 / (min(C_OUT_EFF) * V_HI)
    v_top = V_HI + a_res
    p_top = 10 * math.log10(point(v_top, RON_TYP, R_L)["p_c"] * 1e3) - LOSS_DB
    psd_3k = -23.1                                                     # dB of total power in the peak 3 kHz, 1 Mchip/s MSK (fcc_psd.py)
    print(f"\nWindow top {V_HI:.3f} V; converter output crest {crest:.3f} V with the whole ripple above it and a load release inside a burst "
          f"(06-3 / SYS-8: <= {V_VRM_MAX} V, the converter's output range; {(V_VRM_MAX - crest)*1e3:.0f} mV left); at the feed, the window's top plus "
          f"the largest feed ripple, {v_top:.3f} V (the EPC2038 is rated {VDS_MAX:.0f} V, the VP LDO's input 25 V)")
    print(f"  output with the gate fully driven, typical RDS(on), at {v_top:.3f} V: {p_top:+.2f} dBm (<= +30 dBm); "
          f"{10*math.log10(point(v_top, RON_MAX, R_L)['p_c']*1e3)-LOSS_DB:+.2f} dBm with RDS(on) maximum")
    print(f"  PSD at that power: {p_top + psd_3k:+.1f} dBm / 3 kHz (<= 8 dBm)")
    # harmonic mask: the harmonic balance on the stored network at the set-point and the typical power-save level (judged), the window top
    print(f"Harmonics at the load, +28.0 dBm, stored network (drain_hb), 2f..7f [dBc] (limits {' '.join(f'{l:.0f}' for l in LIM)}); judged at "
          f"{V_PA_NOM:.3f} and {V_TYP:.3f} V with the computed stray capacitance:")
    mask_worst, b2 = -1e9, {}
    for stray in (1.0, 0.8, 1.2):
        vi, pl = view(stray)
        for k, fc in enumerate(onp.CHANNELS):
            cells = []
            for vv in (V_PA_NOM, V_TYP, V_HI):
                r = hb.operate(vi[k], pl[k], "harmonics", f0=fc, v_pa=vv, **KW)
                m = max(h - l for h, l in zip(r["hd"], LIM))
                if stray == 1.0 and vv in (V_PA_NOM, V_TYP):
                    mask_worst = max(mask_worst, m)
                    b2[(fc, vv)] = r
                cells.append(" ".join(f"{h:6.1f}" for h in r["hd"]) + f" ({m:+5.2f})")
            print(f"  stray x {stray:.1f}, {fc/1e6:.0f} MHz: " + " | ".join(f"{vv:.2f} V {c}" for vv, c in zip((V_PA_NOM, V_TYP, V_HI), cells)))
    print(f"  worst margin to the mask, judged rows: {mask_worst:+.3f} dB (in brackets: the largest harmonic less its limit; the stored network sits on "
          f"its active conditions, 3f at 902 MHz and 6f at 928 MHz, at the set-point). With stray x 1.2 the harmonic balance exceeds the mask at the "
          f"set-point already: the stray conditions are judged on output_network_printed.py's current-ratio model, which V_PA does not change")

    # efficiency and battery-to-RF per channel (the stored network's operating points at the set-point and at the typical power-save level)
    print(f"\nEfficiency, Figure 13 (PFM/PWM, 9 V) at 110 mA: " + ", ".join(f"{ETA_PFM[c]*100:.1f} % at {c:.1f} V" for c in (3.0, 3.7, 4.2)))
    over = float(eb.overhead_mw(NET["i_drv_ma"], NET["lo_mixer_dbm"])) * 1e-3
    print(f"Battery-to-RF per channel, stored network, overhead {over*1e3:.0f} mW (efficiency_budget.py):")
    for fc in onp.CHANNELS:
        print(f"  {fc/1e6:.0f} MHz: " + "; ".join(f"{vv:.2f} V " + " / ".join(f"{b2[(fc, vv)]['p_load'] / (b2[(fc, vv)]['p_dc'] / ETA_PFM[c] + over)*100:.1f}"
                                                                       for c in (3.0, 3.7, 4.2)) + " % at 3.0 / 3.7 / 4.2 V" for vv in (V_PA_NOM, V_TYP)))

    bites = []
    if evm > 10: bites.append(f"error vector {evm:.1f} % > 10 %")
    if oob > -20: bites.append(f"outside 902-928 MHz {oob:.1f} dB > -20 dB")
    if r960 > -69.2: bites.append(f"from 960 MHz {r960:.1f} dBc/MHz > -69.2")
    if p_top > 30: bites.append(f"output {p_top:.2f} dBm > +30 dBm")
    if p_top + psd_3k > 8: bites.append("PSD > 8 dBm / 3 kHz")
    if crest > V_VRM_MAX: bites.append(f"converter crest {crest:.3f} V above 9 V")
    if mask_worst > MASK_TOL: bites.append(f"harmonic mask exceeded by {mask_worst:.2f} dB")
    print(f"\nJudged limits, worst channel, worst burst rate: error vector {evm:.1f} % (constant supply "
          f"{max(r['base'][1] for r in res.values()):.1f} %; <= 10 %), outside 902-928 MHz {oob:.1f} dB (<= -20), from 960 MHz {r960:.1f} dBc/MHz "
          f"(<= -69.2), output {p_top:+.2f} dBm (<= +30), PSD {p_top + psd_3k:+.1f} dBm / 3 kHz (<= 8), 6 dB bandwidth 820 kHz (sidebands "
          f"{sb_res:.0f} dBc do not move it), harmonic mask {mask_worst:+.2f} dB, converter crest {crest:.3f} V (<= 9.0)")
    json.dump(dict(window_v=[V_LO, V_HI], v_typ=V_TYP, eta_pfm=ETA_PFM, burst_khz=[fb_lo / 1e3, fb_hi / 1e3], c_out_eff_uf=[c * 1e6 for c in C_OUT_EFF],
                   s_am_per_v=s_am, k_pm_rad_per_v=float(k_pm), r_inc_ohm=r_inc, feed_ripple_res_mv=a_res * 1e3, sideband_res_dbc=sb_res,
                   evm_pct=evm, oob_db=oob, r960_dbc_mhz=r960, p_top_dbm=p_top, crest_v=crest,
                   i_lb_a=I_LB, mask_margin_db=mask_worst, vp_ripple_uv=vp * 1e6, vtune_allowed_uv=v_tune * 1e6, chain=res, bites=bites),
              open("results/vpa_pfm.json", "w"), indent=1, default=float)
    print("\nRESULT: " + ("PASS: no judged limit bites in power save" if not bites else "FAIL: " + "; ".join(bites)))
