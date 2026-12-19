"""Diode-ring mixer of the digital IF modulator (PRD 03): the IF current, not the LO, switches the diodes, so the ring passes the LO
with its sign set by the IF and the output follows the LO level.

Transient simulation in ngspice of a double-balanced ring: LO and RF baluns 1:1 with centre-tapped secondaries (coupled inductors), four
Schottky diodes, IF between the two centre taps. The IF source is the 74LVC1G34 on +3.3 V behind the IF filter of if_filter.py (Coilcraft
0805CS-222 + 47 pF in series, Coilcraft 0603CS-R10 || 1000 pF across), reduced to its Thevenin equivalent at 15 MHz. LO at 900 MHz from
50 ohm; RF into 50 ohm. Output = the upper sideband (915 MHz); also the LO leaking through and the products 3 IF away.
Diodes: HSMS-282x SPICE parameters as Broadcom publishes them (IS 2.2e-8 A, N 1.08, RS 6 ohm, CJO 0.7 pF, VJ 0.65 V, M 0.5, BV 15 V),
one per arm, as a generic Schottky ring. The MCA1-24LH+ has no open model; its own ring (level 10) has a higher drive level, so the
figures here are a pointer, to be measured on the part (PRD 03, task 03-MEAS-1). The same ring run as an ordinary mixer gives its
conversion loss, which digital_if_chain.py compares with the MCA1-24LH+ datasheet.
Level the mixer must give: the drive of the final at the design point (results/final_stage_drive.json, final_stage_drive.py) less the
driver's compressed gain at that drive at the top of its current range (grf2013.py: measured 3.3 V data, I_DRV_HI_MA) plus two SAWs at
2.0 dB (SF2098H datasheet, typical). The driver's conditions on each channel are judged in output_network_printed.py.
ngspice is an external circuit solver; the run still takes a few seconds.
"""
import os
import subprocess
import tempfile
import json
import math
import numpy as np
from scipy.optimize import brentq
import if_filter as F
import grf2013

F_LO, F_IF, R0 = 900e6, 15e6, 50.0
SAW_IL, N_SAW = 2.0, 2                             # dB: SAW loss typical; SAWs in the chain
P_DRV = 10 * math.log10(json.load(open("results/final_stage_drive.json"))["reference"]["p_drive"] * 1e3)   # dBm, design point
G_DRV = float(grf2013.gain_db(grf2013.I_DRV_HI_MA, P_DRV))   # dB, the driver's compressed gain at that drive, top of its current range
TARGET = P_DRV - G_DRV + N_SAW * SAW_IL            # dBm the mixer must give
T_STOP, T_STEP, T_SKIP = 2.0e-6, 5e-12, 0.4e-6     # 24 IF cycles analysed after the start-up
NET = """* ring
VLO lo 0 SIN(0 {vlo} {flo})
RLO lo lo1 {r0}
L1 lo1 0 200n
L2 a ct1 50n
L3 ct1 c 50n
K12 L1 L2 0.995
K13 L1 L3 0.995
K23 L2 L3 0.995
L4 rf1 0 200n
L5 b ct2 50n
L6 ct2 d 50n
K45 L4 L5 0.995
K46 L4 L6 0.995
K56 L5 L6 0.995
RRF rf1 0 {r0}
VIF if 0 SIN(0 {vif} {fif})
RIF if ct1 {rif}
VCT ct2 0 0
D1 a b DS
D2 b c DS
D3 c d DS
D4 d a DS
.model DS D(IS=2.2e-8 N=1.08 RS=6 CJO=0.7p VJ=0.65 M=0.5 BV=15 IBV=1e-4)
.options reltol=1e-4
.tran {step} {stop} 0 {step}
.control
run
wrdata {out} v(rf1) i(VIF)
quit
.endc
.end
"""


def run(p_lo_dbm, v_if, r_if=R0):
    vlo = 2 * np.sqrt(2 * R0 * 10 ** (p_lo_dbm / 10) * 1e-3)        # open-circuit amplitude for this available power
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "o.txt")
        net = NET.format(vlo=vlo, flo=F_LO, r0=R0, vif=v_if, rif=r_if, fif=F_IF, step=T_STEP, stop=T_STOP, out=out)
        open(os.path.join(d, "r.cir"), "w").write(net)
        subprocess.run(["ngspice", "-b", "r.cir"], cwd=d, capture_output=True, check=True, timeout=40)
        a = np.loadtxt(out)
    t, v, i = a[:, 0], a[:, 1], a[:, 3]
    tt = np.arange(T_SKIP, T_STOP, T_STEP / 2)
    v, i = np.interp(tt, t, v), np.interp(tt, t, i)
    n = len(tt)
    V = np.fft.rfft(v * np.hanning(n)) / (n / 4)                      # amplitude spectrum, Hann window
    f = np.fft.rfftfreq(n, tt[1] - tt[0])
    amp = lambda fr: np.abs(V[np.argmin(np.abs(f - fr))])
    dbm = lambda a_: 10 * np.log10(a_ ** 2 / (2 * R0) * 1e3 + 1e-30)
    return dbm(amp(F_LO + F_IF)), dbm(amp(F_LO)), dbm(amp(F_LO + 3 * F_IF)), np.abs(i).max()


def thevenin(flt, r_buf):
    """Open-circuit amplitude and source impedance of buffer + IF filter at the IF, for a buffer output resistance r_buf."""
    zs, zp = F.arms(np.array([F_IF]), r_buf)
    return abs(flt["E_BUF"] * zp[0] / (zs[0] + zp[0])), zs[0] * zp[0] / (zs[0] + zp[0])


if __name__ == "__main__":
    flt = json.load(open("results/if_filter.json"))
    v_if, z_if = thevenin(flt, flt["R_BUF"])
    print(f"Buffer: {flt['E_BUF']:.2f} V fundamental, {flt['R_BUF']:.1f} ohm; filter CS {flt['CS']*1e12:.0f} pF, LP {flt['LP']*1e9:.0f} nH, "
          f"CP {flt['CP']*1e12:.0f} pF; at the mixer: {v_if:.2f} V open circuit from {z_if.real:.1f}{z_if.imag:+.1f}j ohm")
    print(f"Level the mixer must give: {TARGET:.1f} dBm ({P_DRV:.2f} dBm from the driver, {G_DRV:.2f} dB of compressed gain from the GRF2013 at {grf2013.I_DRV_HI_MA:.0f} mA, two SAWs at {SAW_IL} dB)")
    print(" LO dBm | 915 MHz out dBm | loss from LO dB | LO+3IF dBc | IF current peak mA")
    rows = []
    for p in (-6, -3, 0, 3, 6, 10, 13):
        s_, lo, h3, ipk = run(p, v_if, z_if.real)
        rows.append((p, s_, h3 - s_, ipk))       # LO dBm, output dBm, 3-IF product dBc, IF current A
        print(f" {p:+6.0f} | {s_:15.1f} | {p - s_:15.1f} | {h3 - s_:10.1f} | {ipk*1e3:8.1f}")
    lo_need = brentq(lambda p: run(p, v_if, z_if.real)[0] - TARGET, -3, 13, xtol=0.1)
    s_, lo, h3, ipk = run(lo_need, v_if, z_if.real)
    print(f"LO for {TARGET:.1f} dBm out: {lo_need:+.1f} dBm at the mixer; 3 IF product {h3 - s_:.1f} dBc; IF current {ipk*1e3:.1f} mA peak")
    print("Same ring as an ordinary mixer: LO +10 dBm, IF 0.1 V from 50 ohm")
    s0 = run(10, 0.1)[0]
    p_if = 10 * np.log10((0.1 / 2) ** 2 / (2 * R0) * 1e3)
    print(f"  915 MHz out {s0:.1f} dBm from {p_if:.1f} dBm of IF: conversion loss {p_if - s0:.1f} dB (MCA1-24LH+ datasheet: 7.26 dB at 901 MHz)")
    json.dump(dict(v_if=v_if, lo_dbm=lo_need, out_dbm=s_, h3_dbc=h3 - s_, i_if_pk=ipk, target=TARGET, p_drv=P_DRV, g_drv=G_DRV,
                   saw_il=SAW_IL, n_saw=N_SAW, conv_loss_ordinary=p_if - s0, rows=rows), open("results/diode_ring.json", "w"), indent=1)
