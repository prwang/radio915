"""One-bit digital IF with an active mixer (study 00_system/slim_front_end_study.md, section 3.9).

Chain: 8 stored one-chip patterns, SPI at 78 Mbit/s, series resistor, LC band-pass, Mini-Circuits TC4-1WX+, active mixer, SAW, SAW,
driver, final. The mixer is modelled with the LT5560's datasheet figures as a reference; the LT5560 fails the stock check, the part is open.
LT5560 datasheet (5560f, Linear Technology), upconverting at 900 MHz, VCC = 3 V, LO -2 dBm: conversion gain 2.4 dB, input 1 dB compression
-2.8 dBm, IIP3 +9.0 dBm, LO-to-output leakage -41 dBm, 10 mA typical and 12 mA maximum; input port 28.5 ohm differential at 70 MHz
(Table 2); each input pin sources up to 6 mA of DC current to ground.
TC4-1WX+ datasheet (Mini-Circuits, Rev. D): impedance ratio secondary / primary 4, 3 to 800 MHz, insertion loss 0.83 dB at 10 MHz and
0.88 dB at 100 MHz (typical table), 30 mA DC maximum, windings isolated, centre tap on the secondary. The mixer is on the primary, so the
filter sees 4 x 28.5 = 114 ohm and the pin carries half the mixer's current. The stream drives one end of the secondary, the other end and
the centre tap are grounded. Each mixer pin returns its DC current through a choke to the bias resistor R1.
Filter: series arm L-C from the stream, shunt arm L || C across the secondary. Start point: the 50 ohm design of digital_if_table.py
(2.4 uH + 47 pF, 100 nH || 1100 pF), shunt arm scaled to 114 ohm. The four values and the series resistor are fitted (bounded local least
squares, log values) to the shape of that design, which digital_if_table.py checked against the masks, and to the level; then rounded to
E12 (L) and E24 (C, R) one at a time, the others refitted. Inductor Q 20 at the IF (start value). The mixer is linear in the model: the
level is 1.5 dB below its input compression and the waveform has a constant envelope there.
"""
import math
import re
import numpy as np
from scipy.optimize import least_squares
import digital_if as D
import digital_if_table as T

K, IF, AMP, SAWS = 78, 15, 1.0, 2          # Mbit/s, MHz, pattern amplitude, SAWs
RL = 28.5                                  # ohm, LT5560 input, Table 2
N2, T_LOSS = 4.0, 0.83                     # TC4-1WX+: impedance ratio, insertion loss in dB at the IF
L_CHOKE = 3.3e-6                           # H, DC return of each mixer pin (E12; 311 ohm at 15 MHz against 28.5 ohm)
GAIN, IP1DB, LO_OUT, ICC, VRF = 2.4, -2.8, -41.0, 10e-3, 3.0   # dB, dBm, dBm, A, V (LT5560 on the +3.0 V RF rail)
R_PIN = 25.0                               # ohm, MCU pin (start value; DS14216 Table 96 bounds it at 50 ohm for 8 mA)
QL = 20.0
E12 = np.array([1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2])
E24 = np.array([1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1])
F = np.linspace(5, 45, 401)


def nearest(x, series):
    d = 10 ** np.floor(np.log10(x))
    return series[np.argmin(np.abs(series - x / d))] * d


def h(f, rs, ls, cs, lp, cp):
    """Voltage at the mixer input over the open-circuit voltage of the stream; f in MHz."""
    w = 2e6 * np.pi * np.where(f == 0, 1e-6, f)        # 1 Hz stands for DC, where the series capacitor blocks
    rl = 2e6 * np.pi * IF / QL
    zs = rs + 1j * w * ls + rl * ls + 1 / (1j * w * cs)
    zmix = 1 / (1 / RL + 1 / (2j * w * L_CHOKE))             # mixer input with the two chokes in series across it
    zp = 1 / (1 / (N2 * zmix) + 1 / (1j * w * lp + rl * lp) + 1j * w * cp)
    return zp / (zs + zp) / math.sqrt(N2) * 10 ** (-T_LOSS / 20)   # voltage at the mixer input


def target():
    D.LS, D.CS, D.LP, D.CP = 2.4e-6, 47e-12, 100e-9, 1100e-12
    return 20 * np.log10(np.abs(D.lc(F)) / np.abs(D.lc(F)).max())


START = np.array([2.4e-6, 47e-12, 100e-9 * N2 * RL / 50, 1100e-12 * 50 / (N2 * RL), 250.0])   # L, C, L, C of the 50 ohm design
                                                                                   # (shunt arm scaled to 114 ohm), source resistance


def fit(x, free, p_in):
    """Local least squares on log values, each bounded to a factor of 4 around START: the shape of the checked design, and the level."""
    tg = target()
    wt = np.where(np.abs(F - IF) < 4, 3.0, 1.0)

    def res(z):
        v = x.copy()
        v[free] = np.exp(z)
        m = 20 * np.log10(np.abs(h(F, v[4], *v[:4])))
        return np.append(wt * (m - m.max() - tg), 10 * (level_dbm(v[4], v[:4]) - p_in))
    if free:
        lo, hi = np.log(START[free] / 4), np.log(START[free] * 4)
        z = least_squares(res, np.clip(np.log(x[free]), lo + 1e-9, hi - 1e-9), bounds=(lo, hi)).x
        x = x.copy()
        x[free] = np.exp(z)
    r = res(np.log(x[free]))
    return x, np.sqrt(np.mean(r[:-1] ** 2)), r[-1] / 10


def level_dbm(rs, v):
    """Power into the mixer at the IF: fundamental of a +/-1.4 V stream at amplitude AMP, held for one bit."""
    voc = AMP * D.VLOGIC / 2 * np.sinc(IF / K)
    vl = abs(h(np.array([float(IF)]), rs, *v)[0]) * voc
    return 10 * math.log10(vl ** 2 / (2 * RL) * 1e3)


def design(p_in):
    """Continuous fit, then one value at a time to its standard value (inductors E12, the rest E24), the others refitted."""
    x = fit(START.copy(), [0, 1, 2, 3, 4], p_in)[0]
    for i, series in ((0, E12), (2, E12), (1, E24), (3, E24)):
        x[i] = nearest(x[i], series)
        x = fit(x, [j for j in (0, 1, 2, 3, 4) if j != i and (j == 4 or x[j] != nearest(x[j], E12 if j in (0, 2) else E24))], p_in)[0]
    x[4] = nearest(x[4] - R_PIN, E24) + R_PIN
    return x[:4], x[4] - R_PIN, *fit(x, [], p_in)[1:]


if __name__ == "__main__":
    p_out = D.P_DRV - D.G_DRV + SAWS * D.SAW_IL
    p_in = p_out - GAIN
    print(f"LT5560: {p_out:.1f} dBm out needs {p_in:.1f} dBm in, {IP1DB - p_in:.1f} dB below its input 1 dB compression "
          f"({IP1DB} dBm); LO leakage {LO_OUT:.0f} dBm = {LO_OUT - p_out:.1f} dBc")
    v, rser, err, dl = design(p_in)
    ls, cs, lp, cp = v
    print(f"Filter (stream side of the TC4-1WX+): series {ls*1e6:.2g} uH + {cs*1e12:.3g} pF, shunt {lp*1e9:.3g} nH || {cp*1e12:.4g} pF; series resistor {rser:.0f} ohm "
          f"+ pin {R_PIN:.0f} ohm; shape error against the checked design {err:.2f} dB rms (weighted); level {dl:+.2f} dB")
    m = 20 * np.log10(np.abs(h(F, rser + R_PIN, *v)))
    p = F[m > m.max() - 3]
    at = lambda q: m.max() - np.interp(q, F, m)
    print(f"  -3 dB {p[0]:.1f} to {p[-1]:.1f} MHz; rejection at 7 / 10 / 20 / 25 / 35 MHz {at(7):.1f} / {at(10):.1f} / {at(20):.1f} / "
          f"{at(25):.1f} / {at(35):.1f} dB")
    for rp in (0.0, 50.0):
        print(f"  pin resistance {rp:.0f} ohm instead of {R_PIN:.0f}: level {level_dbm(rser + rp, v) - p_in:+.2f} dB")
    w = 2e6 * np.pi * IF
    zmix = 1 / (1 / RL + 1 / (2j * w * L_CHOKE))
    i_pin = AMP * D.VLOGIC / 2 * np.sinc(IF / K) / abs(rser + R_PIN + 1j * w * ls + 1 / (1j * w * cs)
                                                        + 1 / (1 / (N2 * zmix) + 1 / (1j * w * lp) + 1j * w * cp))
    i_mix = 10 ** (level_dbm(rser + R_PIN, v) / 20) * math.sqrt(2 * 1e-3 / RL)
    print(f"  current at the IF: {i_pin*1e3:.1f} mA peak from the pin, {i_mix*1e3:.1f} mA peak into the mixer; DC: up to 6 mA in each choke "
          f"(datasheet), the transformer carries none")

    drive = [float(m) for m in re.findall(r"typical part\s+[\d.]+ V\s+-?\d+ C 28\.0 dBm.*?mW ->\s+[\d.]+ mW\s+([\d.]+) dBm",
                                              open("results/final_stage_drive.txt").read())]   # +28.0 dBm rows; the first is the design point
    p_mix = p_in + dl + GAIN
    p1_out = IP1DB + GAIN - 1                                # output at the 1 dB compression point
    print(f"Gain budget, typical: MCU pin -> {p_in + dl:.1f} dBm into the LT5560 -> {p_mix:.1f} dBm out -> two SAWs at {D.SAW_IL:.1f} dB -> "
          f"{p_mix - 2 * D.SAW_IL:.1f} dBm at the driver")
    for name, p_drv in (("design point", drive[0]), ("highest drive of the final: 60 C, V_PA at its minimum", max(drive))):
        for sl, lab in ((D.SAW_IL, "SAWs typical"), (3.0, "SAWs at their 3.0 dB maximum")):
            need = p_drv - (p_mix - 2 * sl)
            print(f"  {name}, {p_drv:.2f} dBm, {lab}: driver gain needed {need:.1f} dB against {D.G_DRV:.0f} dB expected: margin {D.G_DRV - need:+.1f} dB")
    print(f"  LT5560 headroom: output at 1 dB compression about {p1_out:.1f} dBm, {p1_out - p_mix:.1f} dB above the operating point")

    budget = open("results/efficiency_budget.txt").read()
    eta = float(re.search(r"10 mA\s+[\d.]+ %.*?mA\s+\d+ mW\s+([\d.]+)\s+([\d.]+)", budget).group(2))
    lo_stage = float(re.search(r"LO output stage \(\+13 dBm\)': ([\d.]+)", budget).group(1))
    p_cell = 10 ** 2.8 / (eta / 100)
    saved = (lo_stage - ICC * VRF * 1e3) / 0.9
    print(f"Supply: LO stage {lo_stage:.0f} mW out, mixer {ICC*VRF*1e3:.0f} mW in, both on the +3.0 V buck (90 %): {saved:.0f} mW less from "
          f"the cell; battery-to-RF at a 3.7 V cell {eta:.1f} % -> {100 * 10**2.8 / (p_cell - saved):.1f} %")

    print("\nColumns: channel MHz | before the limiter: in band %, EVM %, outside 902-928 dB, from 960 MHz dBc/MHz | after it: the same")
    D.FS, D.IF, T.K, T.t = float(K), float(IF), K, np.arange(K)
    D.lc = lambda f: h(f, rser + R_PIN, *v) / abs(h(np.array([float(IF)]), rser + R_PIN, *v)[0])
    D.LO_SPLIT, D.leak_dbc = 920, LO_OUT - p_out
    tab = T.searched_table(IF, AMP)
    chips = np.random.default_rng(1).choice([-1, 1], 1600)
    x = np.exp(0.5j * np.pi * np.cumsum(np.repeat(chips, K)) / K)
    for ch in (903., 909., 915., 920., 921., 924., 927.):
        D.chain(f"LT5560, LC, {SAWS} SAW", x, T.play(tab, 0, chips), ch, saws=SAWS)
