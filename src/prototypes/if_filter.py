"""IF filter of the digital IF: 74LVC1G34 buffer -> Coilcraft 0805CS-222 + CS in series -> LP || CP across the MCA1-24LH+ IF port (study 00_system/slim_front_end_study.md, section 3.10).

The series inductor is the Coilcraft 0805CS-222 (2.2 uH, owner's stock check 18 December 2026). Its data sheet (0805CS table, part
0805CS-222X_RC/_LC): 2200 nH at 25 MHz, Q at least 16 at 25 MHz, self-resonance 105 MHz typical, DC resistance 4.0 ohm maximum, 140 mA.
Model: loss resistance from the minimum Q (2 pi 25 MHz L / 16 = 21.6 ohm, taken constant over 5-40 MHz) in series with L, and the
capacitance that puts the self-resonance at 105 MHz across both. The shunt inductor's part is not chosen: Q 20 at 15 MHz (start value).
Buffer, 74LVC1G34 at VCC 3.0 V (Nexperia data sheet Rev. 7, Table 7): VOH 2.62 V typical, 2.3 V minimum at -24 mA; VOL 0.33 V typical,
0.55 V maximum at 24 mA; its output resistance is the mean of the high and low side. Its 15 MHz fundamental: the stored patterns at
amplitude 1.0 held one bit at 78 Mbit/s, 3.0 V x 1/2 x sinc(15/78).
Mixer IF port: 50 ohm.
No series resistor: the buffer (14.8 ohm) and the inductor's loss (21.6 ohm) already exceed the source that would draw the 24 mA at which
the buffer's output levels are specified, into the 50 ohm port.
Variables: CS, LP, CP; start point: CS resonating 2.2 uH at 15 MHz, LP 100 nH and CP 1100 pF (the second-order Butterworth shunt arm,
4 MHz wide, 50 ohm, rounded); bounds x/4 to x4.
Objective: the magnitude response, normalised at 15 MHz, equal to the 4 MHz wide second-order Butterworth band-pass from 6 to 30 MHz.
Local least squares with the exact Jacobian (JAX). Then the parts are rounded one at a time (capacitors E24, inductor E12) and the
others fitted again.
Output: results/if_filter.json, read by digital_if_table.py, diode_ring.py and digital_if_final.py.
"""
import json
import math
import numpy as np
import jax
import jax.numpy as jnp
from scipy.optimize import least_squares

jax.config.update("jax_enable_x64", True)

F_IF, BW, K, V_BUF, AMP, I_BUF, R_LOAD = 15e6, 4e6, 78, 3.0, 1.0, 24e-3, 50.0
VOH_TYP, VOH_MIN, VOL_TYP, VOL_MAX = 2.62, 2.3, 0.33, 0.55
R_BUF = ((V_BUF - VOH_TYP) + VOL_TYP) / 2 / I_BUF
R_BUF_MAX = ((V_BUF - VOH_MIN) + VOL_MAX) / 2 / I_BUF
E_BUF = AMP * V_BUF / 2 * float(np.sinc(F_IF / 1e6 / K))
LS, Q_LS, F_Q_LS, SRF_LS, DCR_LS, I_LS = 2.2e-6, 16.0, 25e6, 105e6, 4.0, 0.140
R_LS = 2 * math.pi * F_Q_LS * LS / Q_LS
C_LS = 1 / ((2 * math.pi * SRF_LS) ** 2 * LS)
Q_LP = 20.0
E24 = np.array([1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1])
E12 = E24[::2]
START = np.array([1 / ((2 * math.pi * F_IF) ** 2 * LS), 100e-9, 1100e-12])
NAMES = ("CS", "LP", "CP")


def arms(f, cs, lp, cp, r_buf=R_BUF, xp=jnp):
    """Series arm from the buffer's source (buffer included) and the shunt arm without the load; f in Hz."""
    w = 2 * math.pi * f
    zl = R_LS + 1j * w * LS
    zs = r_buf + zl / (1 + 1j * w * C_LS * zl) + 1 / (1j * w * cs)
    zlp = 2 * math.pi * F_IF * lp / Q_LP + 1j * w * lp
    zp = zlp / (1 + 1j * w * cp * zlp)
    return zs, zp


def transfer(f, p, r_buf=R_BUF, xp=jnp):
    """Voltage at the 50 ohm mixer port per volt of buffer fundamental, and the buffer's current per volt."""
    zs, zp = arms(f, *p, r_buf=r_buf, xp=xp)
    zpl = zp * R_LOAD / (zp + R_LOAD)
    return zpl / (zs + zpl), 1 / (zs + zpl)


FR = np.linspace(6e6, 30e6, 97)
X = (FR / F_IF - F_IF / FR) * F_IF / BW
TARGET = -10 * np.log10(1 + X ** 4)


def resid(x, fixed):
    p = jnp.where(fixed[0], fixed[1], jnp.array(START) * jnp.exp(x))
    h, _ = transfer(FR, p)
    h0, _ = transfer(jnp.array([F_IF]), p)
    return 20 * jnp.log10(jnp.abs(h) / jnp.abs(h0[0])) - TARGET


_res, _jac = jax.jit(resid), jax.jit(jax.jacfwd(resid))


def values(x, fixed):
    return np.where(fixed[0], fixed[1], START * np.exp(x))


def fit(x, fixed):
    lo, hi = np.full(3, -math.log(4)), np.full(3, math.log(4))
    free = ~fixed[0]
    def r(z):
        y = x.copy(); y[free] = z
        return np.asarray(_res(jnp.array(y), (jnp.array(fixed[0]), jnp.array(fixed[1]))))
    def j(z):
        y = x.copy(); y[free] = z
        return np.asarray(_jac(jnp.array(y), (jnp.array(fixed[0]), jnp.array(fixed[1]))))[:, free]
    s = least_squares(r, np.clip(x[free], lo[free] + 1e-9, hi[free] - 1e-9), jac=j, bounds=(lo[free], hi[free]), x_scale="jac")
    x = x.copy(); x[free] = s.x
    return x, s


def nearest(v, series):
    d = 10 ** math.floor(math.log10(v))
    return series[np.argmin(np.abs(series - v / d))] * d


def report(name, p):
    h, i = transfer(FR, jnp.array(p))
    h0, i0 = transfer(jnp.array([F_IF]), jnp.array(p))
    g = 20 * np.log10(np.abs(np.asarray(h)) / abs(complex(h0[0])))
    fine = np.linspace(5e6, 40e6, 3501)
    hf = 20 * np.log10(np.abs(np.asarray(transfer(fine, jnp.array(p))[0])))
    band = fine[hf > hf.max() - 3]
    print(f"{name}: CS {p[0]*1e12:.1f} pF, LP {p[1]*1e9:.1f} nH, CP {p[2]*1e12:.0f} pF; shape error "
          f"{np.sqrt(np.mean((g - TARGET)**2)):.2f} dB rms; buffer {E_BUF*abs(complex(i0[0]))*1e3:.1f} mA peak; -3 dB {band[0]/1e6:.1f} to "
          f"{band[-1]/1e6:.1f} MHz; at the mixer {E_BUF*abs(complex(h0[0])):.3f} V peak ({20*np.log10(abs(complex(h0[0]))):.2f} dB)")


if __name__ == "__main__":
    print(f"0805CS-222: {LS*1e6:.1f} uH, loss resistance {R_LS:.1f} ohm (Q 16 at 25 MHz), {C_LS*1e12:.2f} pF across (self-resonance "
          f"105 MHz); 74LVC1G34: {R_BUF:.1f} ohm typical, {R_BUF_MAX:.1f} ohm at the data-sheet limits; fundamental {E_BUF:.3f} V")
    fixed = (np.zeros(3, bool), START.copy())
    x = np.zeros(3)
    x, s = fit(x, fixed)
    report(f"continuous ({s.nfev} calls)", values(x, fixed))
    for k, series in ((0, E24), (2, E24), (1, E12)):
        fixed[0][k], fixed[1][k] = True, nearest(values(x, fixed)[k], series)
        if not fixed[0].all():
            x, s = fit(x, fixed)
        report(f"{NAMES[k]} rounded", values(x, fixed))
    p = values(x, fixed)
    h0, i0 = transfer(np.array([F_IF]), p, xp=np)
    i_ls = E_BUF * abs(i0[0])
    print(f"buffer {E_BUF*abs(i0[0])*1e3:.1f} mA peak at its typical output resistance, "
          f"{E_BUF*abs(transfer(np.array([F_IF]), p, r_buf=R_BUF_MAX, xp=np)[1][0])*1e3:.1f} mA at its data-sheet limits (characterised at 24 mA, limit +/-50 mA)")
    print(f"0805CS-222 current {i_ls*1e3:.1f} mA peak, {i_ls/math.sqrt(2)*1e3:.1f} mA rms (rated 140 mA); "
          f"loss in it {i_ls**2/2*R_LS*1e3:.2f} mW")
    json.dump(dict(LS=LS, R_LS=R_LS, C_LS=C_LS, CS=p[0], LP=p[1], CP=p[2], Q_LP=Q_LP, R_BUF=R_BUF, R_BUF_MAX=R_BUF_MAX,
                   E_BUF=E_BUF, I_BUF=E_BUF * abs(i0[0]), F_IF=F_IF, R_LOAD=R_LOAD), open("results/if_filter.json", "w"), indent=1)
