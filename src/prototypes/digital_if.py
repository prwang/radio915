"""Chain model of the digital IF modulator (PRD 03): one-bit stream -> IF filter -> mixer -> two SAWs -> saturated final.

Used by digital_if_table.py (the stored patterns) and digital_if_chain.py (level and masks of the design).
- Stream: one bit per 1/78 us (SPI at 78 Mbit/s), held for one bit (NRZ), oversampled OS times.
- IF filter: a transfer function supplied by the caller (if_filter.py); the caller's nonlinear IF port is applied to the filtered waveform.
- Mixer: ideal multiplier plus the LO leaking through, as a tone one IF away from the carrier. LO below the carrier up to LO_SPLIT,
  above it from the next channel, so the image (30 MHz from the carrier) and its mirror stay below 960 MHz.
- SAW: RFMi SF2098H at its guaranteed attenuation (RFM datasheet of 9/20/11, minimum attenuation), zero phase, linear in dB
  between the passband edge and the first guaranteed point; nothing is guaranteed at 882.5-902 and 928-970 MHz.
- Final: a hard limiter (worst case for the mirrored image); only the zone around the carrier. Optionally its output is multiplied by a supply
  modulation, the complex gain of the final against time (the V_PA converter's burst ripple through the final, vpa_pfm.py).
Not in the model: clock jitter, unequal edges of the stream, SAW ripple and group delay, AM-PM of the real driver and final.
Outputs per channel: share of power in +/-1.5 MHz (1.5 chip rates), error vector in that band, highest 100 kHz outside 902-928 MHz against
the highest inside, highest 1 MHz from 960 MHz up against the total. Limit of the last: -41.2 dBm/MHz EIRP at +28 dBm = -69.2 dBc/MHz.
"""
import math
import numpy as np

FS, IF = 78.0, 15.0                        # Mbit/s, MHz
OS = 8                                     # samples per bit
LO_SPLIT = 920                             # MHz: LO below the carrier up to this channel, above it from the next
SAW_F = [0, 857.4, 857.5, 882.5, 902, 928, 970, 1005, 1006, 1110, 1111, 3000]
SAW_A = [40, 40, 35, 35, 0, 0, 35, 35, 45, 45, 30, 30]


def chain(label, x, v, ch, lc, ifshape, leak_dbc, saws, supply=None):
    """x: ideal complex envelope per bit; v: the +/-1 stream; ch: channel in MHz; lc(f): IF filter transfer, f in MHz;
    ifshape: the IF port's nonlinearity on the filtered waveform; leak_dbc: LO through the mixer against the signal; saws: number of
    SAWs; supply(t): complex gain of the final at the times t [us], applied after the limiter (None: constant). Prints one line and returns
    (before, after) the limiter."""
    n = len(v) * OS
    f = np.fft.fftfreq(n, 1 / (FS * OS))
    V = np.fft.fft(ifshape(np.real(np.fft.ifft(np.fft.fft(np.repeat(v, OS)) * lc(f)))))
    B = np.roll(V, -int(round(IF / (FS * OS) * n)))           # f = 0 is now the carrier
    ref = np.fft.fft(np.repeat(x, OS))
    band = np.abs(f) < 1.5                                   # +/-1.5 chip rates at 1 Mchip/s
    B[np.argmin(np.abs(f + IF))] += 10 ** (leak_dbc / 20) * np.sqrt(np.sum(np.abs(B[band]) ** 2))
    rf = ch + (f if ch <= LO_SPLIT else -f)
    B = B * 10 ** (-saws * np.interp(rf, SAW_F, SAW_A) / 20)
    s = np.fft.ifft(B)
    out = []
    lim = s / np.maximum(np.abs(s), 1e-12)
    if supply is not None:
        lim = lim * supply(np.arange(n) / (FS * OS))
    for y in (s, lim):
        Y = np.fft.fft(y)
        P = np.abs(Y) ** 2
        P /= P.sum()
        r, z, fb = ref[band], Y[band], f[band]
        t = np.argmax(np.abs(np.fft.ifft(np.where(band, Y * np.conj(ref), 0)))) / (FS * OS)
        e = min(1 - abs(np.vdot(r * np.exp(-2j * np.pi * fb * (t + d)), z)) ** 2 / (np.vdot(r, r).real * np.vdot(z, z).real)
                for d in np.linspace(-1, 1, 21) / (FS * OS))
        o = np.argsort(rf)
        cs, g = np.concatenate([[0], np.cumsum(P[o])]), rf[o]

        def peak(w, lo, hi):
            a = np.arange(lo, hi - w + 1e-9, w)
            return 10 * math.log10((cs[np.searchsorted(g, a + w)] - cs[np.searchsorted(g, a)]).max() + 1e-30)
        out.append((100 * P[band].sum(), 100 * math.sqrt(e), max(peak(.1, 815, 902), peak(.1, 928, 1015)) - peak(.1, 902, 928),
                    peak(1, 960, 1240)))
    print(f"{label:40s} {ch:.0f} " + " |".join(f"{a:6.1f}{b:6.1f}{c:7.1f}{d:8.1f}" for a, b, c, d in out))
    return out
