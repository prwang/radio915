"""I/Q sample rate of the STM32G431 (PRD 07 section 2, PRD 03 BB filter).

Half-sine O-QPSK, random chips, through a zero-order-hold 12-bit DAC, the on-chip op-amp follower (one pole at its gain-bandwidth
product) and the 3rd-order Bessel baseband filter. Reports the worst DAC image and the error vector of the whole baseband path, for
the two chip rates and the candidate filter corners, and the slew rate the op-amp needs.
Datasheet facts (ST DS12589 Rev 6): DAC3 15 Msps maximum, full-scale settling to 1 LSB through the op-amp 93 ns typical, 125 ns
maximum at VDDA > 2.7 V (Table 70); op-amp GBW 7 MHz minimum, 13 MHz typical, slew rate 2.5 V/us minimum in normal mode and 18 V/us
minimum in high-speed mode (Table 74). DAC settling, I/Q mismatch and mixer errors are not in the model.
"""
import numpy as np

N_CHIPS, OS, BITS = 2048, 240, 12      # chips simulated, time points per chip, DAC resolution
GBW_MIN, FS_MAX, SWING = 7e6, 15e6, 2.0   # Hz, samples/s, V peak to peak at the pin (start value)


def bessel3(f, fc):
    s = 1j * f / fc * 1.7557           # -3 dB at fc
    return 15 / (s**3 + 6 * s**2 + 15 * s + 15)


def spectrum(chips, sps=None):
    """Spectrum of I + jQ; sps = samples per chip of the DAC, None = the ideal waveform."""
    n = np.arange(2 * OS)
    if sps:
        h = OS // sps
        q = 2 ** (BITS - 1) - 1
        pulse = np.round(np.sin(np.pi * ((n // h) * h + h / 2) / (2 * OS)) * q) / q
    else:
        pulse = np.sin(np.pi * n / (2 * OS))
    x = np.zeros((2, N_CHIPS * OS))
    for k, c in enumerate(chips):
        np.add.at(x[k % 2], (k * OS + n) % x.shape[1], c * pulse)
    return np.fft.fft(x[0] + 1j * x[1])


def evm(y, ref, f, rc):
    m = np.abs(f) < 1.5 * rc           # main lobe of the half-sine O-QPSK spectrum is +/-0.75 rc
    y, r, f = y[m], ref[m], f[m]
    best = 1.0
    for tau in np.linspace(0, 1.0 / rc, 1001):      # the receiver removes delay, gain and phase
        z = y * np.exp(2j * np.pi * f * tau)
        rho = abs(np.vdot(z, r)) ** 2 / (np.vdot(z, z).real * np.vdot(r, r).real)
        best = min(best, np.sqrt(max(1 - rho, 0)))
    return 100 * best


def image(y, f, rc, fs):
    p, b = np.abs(y) ** 2, np.round(f / 1e5).astype(int)
    d = np.bincount(b - b.min(), p)
    fb = (np.arange(len(d)) + b.min()) * 1e5
    return 10 * np.log10(d[np.abs(fb) > fs - 1.25 * rc].max() / d.max())


if __name__ == "__main__":
    chips = np.random.default_rng(1).choice([-1, 1], N_CHIPS)
    ref = spectrum(chips)
    raw = {s: spectrum(chips, s) for s in (3, 4, 6, 8)}
    for rc, options in ((1e6, (8,)), (2e6, (3, 4, 6, 8))):
        f = np.fft.fftfreq(N_CHIPS * OS, 1 / (rc * OS))
        for fc in (1.5e6, 2.0e6, 3.0e6):
            for s in options:
                y = raw[s] / (1 + 1j * f / GBW_MIN) * bessel3(f, fc)
                print(f"{rc/1e6:.0f} Mchip/s, {s} samples/chip = {s*rc/1e6:2.0f} Msps per channel"
                      f"{' (above the 15 Msps limit)' if s*rc > FS_MAX else ''}, Bessel {fc/1e6:.1f} MHz: "
                      f"worst image {image(y, f, rc, s*rc):6.1f} dBc, error vector {evm(y, ref, f, rc):4.1f} %")
        print(f"    op-amp slew needed at {SWING:.0f} V peak to peak: {np.pi * rc / 2 * SWING / 2 / 1e6:.1f} V/us for the waveform")
