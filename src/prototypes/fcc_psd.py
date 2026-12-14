"""FCC 15.247 checks for half-sine O-QPSK (= MSK) (PRD 07 section 4, design doc "Regulatory").

MSK power spectral density (bit period T = chip period):
  S(f) = P * (16 T / pi^2) * [cos(2 pi f T) / (1 - 16 f^2 T^2)]^2 ,  integral over f = P.
Peak density in 3 kHz and the 6 dB bandwidth follow directly. Valid for scrambled data.
"""
import numpy as np


def s_norm(f, t):
    x = f * t
    with np.errstate(divide="ignore", invalid="ignore"):
        v = (np.cos(2 * np.pi * x) / (1 - 16 * x * x)) ** 2
    return np.where(np.isclose(np.abs(x), 0.25), (np.pi / 4) ** 2, v) * 16 * t / np.pi ** 2


if __name__ == "__main__":
    for rc in (1e6, 2e6):
        t = 1 / rc
        f = np.linspace(-8 * rc, 8 * rc, 1_600_001)
        s = s_norm(f, t)
        frac_3k = s_norm(np.array([0.0]), t)[0] * 3e3
        half = f[(f > 0) & (s <= s.max() / 4)][0]
        print(f"{rc/1e6:.0f} Mchip/s: integral {np.trapezoid(s, f):.4f}; peak density in 3 kHz = {10*np.log10(frac_3k):.1f} dB "
              f"below total power; 6 dB bandwidth = {2*half/1e3:.0f} kHz")
        for p_dbm in (28.0, 29.0):
            print(f"    at {p_dbm:.0f} dBm: {p_dbm + 10*np.log10(frac_3k):.1f} dBm / 3 kHz (limit 8 dBm)")
