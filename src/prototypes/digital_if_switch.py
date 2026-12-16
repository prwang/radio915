"""One-bit digital IF with an RF switch as the modulator (study 00_system/slim_front_end_study.md, section 3.8).

The stream drives the control pin of a switch that takes the LO from the 0 or the 180 degree output of a balun, so it multiplies the LO by
+1 or -1. No analogue IF exists, so there is no LC filter: only the SAWs remove the quantisation noise. The eight one-chip patterns
are searched for each channel against what the two SAWs pass, in-band error weighted 30 times. Switch edges are ideal; chain, SAW data and limiter from digital_if.py.
"""
import math
import numpy as np
import digital_if as D
import digital_if_table as T

IF, AMP, SAWS = 15, 1.2, 2                 # MHz; IF amplitude against the +/-1 stream (a square wave has 1.27)
LO_DBM, BALUN, SWITCH = 13.0, 1.0, 0.8     # dBm from the LO stage; dB, assumed; dB at 1 GHz, ADG919 datasheet
CARRIER_DBC = -25.0                        # LO left by the balance of balun and switch, against the signal (assumed)


def table(ch, k):
    f, lo = np.arange(0, 2 * k, 0.5), ch - IF if ch <= D.LO_SPLIT else ch + IF
    g = lambda rf: 10 ** (-SAWS * np.interp(rf, D.SAW_F, D.SAW_A) / 10)
    w = (g(lo + f) + g(lo - f)) * np.sinc(f / k) ** 2 * np.where(np.abs(f - IF) <= 1.5, 30, 1)
    E = np.exp(-2j * np.pi * np.outer(f, T.t) / k)
    Q = np.real(E.conj().T @ (w[:, None] * E))
    dg, tab, rng = np.diag(Q), {}, np.random.default_rng(2)
    for q in range(4):
        for d in (-1, 1):
            u, best = T.wave(q, d, IF, AMP), (1e99, None)
            for _ in range(12):
                b = np.where(u + rng.uniform(-.6, .6, k) >= 0, 1.0, -1.0)
                while True:                                  # 1- and 2-bit flips to a local minimum
                    s = 4 * dg - 4 * b * (Q @ (b - u))
                    P = s[:, None] + s[None] + 8 * np.outer(b, b) * Q
                    np.fill_diagonal(P, s)
                    i, j = np.unravel_index(np.argmin(P), P.shape)
                    if P[i, j] > -1e-9:
                        break
                    b[[i, j]] *= -1
                c = (b - u) @ Q @ (b - u)
                if c < best[0]:
                    best = (c, b)
            tab[(q, (d,))] = best[1]
    return tab


if __name__ == "__main__":
    D.LO_SPLIT, D.leak_dbc = 920, CARRIER_DBC
    chips = np.random.default_rng(1).choice([-1, 1], 1200)
    print("Columns: channel MHz | before the limiter: in band %, EVM %, outside 902-928 dB, from 960 MHz dBc/MHz | after it: the same")
    for k in (78, 156):
        T.K, T.t, D.FS, D.IF = k, np.arange(k), float(k), float(IF)
        rf = LO_DBM - BALUN - SWITCH + 20 * math.log10(AMP / 2 * np.sinc(IF / k))
        need = D.P_DRV - rf + SAWS * D.SAW_IL
        print(f"{k} Mbit/s: {rf:.1f} dBm at RF with the LO at {LO_DBM:.0f} dBm; driver gain needed {need:.1f} dB, margin {D.G_DRV-need:.1f} dB")
        x = np.exp(0.5j * np.pi * np.cumsum(np.repeat(chips, k)) / k)
        for ch in (903., 915., 920., 921., 927.):
            D.chain(f"switch, 8 patterns per channel, {SAWS} SAW", x, T.play(table(ch, k), 0, chips), ch, filt=False, saws=SAWS)
