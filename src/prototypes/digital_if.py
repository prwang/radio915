"""One-bit digital IF for the modulator: band-pass delta-sigma stream -> LC filter -> one mixer -> SAW -> saturated PA.

Study of 00_system/slim_front_end_study.md. Chain: half-sine O-QPSK (MSK) on a 25 MHz IF, one-bit noise-shaped at 100 Mbit/s, held for
one bit (NRZ); two-resonator LC band-pass at the IF (ladder: series L-C, then shunt L||C across the mixer's IF port) between 50 ohm
resistances, with inductor losses; ideal multiplying mixer plus LO leakage; SF2098H SAW at its guaranteed attenuation, zero phase;
PA = hard limiter (worst case for the mirrored image; only the zone around the carrier).
SAW data: RFM datasheet SF2098H of 9/20/11 (minimum attenuation); linear in dB between the passband edge and the first guaranteed point.
Not in the model: clock jitter, mixer compression, SAW ripple and group delay, AM-PM of the real driver and final.
Outputs: error vector in +/-1.5 chip rates; share of power in that band; highest 100 kHz outside 902-928 MHz against the highest inside;
highest 1 MHz from 960 MHz up against the total. Limit of the last: -41.2 dBm/MHz EIRP at +28 dBm = -69.2 dBc/MHz.
"""
import math
import numpy as np
import scipy.signal as S

FS, IF, R0 = 100.0, 25.0, 50.0             # Mbit/s, MHz, ohm
F0_BW = 4.0                                # MHz, Butterworth design bandwidth
LS, CS, LP, CP, QL = 2.7e-6, 15e-12, 36e-9, 1100e-12, 20.0   # E24 values; QL = inductor Q at 25 MHz (start value)
AMP, HINF = 0.6, 1.5                       # IF amplitude against the bit level; out-of-band gain of the noise transfer function
VLOGIC = 2.8                               # V, stream swing, 50 ohm source (start value)
CL, LO_DBM, ISO, SAW_IL, P_DRV, G_DRV = 7.26, 10.0, 42.0, 2.0, 14.1, 20.0   # mixer, LO at the mixer, SAW, driver output and expected gain
OS, N = 8, 1 << 17
LO_SPLIT = 915                             # MHz
SAW_F = [0, 857.4, 857.5, 882.5, 902, 928, 970, 1005, 1006, 1110, 1111, 3000]
SAW_A = [40, 40, 35, 35, 0, 0, 35, 35, 45, 45, 30, 30]
rng = np.random.default_rng(1)
dbm = lambda w: 10 * math.log10(w * 1e3)


def lc(f):
    """Transfer to the mixer port, 1 = matched and lossless; f in MHz."""
    w = 2e6 * np.pi * np.where(f == 0, 1e-6, f)
    rl = 2e6 * np.pi * IF / QL
    zs = R0 + 1j * w * LS + rl * LS + 1 / (1j * w * CS)
    y = 1 / R0 + 1 / (1j * w * LP + rl * LP) + 1j * w * CP
    return 2 / (1 + zs * y)


def ntf(order, halfbw):
    """Band-pass noise transfer function at fs/4: optimised zeros, Butterworth poles set for the out-of-band gain HINF."""
    n = order // 2
    z = np.exp(4j * np.pi * halfbw * np.polynomial.legendre.leggauss(n)[0])
    lo, hi = 1e-3, 0.49
    for _ in range(50):
        c = (lo + hi) / 2
        p = S.butter(n, 2 * c, "high", output="zpk")[1]
        lo, hi = (c, hi) if abs(np.prod(-1 - z) / np.prod(-1 - p)) < HINF else (lo, c)
    up = lambda q: np.real(np.poly(np.concatenate([1j * np.sqrt(q + 0j), -1j * np.sqrt(q + 0j)])))
    return up(z), up(p)


def modulate(u, b, a):
    """One-bit quantiser with the error filtered by b/a - 1 (transposed direct form; odd taps are zero at fs/4)."""
    m = len(a) - 1
    b, a, s, v = list(b), list(a), [0.0] * (m + 1), []
    for x in u.tolist():
        h = s[0]
        y = x + h
        q = 1.0 if y >= 0 else -1.0
        if abs(y) > 50:
            raise SystemExit("modulator unstable")
        e = q - y
        w = h + e
        for k in range(m):
            s[k] = s[k + 1] + b[k + 1] * e - a[k + 1] * w
        v.append(q)
    return np.array(v)


def stream(rc=1.0, order=4, table=False):
    """Ideal envelope and bits. table = eight stored one-chip segments, each made from a cleared modulator."""
    k = int(FS / rc)
    n = N // (4 * k) * 4 * k                                  # whole chips and a whole number of IF cycles
    c = rng.choice([-1, 1], n // k)
    ph = np.cumsum(np.repeat(c, k)) / k                       # units of 90 degrees
    x = np.exp(0.5j * np.pi * ph)
    f = ntf(order, rc / FS)
    if not table:
        return x, modulate(AMP * np.real(x * 1j ** (np.arange(n) % 4)), *f)
    t = np.arange(k)
    seg = {(q, d): modulate(AMP * np.cos(np.pi / 2 * (q + d * (t + 1) / k + t)), *f) for q in range(4) for d in (-1, 1)}
    q0 = (np.concatenate([[0], np.cumsum(c)[:-1]]) + k * np.arange(len(c))) % 4    # data phase and IF phase at the start of the chip
    return x, np.concatenate([seg[q, d] for q, d in zip(q0, c)])


def chain(label, x, v, ch, rc=1.0, filt=True, saws=1, leak=True, skew=0.0, ifshape=None):
    n = len(v) * OS
    f = np.fft.fftfreq(n, 1 / (FS * OS))
    w = np.repeat(v, OS)
    if skew:                                                  # every second bit starts late by this part of a bit (double data rate)
        w[OS::2 * OS] += skew * OS * (np.roll(v, 1) - v)[1::2]
    V = np.fft.fft(w)
    if filt:
        V = V * lc(f)
    if ifshape is not None:                                   # a nonlinear IF port, applied to the filtered IF waveform
        V = np.fft.fft(ifshape(np.real(np.fft.ifft(V))))
    B = np.roll(V, -int(round(IF / (FS * OS) * n)))           # f = 0 is now the carrier
    ref = np.fft.fft(np.repeat(x, OS))
    band = np.abs(f) < 1.5 * rc
    if leak:                                                  # tone one IF away from the carrier
        B[np.argmin(np.abs(f + IF))] += 10 ** (leak_dbc / 20) * np.sqrt(np.sum(np.abs(B[band]) ** 2))
    rf = ch + (f if ch <= LO_SPLIT else -f)                   # LO below the carrier up to LO_SPLIT, above it from the next channel
    B = B * 10 ** (-saws * np.interp(rf, SAW_F, SAW_A) / 20)
    s = np.fft.ifft(B)
    out = []
    for y in (s, s / np.maximum(np.abs(s), 1e-12)):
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
        out.append((100 * P[band].sum(), 100 * math.sqrt(e), max(peak(.1, 815, 902), peak(.1, 928, 1015)) - peak(.1, 902, 928), peak(1, 960, 1240)))
    print(f"{label:50s} {ch:.0f} " + " |".join(f"{a:6.1f}{b:6.1f}{c:7.1f}{d:8.1f}" for a, b, c, d in out))


def set_rate(fs):
    """Bit rate in Mbit/s, IF at a quarter of it, exact values of the same LC design (F0_BW, 50 ohm)."""
    global FS, IF, LS, CS, LP, CP
    FS, IF = fs, fs / 4
    g, dw, w0 = math.sqrt(2), 2e6 * math.pi * F0_BW, 2e6 * math.pi * IF
    LS, CP = g * R0 / dw, g / (R0 * dw)
    CS, LP = 1 / (w0 ** 2 * LS), 1 / (w0 ** 2 * CP)


if __name__ == "__main__":
    g = math.sqrt(2)
    dw = 2e6 * np.pi * F0_BW
    print(f"LC filter, 2nd-order Butterworth, {IF:.0f} MHz centre, {F0_BW:.0f} MHz wide, 50 ohm both sides")
    w0 = 2e6 * np.pi * IF
    print(f"  exact: series {g*R0/dw*1e6:.2f} uH + {dw/(g*R0*w0**2)*1e12:.1f} pF, shunt {dw*R0/(g*w0**2)*1e9:.1f} nH || {g/(R0*dw)*1e12:.0f} pF")
    print(f"  chosen: series {LS*1e6:.1f} uH + {CS*1e12:.0f} pF, shunt {LP*1e9:.0f} nH || {CP*1e12:.0f} pF; inductor Q {QL:.0f}")
    fr = np.linspace(10, 60, 50001)
    h = 20 * np.log10(np.abs(lc(fr)))
    p = fr[h > h.max() - 3]
    at = lambda q: h.max() - np.interp(q, fr, h)
    loss = -np.interp(IF, fr, h)
    print(f"  loss at 25 MHz {loss:.2f} dB; -3 dB {p[0]:.1f} to {p[-1]:.1f} MHz; rejection at 15 / 20 / 30 / 35 MHz {at(15):.1f} / {at(20):.1f} / {at(30):.1f} / {at(35):.1f} dB")

    hold = math.sin(np.pi * IF / FS) / (np.pi * IF / FS)
    v_oc = AMP * VLOGIC / 2 * hold
    i_pk = v_oc / (2 * R0) * 10 ** (-loss / 20)
    p_if = dbm(i_pk ** 2 * R0 / 2)
    p_rf = p_if - CL
    leak_dbc = LO_DBM - ISO - p_rf
    print(f"Level: {VLOGIC} V stream at amplitude {AMP}, hold {20*math.log10(hold):.2f} dB -> {i_pk*1e3:.1f} mA peak, {p_if:.1f} dBm at the mixer IF port; {p_rf:.1f} dBm at RF")
    print(f"  LO leakage {LO_DBM-ISO:.0f} dBm = {leak_dbc:.1f} dBc before the SAW")
    for k in (1, 2):
        need = P_DRV - p_rf + k * SAW_IL
        print(f"  {k} SAW: {p_rf-k*SAW_IL:.1f} dBm at the driver, gain needed {need:.1f} dB, expected {G_DRV:.0f} dB: margin {G_DRV-need:.1f} dB")
    p9 = dbm(9e-3 ** 2 * R0 / 2) - CL
    print(f"  at 9 mA peak: {p9:.1f} dBm at RF; margin {G_DRV-(P_DRV-p9+SAW_IL):.1f} dB with 1 SAW, {G_DRV-(P_DRV-p9+2*SAW_IL):.1f} dB with 2")

    print("\nColumns: channel MHz | before the limiter: in band %, EVM %, outside 902-928 dB, from 960 MHz dBc/MHz | after it: the same")
    x, v = stream()
    chs = (903., 915., 927.)
    for c in chs:
        chain("ideal carrier (no quantiser, no filter, no leakage)", x, np.real(x * 1j ** (np.arange(len(x)) % 4)), c, filt=False, saws=2, leak=False)
    for lab, kw in (("order 4, no LC, 1 SAW", dict(filt=False)), ("order 4, LC, 1 SAW", {}), ("order 4, LC, 2 SAW", dict(saws=2))):
        for c in chs:
            chain(lab, x, v, c, **kw)
    for o in (6, 8):
        chain(f"order {o}, no LC, 1 SAW", *stream(order=o), 915., filt=False)
    chain("order 4 from 8 stored segments, LC, 2 SAW", *stream(table=True), 915., saws=2)
    chain("order 4, 2 Mchip/s, LC, 2 SAW", *stream(rc=2.0), 915., rc=2.0, saws=2)

    print("\nSlower streams, IF at a quarter of the bit rate, exact LC values, LO leakage as above")
    for fs in (75.0, 50.0):
        set_rate(fs)
        print(f"{fs:.0f} Mbit/s, IF {IF:.2f} MHz: series {LS*1e6:.2f} uH + {CS*1e12:.1f} pF, shunt {LP*1e9:.1f} nH || {CP*1e12:.0f} pF")
        x, v = stream()
        for c in chs:
            for k in (1, 2):
                chain(f"order 4, LC, {k} SAW, {fs:.0f} Mbit/s", x, v, c, saws=k)
        chain(f"8 stored segments, LC, 2 SAW, {fs:.0f} Mbit/s", *stream(table=True), 915., saws=2)
