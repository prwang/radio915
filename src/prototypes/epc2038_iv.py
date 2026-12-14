"""EPC2038 static I-V surface built ONLY from the datasheet's typical curves (data/epc2038_datasheet_curves.json).

    I_D(V_GS, V_DS) = I_sat(V_GS) * h(V_DS / V_k(V_GS)),   h(x) = x / (1 + x^n)^(1/n),   V_k = I_sat * R0

  R0(V_GS)    low-voltage resistance, fitted to Figure 4 as  R_a + 1 / (beta * (V_GS - V_T))
  I_sat(V_GS) chosen so that the surface reproduces the transfer curve of Figure 2 at V_DS = 3 V
  n           knee sharpness, fitted to the three output curves of Figure 1 (25 C)

Two surfaces are built, 25 C and 125 C; other junction temperatures are interpolated linearly.
The 125 C surface uses the 25 C knee sharpness (there is no 125 C output plot).
Above the transfer data (3.8 V at 25 C, 4.8 V at 125 C) the transfer curve is continued with its last slope.
Running the file prints the fit and its error against Figures 1 and 3, which were not all used in the fit.
"""
import json
import os
import numpy as np
from scipy.optimize import brentq, least_squares

HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(HERE, "data", "epc2038_datasheet_curves.json")))
VG = np.linspace(1.6, 6.0, 221)                      # gate grid of the tables


def h(x, n):
    return x / (1.0 + x ** n) ** (1.0 / n)


def _clean(xs, ys):
    p = [(x, y) for x, y in zip(xs, ys) if y is not None]
    return np.array([a for a, _ in p]), np.array([b for _, b in p])


def _r0_fit(key):
    v, r = _clean(D["fig4_ron_id0A05"]["vgs_V"], D["fig4_ron_id0A05"][key])
    m = v >= 3.2                                       # below 3.2 V the 0.05 A chord is not the low-voltage slope
    fit = least_squares(lambda p: p[0] + 1.0 / (p[1] * (v[m] - p[2])) - r[m], [1.5, 0.7, 2.6])
    return fit.x, float(np.sqrt(np.mean(fit.fun ** 2)))


def _transfer(key):
    v, i = _clean(D["fig2_transfer_vds3V"]["vgs_V"], D["fig2_transfer_vds3V"][key])
    slope = (i[-1] - i[-4]) / (v[-1] - v[-4])
    def f(vg):
        vg = np.asarray(vg, float)
        return np.where(vg <= v[-1], np.interp(vg, v, i, left=0.0), i[-1] + slope * (vg - v[-1]))
    return f, slope, v[-1]


def _tables(tkey, rkey, n):
    (ra, beta, vt), _ = _r0_fit(rkey)
    tr, _, _ = _transfer(tkey)
    isat, vk = np.zeros_like(VG), np.zeros_like(VG)
    for j, vg in enumerate(VG):
        it = float(tr(vg))
        if it <= 0:
            isat[j], vk[j] = 0.0, 0.2
            continue
        if vg >= 3.0:
            r0 = ra + 1.0 / (beta * (vg - vt))
            # I_sat such that I_sat * h(3 / (I_sat * r0)) equals the transfer current
            g = lambda s: s * h(3.0 / (s * r0), n) - it
            hi = it * 1.0001
            while g(hi) < 0 and hi < 50:
                hi *= 1.5
            isat[j] = brentq(g, it * 0.999, hi) if g(hi) > 0 else 3.0 / r0
            vk[j] = isat[j] * r0
        else:
            vk[j] = -1.0                               # filled below
            isat[j] = it
    j3 = int(np.argmax(VG >= 3.0))
    slope = (vk[j3 + 10] - vk[j3]) / (VG[j3 + 10] - VG[j3])
    for j in range(j3):                                # below 3 V: knee voltage continued linearly, floor 0.2 V
        vk[j] = max(0.2, vk[j3] - slope * (VG[j3] - VG[j]))
        it = float(tr(VG[j]))
        isat[j] = it / h(3.0 / vk[j], n) if it > 0 else 0.0
    return isat, vk


def _fit_n():
    f1 = D["fig1_output_25C"]
    def err(p):
        isat, vk = _tables("id_A_25C", "ron_ohm_25C", p[0])
        e = []
        for vg, key in ((3.0, "id_A_vgs3V"), (4.0, "id_A_vgs4V"), (5.0, "id_A_vgs5V")):
            v, i = _clean(f1["vds_V"], f1[key])
            s, k = np.interp(vg, VG, isat), np.interp(vg, VG, vk)
            e += list(s * h(v / k, p[0]) - i)
        return np.array(e)
    fit = least_squares(err, [1.5], bounds=([1.0], [4.0]))
    return float(fit.x[0]), float(np.sqrt(np.mean(fit.fun ** 2))), float(np.max(np.abs(fit.fun)))


N_KNEE, FIT_RMS, FIT_MAX = _fit_n()
_T25 = _tables("id_A_25C", "ron_ohm_25C", N_KNEE)
_T125 = _tables("id_A_125C", "ron_ohm_125C", N_KNEE)


def _surface(tab, vgs, vds):
    s, k = np.interp(vgs, VG, tab[0], left=0.0), np.interp(vgs, VG, tab[1], left=0.2)
    return s * h(np.maximum(vds, 0.0) / k, N_KNEE)


def i_d(vgs, vds, tj=25.0, ron_scale=1.0, gm_scale=1.0):
    """Drain current in A. Reverse conduction (vds < 0) is mirrored with the gate-drain voltage as the control.

    ron_scale stretches the voltage axis (a part with a higher on-resistance, same saturation current);
    gm_scale scales the current (a part with less current at every gate voltage). Both are 1 for the typical part.
    """
    vgs, vds = np.asarray(vgs, float), np.asarray(vds, float) / ron_scale
    w = np.clip((tj - 25.0) / 100.0, -0.25, 1.25)
    fwd = lambda a, b: (1 - w) * _surface(_T25, a, b) + w * _surface(_T125, a, b)
    return gm_scale * np.where(vds >= 0, fwd(vgs, vds), -fwd(vgs - vds * ron_scale, -vds))


def c_oss_average(v_swing):
    """Charge-equivalent output capacitance over 0..v_swing, from Figure 5a, in pF."""
    v, c = np.array(D["fig5a_capacitance"]["vds_V"]), np.array(D["fig5a_capacitance"]["coss_pF"])
    x = np.linspace(0, v_swing, 400)
    return float(np.trapezoid(np.interp(x, v, c), x) / v_swing)


if __name__ == "__main__":
    print("EPC2038 I-V surface from the datasheet's typical curves (" + D["source"].split(",")[1].strip() + ")")
    for key, name in (("ron_ohm_25C", "25 C"), ("ron_ohm_125C", "125 C")):
        (ra, beta, vt), rms = _r0_fit(key)
        print(f"  R0(V_GS) at {name}: {ra:.2f} ohm + 1 / ({beta:.3f} S/V x (V_GS - {vt:.2f} V)); rms error {rms*1e3:.0f} mohm against Figure 4")
    for key, name in (("id_A_25C", "25 C"), ("id_A_125C", "125 C")):
        tr, slope, vlast = _transfer(key)
        von = 3.0 - float(tr(3.0)) / ((float(tr(3.6)) - float(tr(3.0))) / 0.6)
        print(f"  Transfer at {name} (Figure 2, V_DS = 3 V): {float(tr(3.0)):.3f} A at 3.0 V, {float(tr(3.5)):.3f} A at 3.5 V; "
              f"slope {(float(tr(3.6)) - float(tr(3.0))) / 0.6:.3f} A/V between 3.0 and 3.6 V; straight-line onset {von:.2f} V; "
              f"2 mA at {float(np.interp(0.002, [float(tr(x)) for x in np.arange(2.0, 2.6, 0.01)], np.arange(2.0, 2.6, 0.01))):.2f} V")
    print(f"  Knee sharpness n = {N_KNEE:.2f}: rms error {FIT_RMS*1e3:.1f} mA, largest {FIT_MAX*1e3:.1f} mA against the 47 points of Figure 1")
    print("  Check against Figure 3 (not used in the fit): on-resistance V_DS / I_D at a fixed drain current, 25 C")
    f3 = D["fig3_ron_25C"]
    for key, idc in (("ron_ohm_id0A10", 0.10), ("ron_ohm_id0A20", 0.20)):
        v, r = _clean(f3["vgs_V"], f3[key])
        mod = []
        for vg in v:
            try:
                mod.append(brentq(lambda x: float(i_d(vg, x)) - idc, 1e-4, 6.0) / idc)
            except ValueError:
                mod.append(np.nan)
        mod = np.array(mod)
        ok = ~np.isnan(mod)
        print(f"     I_D = {idc:.2f} A: " + ", ".join(f"{a:.1f} V {b:.2f}/{c:.2f}" for a, b, c in zip(v[ok][::2], mod[ok][::2], r[ok][::2]))
              + f" ohm (model/datasheet); rms {np.sqrt(np.mean((mod[ok] - r[ok]) ** 2)):.2f} ohm")
    print("  Saturation current and knee voltage of the surface, 25 C / 125 C:")
    for vg in (2.5, 3.0, 3.5, 4.0, 4.5, 5.0):
        print(f"     V_GS {vg:.1f} V: I_sat {np.interp(vg, VG, _T25[0]):.3f} / {np.interp(vg, VG, _T125[0]):.3f} A, "
              f"V_k {np.interp(vg, VG, _T25[1]):.2f} / {np.interp(vg, VG, _T125[1]):.2f} V")
    print(f"  Output capacitance (Figure 5a): {D['fig5a_capacitance']['coss_pF'][0]:.2f} pF at 0.5 V, "
          f"{np.interp(16, D['fig5a_capacitance']['vds_V'], D['fig5a_capacitance']['coss_pF']):.2f} pF at 16 V; "
          f"charge average over 0-15 V {c_oss_average(15.0):.2f} pF, over 0-16.6 V {c_oss_average(16.6):.2f} pF")
    q, v = np.array(D["fig6_gate_charge_vds50V_id0A05"]["qg_pC"]), np.array(D["fig6_gate_charge_vds50V_id0A05"]["vgs_V"])
    print(f"  Gate capacitance (Figure 6 slopes): {(q[5] - q[1]) / (v[5] - v[1]):.2f} pF below the plateau, "
          f"{(q[-1] - q[8]) / (v[-1] - v[8]):.2f} pF above it")
