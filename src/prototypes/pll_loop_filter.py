"""ADF4106 counters and 3rd-order passive loop filter (PRD 01 section 2).

Counters: f_PFD = f_ref / R;  N = P*B + A (dual-modulus prescaler P/P+1).
Loop filter: exact open-loop design. C3 and R3 are fixed (C3 several times the varactor-node
capacitance; R3*C3 pole per Banerjee, T3 = 0.25*T1), then C1, C2, R2 are solved so that
  |G(j wc)| = 1,  phase margin = PM,  and the phase peaks at wc.
G(s) = Icp * Kvco * Z(s) / (N * s),  Z(s) = (1 + s R2 C2) / (s (A2 s^2 + A1 s + A0)),
A0 = C1+C2+C3, A1 = C2 R2 (C1+C3) + C3 R3 (C1+C2), A2 = C1 C2 C3 R2 R3.
"""
import numpy as np
from scipy.optimize import least_squares

F_REF, R_CNT, P = 26e6, 26, 8
ICP, KVCO, FC, PM = 5e-3, 26e6, 100e3, 50.0     # A, Hz/V, Hz, deg. Kvco: in-band range 19-35 MHz/V from vco_tank.py (MAVR-001350), geometric centre 26
C3 = 33e-12
E24 = np.array([1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1])


def e24(x):
    d = 10 ** np.floor(np.log10(x))
    return E24[np.argmin(np.abs(E24 - x / d))] * d


def gain(f, c1, c2, r2, r3, c3=C3, n=915):
    s = 2j * np.pi * f
    a0, a1, a2 = c1 + c2 + c3, c2 * r2 * (c1 + c3) + c3 * r3 * (c1 + c2), c1 * c2 * c3 * r2 * r3
    return ICP * KVCO * (1 + s * r2 * c2) / (s * (a2 * s * s + a1 * s + a0)) / (n * s)


def crossover(c1, c2, r2, r3):
    f = np.logspace(3.5, 6.5, 6001)
    g = gain(f, c1, c2, r2, r3)
    i = np.argmin(np.abs(np.abs(g) - 1))
    return f[i], 180 + np.degrees(np.angle(g[i]))


def design():
    phi = np.radians(PM)
    wc = 2 * np.pi * FC
    t1 = (1 / np.cos(phi) - np.tan(phi)) / (wc * 1.25)
    r3 = e24(0.25 * t1 / C3)

    def res(x):
        c1, c2, r2 = np.exp(x)
        g = gain(FC, c1, c2, r2, r3)
        dph = np.angle(gain(FC * 1.01, c1, c2, r2, r3)) - np.angle(gain(FC / 1.01, c1, c2, r2, r3))
        return [np.log(abs(g)), np.degrees(np.angle(g)) + 180 - PM, np.degrees(dph) * 20]

    x = least_squares(res, np.log([80e-12, 680e-12, 6e3])).x
    return (*np.exp(x), r3)


if __name__ == "__main__":
    print(f"f_PFD = {F_REF/R_CNT/1e6:.3f} MHz (R = {R_CNT}); prescaler P = {P}")
    for ch in (903, 915, 927):
        b, a = divmod(ch, P)
        print(f"  {ch} MHz: N = {ch}, B = {b}, A = {a}, prescaler output {ch/P:.1f} MHz (300 MHz max)")
    c1, c2, r2, r3 = design()
    print(f"Exact solution for fc = {FC/1e3:.0f} kHz, PM = {PM:.0f} deg, Kvco = {KVCO/1e6:.0f} MHz/V, Icp = {ICP*1e3:.0f} mA, C3 = {C3*1e12:.0f} pF:")
    print(f"  C1 = {c1*1e12:.1f} pF, R2 = {r2/1e3:.2f} kohm, C2 = {c2*1e12:.0f} pF, R3 = {r3/1e3:.1f} kohm")
    v = (e24(c1), e24(c2), e24(r2), r3)
    fc, pm = crossover(*v)
    print(f"E24 values: C1 = {v[0]*1e12:.0f} pF, R2 = {v[2]/1e3:.1f} kohm, C2 = {v[1]*1e12:.0f} pF, R3 = {r3/1e3:.1f} kohm, C3 = {C3*1e12:.0f} pF")
    print(f"  -> crossover {fc/1e3:.0f} kHz, phase margin {pm:.1f} deg (N = 915)")
    for n in (903, 927):
        f = np.logspace(3.5, 6.5, 6001); g = gain(f, *v, n=n); i = np.argmin(np.abs(np.abs(g) - 1))
        print(f"  N = {n}: crossover {f[i]/1e3:.0f} kHz, phase margin {180+np.degrees(np.angle(g[i])):.1f} deg")
    for k in (19e6, 35e6):
        f = np.logspace(3.5, 6.5, 6001); g = gain(f, *v) * k / KVCO; i = np.argmin(np.abs(np.abs(g) - 1))
        print(f"  Kvco = {k/1e6:.0f} MHz/V: crossover {f[i]/1e3:.0f} kHz, phase margin {180+np.degrees(np.angle(g[i])):.1f} deg")
    print(f"  attenuation of the 1 MHz reference by the filter poles beyond the loop: {-20*np.log10(abs(gain(1e6, *v))):.1f} dB open-loop gain at 1 MHz")
