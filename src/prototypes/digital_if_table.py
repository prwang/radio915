"""The 8 stored one-chip bit patterns of the digital IF modulator (PRD 03 section 2.1, PRD 07 section 2).

Half-sine O-QPSK is MSK: over one chip the phase turns by +90 or -90 degrees, and the 15 MHz IF makes a whole number of cycles in
the 78 bits of a chip (78 Mbit/s = 3 x the 26 MHz reference), so a chip is one of 8 waveforms: 4 start phases x 2 directions.
The stream is the sum of its one-chip pieces, so its error spectrum is the sum of the pieces' error spectra: a pattern whose own
error is small in the band is good next to any neighbour, and no history is needed.
Each pattern is searched offline: the 78 bits that minimise the error energy behind the IF filter of if_filter.py (read from
results/if_filter.json through if_filter.lc), weighted 100 times more inside +/-1.5 MHz of the IF. With no modulator in the
loop there is no stability limit, so the IF amplitude is 1.0 of the bit level.
Search: 1- and 2-bit flips to a local minimum from 30 dithered starts per pattern, fixed seed.
Writes results/digital_if_table.json (the patterns, first bit first), read by digital_if_chain.py and by the firmware (PRD 07).
"""
import json
import numpy as np
import if_filter as F

K, IF, AMP = 78, 15.0, 1.0                 # bits per chip at 1 Mchip/s, MHz, IF amplitude against the bit level
t = np.arange(K)
rng = np.random.default_rng(2)


def wave(q, d, amp=AMP):
    """IF waveform of one chip: start phase q (units of 90 degrees), direction d = +1 or -1."""
    return amp * np.cos(np.pi / 2 * (q + d * (t + 1) / K) + 2 * np.pi * IF * t / K)


def searched_table(amp=AMP):
    f = np.arange(0, K / 2, 0.25)
    w = np.abs(F.lc(f)) ** 2 * np.sinc(f / K) ** 2 * np.where(np.abs(f - IF) <= 1.5, 100, 1)
    E = np.exp(-2j * np.pi * np.outer(f, t) / K)
    Q = np.real(E.conj().T @ (w[:, None] * E))
    dg, tab = np.diag(Q), {}
    for q in range(4):
        for d in (-1, 1):
            u, best = wave(q, d, amp), (1e99, None)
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
            tab[(q, d)] = best[1]
    return tab


def play(tab, chips):
    """The stream for a chip sequence (+1/-1 = direction of the phase turn)."""
    q0 = np.concatenate([[0], np.cumsum(chips)[:-1]]) % 4
    return np.concatenate([tab[(int(q), int(c))] for q, c in zip(q0, chips)])


def load():
    """The patterns as stored in results/digital_if_table.json."""
    js = json.load(open("results/digital_if_table.json"))
    return {(p["phase"], p["direction"]): np.array([1.0 if b == "1" else -1.0 for b in p["bits"]]) for p in js["patterns"]}


if __name__ == "__main__":
    tab = searched_table()
    print(f"{len(tab)} patterns of {K} bits, IF {IF:.0f} MHz, amplitude {AMP}, weighted by the IF filter of if_filter.py")
    rows = []
    for (q, d), b in tab.items():
        bits = "".join("1" if v > 0 else "0" for v in b)
        rows.append(dict(phase=q, direction=d, bits=bits, hex=f"{int(bits, 2):0{(K + 3) // 4}x}"))
        u = wave(q, d)
        print(f"  start phase {q * 90:3d} deg, direction {'+' if d > 0 else '-'}: {rows[-1]['hex']}  "
              f"(ones {bits.count('1')}, correlation with the IF waveform {np.dot(b, u) / np.linalg.norm(b) / np.linalg.norm(u):.3f})")
    json.dump(dict(bits_per_chip=K, if_mhz=IF, amplitude=AMP, first_bit_first=True, patterns=rows),
              open("results/digital_if_table.json", "w"), indent=1)
