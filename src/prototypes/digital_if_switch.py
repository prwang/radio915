"""One-bit digital IF with an RF switch as the modulator (study 00_system/slim_front_end_study.md, section 3.8).

The stream drives the control pin of a switch that takes the LO from the 0 or the 180 degree output of a balun, so it multiplies the LO by
+1 or -1. There is no analogue IF and no LC filter: the noise must be shaped so that SAW and final together meet the masks.
Bit rate, IF and LO side are chosen too: for each channel the program takes the best of IFS on both sides of the carrier (whole MHz, because the
PLL steps in 1 MHz), since patterns and IF are only stored numbers. Eight one-chip patterns per channel, in two steps:
1. noise shaper with look-ahead: the error weighted by what reaches the final (two SAWs), 30 times more inside +/-1.5 MHz, and FAR times
   (1, 30 or 300) more where pairs of noise lines mix to 960 MHz, its root for triples; Cholesky factor of that weight = optimal shaping filter; beam search;
2. bit flips with the SAWs and a hard-limiting final inside the loop (exact gradient by the adjoint, flips checked by evaluation). Score: sum of
   log(1 + power / limit) over every 1 MHz from 958.5 MHz (limit -72.5 dBc) and every 100 kHz outside the band (-33.5 dB of the total),
   plus the error vector against 3 %. Fixed number of steps, periodic sequence of 32 chips. Step 2 is kept if its score is lower.
Check on 1200 other random chips with the chain of digital_if.py. Switch edges are ideal.
Run: digital_if_switch.py [bit rate in Mbit/s], default 182 (double data rate on a 91 MHz clock = 3.5 x 26 MHz); 78 is the plain SPI.
"""
import math
import sys
import numpy as np
import scipy.fft as sf
import scipy.linalg as sl
import digital_if as D
import digital_if_table as T

IFS = {78: (15, 25), 156: (25, 32, 50), 182: (25, 32)}      # MHz
AMP, SAWS, OS, L = 1.2, 2, 4, 32           # IF amplitude against the +/-1 stream (a square wave has 1.27); SAWs; samples per bit; chips
LO_DBM, BALUN, SWITCH = 13.0, 1.0, 0.8     # dBm from the LO stage; dB, assumed; dB at 1 GHz, ADG919 datasheet
CARRIER_DBC = -25.0                        # LO left by the balance of balun and switch, against the signal (assumed)
W = 16                                     # threads


def saw(rf):
    return 10 ** (-SAWS * np.interp(rf, D.SAW_F, D.SAW_A) / 10)


def shaped(ch, k, beam=300):
    f, lo = np.arange(0, 2 * k, 0.5), ch - IF if ch <= D.LO_SPLIT else ch + IF
    w, d = np.zeros_like(f), 960 - ch
    for rf in (lo + f, lo - f):
        o = np.abs(rf - ch)
        w += saw(rf) * np.where(o <= 1.5, 30, np.where(o > d / 2 - 1, FAR, np.where(o > d / 3 - 1, FAR ** .5, 1)))
    E = np.exp(-2j * np.pi * np.outer(f, T.t) / k)
    R = sl.cholesky(np.real(E.conj().T @ ((w * np.sinc(f / k) ** 2 + 1e-5)[:, None] * E)) + 1e-9 * np.eye(k))
    tab = np.zeros((8, k))
    for q in range(2):
        for d in (0, 1):
            u = R @ T.wave(q, 2 * d - 1, IF, AMP)
            B, c = np.zeros((1, k)), np.zeros(1)
            for i in range(k - 1, -1, -1):
                s = B[:, i + 1:] @ R[i, i + 1:] - u[i]
                C = np.concatenate([c + (s + R[i, i]) ** 2, c + (s - R[i, i]) ** 2])
                o = np.argpartition(C, beam)[:beam] if len(C) > beam else np.arange(len(C))
                B, n = B[o % len(c)], len(c)
                B[:, i], c = np.where(o < n, 1.0, -1.0), C[o]
            tab[2 * q + d] = B[np.argmin(c)]
            tab[2 * q + 4 + d] = -tab[2 * q + d]             # half a turn of phase = all bits inverted
    return tab


class Loop:
    """Periodic stream through SAWs and limiter, score against the masks, gradient for every stored bit."""

    def __init__(self, k, ch):
        r = np.random.default_rng(5)
        while (c := r.choice([-1, 1], L)).sum() % 4:
            pass
        self.k, self.n = k, k * L * OS
        self.idx = 2 * (np.concatenate([[0], np.cumsum(c)[:-1]]) % 4) + (c > 0)
        f = np.fft.fftfreq(self.n, 1 / (k * OS))
        rf = ch + (f if ch <= D.LO_SPLIT else -f)
        self.H, self.sh = np.sqrt(saw(rf)), int(round(IF * self.n / (k * OS)))
        self.band, self.leak = np.abs(f) < 1.5, np.argmin(np.abs(f + IF))
        self.ref = np.fft.fft(np.repeat(np.exp(0.5j * np.pi * np.cumsum(np.repeat(c, k)) / k), OS))[self.band] / self.n
        self.p = np.vdot(self.ref, self.ref).real
        m = np.full(self.n, -1)
        for lo, hi, w, base in ((958.5, 1000, 1, 0), (860, 901.98, .1, 100), (928.02, 958.5, .1, 600)):
            a = (rf >= lo) & (rf < hi)
            m[a] = base + ((rf[a] - lo) / w).astype(int)
        u, self.bin = np.unique(m, return_inverse=True)
        self.lim = np.where(u < 0, np.inf, np.where(u < 100, 10 ** -7.25, 10 ** -3.35))

    def forward(self, tabs):
        v = np.repeat(tabs[:, self.idx].reshape(len(tabs), -1), OS, axis=1).astype(np.complex64)
        B = np.roll(sf.fft(v, workers=W), -self.sh, axis=1)
        B[:, self.leak] += 10 ** (CARRIER_DBC / 20) * np.sqrt((np.abs(B[:, self.band]) ** 2).sum(1))
        s = sf.ifft(B * self.H.astype(np.float32), workers=W)
        e = np.maximum(np.abs(s), 1e-6)
        return e, s / e, sf.fft(s / e, workers=W) / self.n

    def score(self, Y):
        Pb = np.stack([np.bincount(self.bin, p) for p in np.abs(Y) ** 2])
        g = Y[:, self.band] @ self.ref.conj() / self.p
        E = Y[:, self.band] - g[:, None] * self.ref
        ev = (np.abs(E) ** 2).sum(1) / (np.abs(g) ** 2 * self.p)
        return np.log1p(Pb / self.lim).sum(1) + 10 * np.log1p(ev / .03 ** 2), Pb, E, g, ev

    def gradient(self, tab):
        e, y, Y = self.forward(tab[None])
        J, Pb, E, g, ev = self.score(Y)
        G = (1 / (self.lim + Pb[0]))[self.bin] * Y[0]
        G[self.band] += 10 / (.03 ** 2 + ev[0]) * E[0] / (abs(g[0]) ** 2 * self.p)
        gs = 1j * y[0] * np.real(np.conj(sf.ifft(G, workers=W)) * 1j * y[0]) / e[0]      # a limiter passes only the part across y
        gv = np.real(sf.ifft(np.roll(sf.fft(gs, workers=W) * self.H, self.sh), workers=W)).reshape(L, self.k, OS).sum(2)
        out = np.zeros_like(tab)
        np.add.at(out, self.idx, gv)
        return J[0], out

    def improve(self, tab, steps):
        r, n = np.random.default_rng(0), tab.size

        def trial(groups):
            t = np.repeat(tab[None], len(groups), 0)
            for a, g in zip(t, groups):
                a.ravel()[list(g)] *= -1
            return t, self.score(self.forward(t)[2])[0]
        J = None
        for _ in range(steps):
            J, g = self.gradient(tab)
            c = np.argsort((-tab * g).ravel())[:n // 2]
            c = np.concatenate([c[:12], r.choice(c[12:], 12, replace=False)])
            Jc = trial([[i] for i in c])[1]
            good = [i for i in c[np.argsort(Jc)] if Jc[list(c).index(i)] < J]
            t, Jt = trial([good[:z] for z in (1, 2, 4, 8) if z <= len(good)] if good else [r.choice(n, 2, replace=False) for _ in range(48)])
            if Jt.min() < J:
                tab, J = t[np.argmin(Jt)], Jt.min()
        return tab, J


if __name__ == "__main__":
    k = int(sys.argv[1]) if len(sys.argv) > 1 else 182
    D.leak_dbc, D.FS, T.K, T.t = CARRIER_DBC, float(k), k, np.arange(k)
    IF = IFS[k][0]
    rf = LO_DBM - BALUN - SWITCH + 20 * math.log10(AMP / 2 * np.sinc(IF / k))
    need = D.P_DRV - rf + SAWS * D.SAW_IL
    print(f"{k} Mbit/s: {rf:.1f} dBm at RF with the LO at {LO_DBM:.0f} dBm; driver gain needed {need:.1f} dB, margin {D.G_DRV-need:.1f} dB")
    print(f"Rate-distortion bound: {k} Mbit/s for the 26 MHz that the SAW passes = {k/52:.2f} bit per real sample = {6.02*k/52:.0f} dB of signal to passed noise")
    print("Columns: channel MHz | before the limiter: in band %, EVM %, outside 902-928 dB, from 960 MHz dBc/MHz | after it: the same")
    chips = np.random.default_rng(1).choice([-1, 1], 1200)
    x = np.exp(0.5j * np.pi * np.cumsum(np.repeat(chips, k)) / k)
    play = lambda t: t[2 * (np.concatenate([[0], np.cumsum(chips)[:-1]]) % 4) + (chips > 0)].ravel()
    for ch in (903., 909., 915., 918., 921., 924., 927.):
        best = None
        for IF in IFS[k]:
            for side in (2000, 0):                           # LO below, above the carrier
                D.LO_SPLIT, D.IF = side, float(IF)
                loop = Loop(k, ch)
                for FAR in (1, 30, 300):
                    t = shaped(ch, k)
                    J = loop.gradient(t)[0]
                    if best is None or J < best[0]:
                        best = (J, IF, side, loop, t)
        _, IF, D.LO_SPLIT, loop, t = best
        D.IF = float(IF)
        t, J = loop.improve(t, 200 if k <= 78 else 70)
        D.chain(f"IF {IF}, LO {ch - IF if D.LO_SPLIT else ch + IF:.0f}, score {J:.0f}", x, play(t), ch, filt=False, saws=SAWS)
        if ch in (903., 915.):
            for ns in (0.1, 0.5):
                D.chain(f"  every second bit {ns} ns late", x, play(t), ch, filt=False, saws=SAWS, skew=ns * k / 1e3)
