"""Microstrip helpers shared by the prototype scripts.

Model: Hammerstad-Jensen closed forms for Z0 and effective permittivity (zero strip
thickness, no dispersion), dielectric loss from tan(delta), conductor loss from the
surface resistance of smooth copper. Discontinuities (open ends, tees, steps) are NOT
modelled here; the 3D FEM tasks in the stage PRDs add them.

Stackup (PRD 00 section 2): h = 0.762 mm, er = 2.65, tan(delta) = 0.003, 35 um copper.
"""
import numpy as np
from scipy.optimize import brentq

ER, H, TAND, SIGMA, C0 = 2.65, 0.762e-3, 0.003, 5.8e7, 299_792_458.0


def z0_eeff(w):
    """Characteristic impedance [ohm] and effective permittivity of a strip of width w [m]."""
    u = w / H
    a = 1 + np.log((u**4 + (u / 52) ** 2) / (u**4 + 0.432)) / 49 + np.log(1 + (u / 18.1) ** 3) / 18.7
    b = 0.564 * ((ER - 0.9) / (ER + 3)) ** 0.053
    ee = (ER + 1) / 2 + (ER - 1) / 2 * (1 + 10 / u) ** (-a * b)
    fu = 6 + (2 * np.pi - 6) * np.exp(-((30.666 / u) ** 0.7528))
    return 60 * np.log(fu / u + np.sqrt(1 + (2 / u) ** 2)) / np.sqrt(ee), ee


def width_for_z0(z):
    return brentq(lambda w: z0_eeff(w)[0] - z, 0.05e-3, 80e-3)


class Line:
    """A microstrip line defined by its width [m] or its impedance [ohm]."""

    def __init__(self, w=None, z0=None):
        self.w = width_for_z0(z0) if w is None else w
        self.z0, self.eeff = z0_eeff(self.w)

    def alpha(self, f):
        """Attenuation [Np/m]."""
        a_d = 27.3 * ER * (self.eeff - 1) * TAND / (np.sqrt(self.eeff) * (ER - 1) * (C0 / f))
        a_c = 8.686 * np.sqrt(np.pi * f * 4e-7 * np.pi / SIGMA) / (self.z0 * self.w)
        return (a_d + a_c) / 8.686

    def lam_g(self, f):
        return C0 / f / np.sqrt(self.eeff)

    def _gl(self, length, f):
        return (self.alpha(f) + 1j * 2 * np.pi * f * np.sqrt(self.eeff) / C0) * length

    def series(self, length, f):
        gl = self._gl(length, f)
        return np.array([[np.cosh(gl), self.z0 * np.sinh(gl)], [np.sinh(gl) / self.z0, np.cosh(gl)]])

    def open_stub(self, length, f):
        return shunt(np.tanh(self._gl(length, f)) / self.z0)

    def short_stub(self, length, f):
        return shunt(1 / (self.z0 * np.tanh(self._gl(length, f))))


def shunt(y):
    return np.array([[1, 0], [y, 1]], dtype=complex)


def y_in(m, zl=50.0):
    a, b, c, d = m.ravel()
    return (c * zl + d) / (a * zl + b)


def s21(m, z0=50.0):
    a, b, c, d = m.ravel()
    return 2 / (a + b / z0 + c * z0 + d)


def loss_db(m, zl=50.0):
    """Dissipative loss of a two-port terminated in zl (power in / power in the load)."""
    a, b, c, d = m.ravel()
    v_in, i_in = a + b / zl, c + d / zl
    return 10 * np.log10(0.5 * np.real(v_in * np.conj(i_in)) / (0.5 / zl))


if __name__ == "__main__":
    f = 915e6
    print("Microstrip reference table, 915 MHz (PRD 00 section 2)")
    for z in (30, 50, 70.7, 100, 120):
        ln = Line(z0=z)
        print(f"Z0={z:6.1f} ohm  w={ln.w*1e3:6.2f} mm  eeff={ln.eeff:.3f}  lambda_g={ln.lam_g(f)*1e3:6.1f} mm  "
              f"loss={ln.alpha(f)*8.686:.2f} dB/m")
    print("Narrow traces used as printed inductors and tuning traces:")
    for w_mm in (0.3, 0.4, 0.6, 1.0):
        ln = Line(w=w_mm * 1e-3)
        l_per_mm = ln.z0 * np.sqrt(ln.eeff) / C0 * 1e6
        q = np.pi / ln.lam_g(f) / ln.alpha(f)
        print(f"w={w_mm:4.2f} mm  Z0={ln.z0:6.1f} ohm  eeff={ln.eeff:.3f}  L={l_per_mm:.3f} nH/mm  Q={q:.0f}")
