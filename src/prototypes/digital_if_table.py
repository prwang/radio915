"""Stored one-chip bit patterns for the one-bit digital IF (study 00_system/slim_front_end_study.md); chain and parts data from digital_if.py.

Over one chip the MSK phase turns by +/-90 degrees, and the IF makes a whole number of cycles per chip, so a chip is one of 8 waveforms:
4 start phases x 2 directions. The stream is the sum of its one-chip pieces, so its error spectrum is the sum of the pieces' error
spectra: a pattern whose own error is small in the band needs no knowledge of its neighbours.
Two tables: (a) cut from a delta-sigma modulator that first runs through the h previous chips (4 * 2^(h+1) patterns);
(b) 8 patterns searched offline: the bits that minimise the error energy weighted by the LC filter, 100 times more inside +/-1.5 MHz.
Search: 1- and 2-bit flips to a local minimum from 30 dithered starts per pattern, fixed seed.
"""
import itertools
import math
import re
import numpy as np
import digital_if as D

rng = np.random.default_rng(2)
K, t = 78, np.arange(78)                   # bits per chip = Mbit/s at 1 Mchip/s; 78 = 3 x the 26 MHz reference = 6 SPI frames of 13 bits; set by rate()


def wave(q, d, fi, amp):
    return amp * np.cos(np.pi / 2 * (q + d * (t + 1) / K) + 2 * np.pi * fi * t / K)


def ntf(fi, order=4):
    """Zeros at the IF +/-0.58 MHz on the unit circle, poles at the same angles, radius set for the out-of-band gain HINF."""
    th = 2 * np.pi * (fi + np.array([-.58, .58])) / K
    z = np.concatenate([np.exp(1j * th), np.exp(-1j * th)])
    w = np.exp(1j * np.linspace(0, np.pi, 400))
    lo, hi = 0.0, 0.999
    for _ in range(40):
        r = (lo + hi) / 2
        g = np.abs(np.polyval(np.poly(z), w) / np.polyval(np.poly(r * z), w)).max()
        lo, hi = (r, hi) if g > D.HINF else (lo, r)
    return np.real(np.poly(z)), np.real(np.poly(r * z))


def history_table(fi, amp, h):
    f, tab = ntf(fi), {}
    for q in range(4):
        for ds in itertools.product((-1, 1), repeat=h + 1):      # oldest first, last = this chip
            p = q - sum(ds[:-1])
            u = []
            for d in ds:
                u.append(wave(p, d, fi, amp))
                p += d
            tab[(q, ds)] = D.modulate(np.concatenate(u), *f)[-K:]
    return tab


def searched_table(fi, amp):
    f = np.arange(0, K / 2, 0.25)
    w = np.abs(D.lc(f)) ** 2 * np.sinc(f / K) ** 2 * np.where(np.abs(f - fi) <= 1.5, 100, 1)
    E = np.exp(-2j * np.pi * np.outer(f, t) / K)
    Q = np.real(E.conj().T @ (w[:, None] * E))
    dg, tab = np.diag(Q), {}
    for q in range(4):
        for d in (-1, 1):
            u, best = wave(q, d, fi, amp), (1e99, None)
            for _ in range(30):
                b = np.where(u + rng.uniform(-1, 1, K) >= 0, 1.0, -1.0)
                while True:
                    s = 4 * dg - 4 * b * (Q @ (b - u))           # cost change of one flip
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


def play(tab, h, chips):
    q0 = np.concatenate([[0], np.cumsum(chips)[:-1]]) % 4
    c = np.concatenate([np.ones(h, int), chips])
    return np.concatenate([tab[(int(q), tuple(int(v) for v in c[i:i + h + 1]))] for i, q in enumerate(q0)])


def level(fi, amp, saws):
    """Peak IF current, RF level, LO leakage against it, margin of the driver's gain."""
    loss = -20 * math.log10(abs(D.lc(np.array([float(fi)]))[0]))
    i = amp * D.VLOGIC / 2 * np.sinc(fi / K) / (2 * D.R0) * 10 ** (-loss / 20)
    rf = D.dbm(i * i * D.R0 / 2) - D.CL
    return i, rf, D.LO_DBM - D.ISO - rf, D.G_DRV - (D.P_DRV - rf + saws * D.SAW_IL)


def case(label, fi, amp, tab, h, saws, chs):
    D.leak_dbc = level(fi, amp, saws)[2]
    chips = np.random.default_rng(1).choice([-1, 1], 1600)
    x = np.exp(0.5j * np.pi * np.cumsum(np.repeat(chips, K)) / K)
    v = play(tab, h, chips)
    for c in chs:
        D.chain(f"{label}, {saws} SAW", x, v, c, saws=saws)


def rate(k, fi, parts=None):
    """k Mbit/s, IF fi; parts = LS, CS, LP, CP, or None for the exact values of the design."""
    global K, t
    K, t = k, np.arange(k)
    g, dw, w0 = math.sqrt(2), 2e6 * math.pi * D.F0_BW, 2e6 * math.pi * fi
    D.FS, D.IF = float(k), float(fi)
    D.LS, D.CS, D.LP, D.CP = parts or (g * D.R0 / dw, dw / (g * D.R0 * w0 ** 2), dw * D.R0 / (g * w0 ** 2), g / (D.R0 * dw))
    h = 20 * np.log10(np.abs(D.lc(fr := np.linspace(5, 40, 35001))))
    p = fr[h > h.max() - 3]
    print(f"\n{k} Mbit/s, IF {fi} MHz: series {D.LS*1e6:.2f} uH + {D.CS*1e12:.1f} pF, shunt {D.LP*1e9:.1f} nH || {D.CP*1e12:.0f} pF; "
          f"loss {-np.interp(fi, fr, h):.2f} dB, -3 dB {p[0]:.1f} to {p[-1]:.1f} MHz")


def show(fi, amp, saws):
    i, rf, lk, m = level(fi, amp, saws)
    print(f"amplitude {amp}, {saws} SAW: {i*1e3:.1f} mA peak, {rf:.1f} dBm at RF, LO leakage {lk:.1f} dBc, driver gain margin {m:.1f} dB")


if __name__ == "__main__":
    IF, PARTS = 15, (2.4e-6, 47e-12, 100e-9, 1100e-12)       # E24; exact design values printed first
    D.LO_SPLIT = 920                                         # the image then falls where the SAW attenuates it most
    print("Columns: channel MHz | before the limiter: in band %, EVM %, outside 902-928 dB, from 960 MHz dBc/MHz | after it: the same")
    rate(K, IF)
    rate(K, IF, PARTS)
    for h in (0, 1, 2, 3):
        T = history_table(IF, .6, h)
        case(f"modulator, {h} chips before, {len(T)} patterns", IF, .6, T, h, 1, (915.,))
    for a in (.6, .8):
        show(IF, a, 1)
        case(f"searched, 8 patterns, A {a}", IF, a, searched_table(IF, a), 0, 1, (915.,))
    show(IF, 1.0, 1)
    for D.VLOGIC in (1.8, 3.0, 2.8):
        print(f"stream swing {D.VLOGIC} V: ", end="")
        show(IF, 1.0, 2)
    D.VLOGIC = 3.0                                            # logic buffer on the +3.0 V RF rail (24 mA class) between MCU and filter
    i, rf, lk, m = level(IF, 1.0, 2)
    loss = -20 * math.log10(abs(D.lc(np.array([float(IF)]))[0]))
    i_buf = i * 10 ** (loss / 20)                            # peak IF current out of the buffer, ahead of the filter loss
    p_buf = i_buf / math.pi * D.VLOGIC * 1e3                # rail current = half-wave of the IF current
    budget = open("results/efficiency_budget.txt").read()
    eta = float(re.search(r"10 mA\s+[\d.]+ %.*?mA\s+\d+ mW\s+([\d.]+)\s+([\d.]+)", budget).group(2))
    p_cell = 10 ** 2.8 / (eta / 100)
    print(f"logic buffer on 3.0 V: {i_buf*1e3:.1f} mA peak out of it, {i*1e3:.1f} mA into the mixer (1 dB compression at 11.2 mA); "
          f"about {p_buf:.0f} mW from the rail, {p_buf/0.9:.0f} mW from the cell: battery-to-RF at a 3.7 V cell {eta:.1f} % -> "
          f"{100 * 10**2.8 / (p_cell + p_buf/0.9):.1f} % (LO stage at +13 dBm kept)")
    D.VLOGIC = 2.8
    T = searched_table(IF, 1.0)
    for n in (1, 2):
        case("searched, 8 patterns, A 1.0", IF, 1.0, T, 0, n, (903., 915., 920., 921., 927.))
    print("patterns, hexadecimal, first bit first (start phase, direction):", *(f"{q}{'+' if d[0] > 0 else '-'}:{int(''.join('1' if b > 0 else '0' for b in T[(q, d)]), 2):0{(K+3)//4}x}" for q, d in T))
