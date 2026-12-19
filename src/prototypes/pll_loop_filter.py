"""ADF4106 counters, 3rd-order passive loop filter and charge-pump current per channel (PRD 01 section 2, task 01-SIM-3,
criterion 01-1: phase margin 45-55 deg and crossover 75-130 kHz at every LO frequency).

The PLL makes the LO of the digital IF modulator (PRD 03): 15 MHz below the carrier for channels 903-920 MHz (LO 888-905 MHz),
15 MHz above it for 921-927 MHz (LO 936-942 MHz).
Counters: f_PFD = f_ref / R;  N = P*B + A (dual-modulus prescaler P/P+1).
Open loop: G(s) = Icp * Kvco * Z(s) / (N * s),  Z(s) = (1 + s R2 C2) / (s (A2 s^2 + A1 s + A0)),
A0 = C1+C2+C3, A1 = C2 R2 (C1+C3) + C3 R3 (C1+C2), A2 = C1 C2 C3 R2 R3.
Kvco: per LO frequency from results/vco_tank.json (vco_tank.py), the envelope of the cases of criterion 02-1: the varactor
over its capacitance tolerance (41 steps) and the typical varactor with L1 +-2 % or the tank parasitic +-0.1 pF. The crossover
rises with Icp * Kvco, so the two ends of the envelope bound every case inside it.
Charge pump: ADF4106 data sheet Rev. F, Table 9 (page 15): with R_SET = 5.1 kohm (I_CP max = 25.5 V / R_SET = 5 mA, page 7)
Current Setting 1, bits CPI3-CPI1 (DB17-DB15 of the function latch), gives 0.625 mA x (code + 1), code 0-7. Fastlock is off
(F4 = 0) and CP gain = 0, so Current Setting 1 is the current in use (Table 8, page 14).
Design: the filter is the exact solution for crossover 100 kHz, phase margin 50 deg with its phase peak at the crossover (C3 33 pF;
R3 from the R3 C3 = 0.25 T1 pole), for a loop-gain product Icp * Kvco = PROD at N = 900. For each LO frequency the program
chooses the code that centres that frequency's crossover range (equal ratio to 75 and to 130 kHz); the firmware sets it (PRD 07).
PROD: bounded local search (Brent) between 1/1.15 and 1.15 times the start point, 5 mA times the geometric centre of the Kvco
envelope at 888 MHz (the LO frequency with the lowest Kvco), for the largest smallest margin to the 75-130 kHz window over all
LO frequencies, on the exact filter. Then C1, C2, R2 are fixed at E24 values one at a time, the one nearest a standard value
first, the others solved again each time; the codes are chosen again for the rounded filter.
Also printed: the Kvco range at each LO frequency for which the loop meets 01-1 with its code (criterion 02-2).
Writes results/pll_loop_filter.json (filter, and N, B, A and the charge-pump code per channel for PRD 07).
Ends with RESULT: PASS or RESULT: FAIL (exit code 2).
"""
import json
import sys
import numpy as np
from scipy.optimize import least_squares, minimize_scalar, brentq

F_REF, R_CNT, P = 26e6, 26, 8
IF, SPLIT = 15, 920                              # MHz; last channel with the LO below the carrier
CHANNELS = list(range(903, 928))
LO = [c - IF for c in range(903, SPLIT + 1)] + [c + IF for c in range(SPLIT + 1, 928)]
VCO = json.load(open("results/vco_tank.json"))
assert VCO["lo_mhz"] == LO
K_LO = np.minimum(np.array(VCO["kvco_min"]), np.array(VCO["kvco_lc_min"]))
K_HI = np.maximum(np.array(VCO["kvco_max"]), np.array(VCO["kvco_lc_max"]))
ICP_STEP, CODES = 0.625e-3, np.arange(8)         # A; Current Setting 1 = 0.625 mA x (code + 1) at R_SET 5.1 kohm
FC, PM, N0 = 100e3, 50.0, 900                    # design crossover, phase margin, N
FC_LO, FC_HI, PM_LO, PM_HI = 75e3, 130e3, 45.0, 55.0     # criterion 01-1
C3 = 33e-12
CP_ACC = 0.06                                    # charge-pump current: 2.5 % absolute, 1.5 % over VCP, 2 % over temperature (page 3)
E24 = np.array([1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1])
FGRID = np.logspace(4, 6, 8001)
PARTS = ("C1", "C2", "R2")


def e24(x):
    d = 10 ** np.floor(np.log10(x))
    return E24[np.argmin(np.abs(E24 - x / d))] * d


def gain(f, flt, prod, n):
    """Open-loop gain for Icp * Kvco = prod [A Hz/V] (broadcasts over f and prod)."""
    c1, c2, r2, r3 = flt
    s = 2j * np.pi * f
    a0, a1, a2 = c1 + c2 + C3, c2 * r2 * (c1 + C3) + C3 * r3 * (c1 + c2), c1 * c2 * C3 * r2 * r3
    return prod * (1 + s * r2 * c2) / (s * (a2 * s * s + a1 * s + a0)) / (n * s)


def crossover(flt, prod, n):
    """Crossover frequency and phase margin for an array of products."""
    prod = np.atleast_1d(prod)
    g = gain(FGRID[None, :], flt, prod[:, None], n)
    i = np.argmax(np.abs(g) < 1, axis=1)                     # first frequency below unity gain (|G| falls monotonically here)
    f1, f2, g1, g2 = FGRID[i - 1], FGRID[i], np.abs(g[np.arange(len(i)), i - 1]), np.abs(g[np.arange(len(i)), i])
    fc = np.exp(np.log(f1) + np.log(g1) / (np.log(g1) - np.log(g2)) * (np.log(f2) - np.log(f1)))
    return fc, 180 + np.degrees(np.angle(gain(fc, flt, prod, n)))


def design(prod, fixed=None):
    """C1, C2, R2 for crossover FC, phase margin PM and the phase peak at FC; parts in 'fixed' are held (least squares then)."""
    fixed = fixed or {}
    phi, wc = np.radians(PM), 2 * np.pi * FC
    r3 = e24(0.25 * (1 / np.cos(phi) - np.tan(phi)) / (wc * 1.25) / C3)
    free = [k for k in PARTS if k not in fixed]

    def parts(x):
        v = dict(fixed, **dict(zip(free, np.exp(x))))
        return (v["C1"], v["C2"], v["R2"], r3)

    def res(x):
        flt = parts(x)
        g = gain(FC, flt, prod, N0)
        dph = np.angle(gain(FC * 1.01, flt, prod, N0)) - np.angle(gain(FC / 1.01, flt, prod, N0))
        return [np.log(abs(g)), np.radians(np.degrees(np.angle(g)) + 180 - PM), dph * 20]

    start = dict(C1=80e-12, C2=680e-12, R2=6e3)
    return parts(least_squares(res, np.log([start[k] for k in free])).x)


def rounded(prod):
    """C1, C2, R2 fixed at E24 values one at a time, nearest to a standard value first, the others solved again."""
    fixed, flt = {}, design(prod)
    while len(fixed) < len(PARTS):
        v = dict(zip(PARTS, flt[:3]))
        k = min((k for k in PARTS if k not in fixed), key=lambda k: abs(np.log(e24(v[k]) / v[k])))
        fixed[k] = e24(v[k])
        flt = design(prod, fixed)
    return flt


def codes_for(flt):
    """Per LO frequency: the code that centres the crossover range, its margin, the crossovers and phase margins at both Kvco ends."""
    out = []
    for lo, kmin, kmax in zip(LO, K_LO, K_HI):
        best = None
        for c in CODES:
            fc, pm = crossover(flt, ICP_STEP * (c + 1) * np.array([kmin, kmax]), lo)
            m = min(np.log(fc[0] / FC_LO), np.log(FC_HI / fc[1]))
            if best is None or m > best[0]:
                best = (m, int(c), fc, pm)
        out.append(best)
    return out


def worst(prod):
    return min(r[0] for r in codes_for(design(prod)))


def k_window(flt, icp, n):
    """Kvco range for which the crossover lies in 75-130 kHz at this current and N."""
    f = lambda k, target: np.log(crossover(flt, icp * k, n)[0][0] / target)
    return brentq(f, 1e6, 500e6, args=(FC_LO,)), brentq(f, 1e6, 500e6, args=(FC_HI,))


if __name__ == "__main__":
    print(f"f_PFD = {F_REF/R_CNT/1e6:.3f} MHz (R = {R_CNT}); prescaler P = {P}; LO {LO[0]}-{LO[SPLIT-903]} MHz and {LO[SPLIT-902]}-{LO[-1]} MHz")
    print(f"Kvco from vco_tank.py, envelope of the 02-1 cases (varactor tolerance; L1 +-2 %; parasitic +-0.1 pF): {K_LO.min()/1e6:.1f}-"
          f"{K_HI.max()/1e6:.1f} MHz/V; at one LO frequency up to {np.max(K_HI/K_LO):.2f} : 1")
    p0 = ICP_STEP * 8 * np.sqrt(K_LO[0] * K_HI[0])
    r = minimize_scalar(lambda lp: -worst(np.exp(lp)), bounds=(np.log(p0 / 1.15), np.log(p0 * 1.15)), method="bounded",
                        options=dict(xatol=1e-3))
    prod = float(np.exp(r.x))
    ex, flt = design(prod), rounded(prod)
    print(f"Design product Icp * Kvco = {prod*1e-3:.1f} mA MHz/V (start {p0*1e-3:.1f}, smallest margin on the exact filter {-r.fun*100:.1f} %): "
          f"exact solution for fc {FC/1e3:.0f} kHz, PM {PM:.0f} deg at N = {N0}: C1 {ex[0]*1e12:.1f} pF, C2 {ex[1]*1e12:.0f} pF, "
          f"R2 {ex[2]/1e3:.2f} kohm, R3 {ex[3]/1e3:.1f} kohm, C3 {C3*1e12:.0f} pF")
    fcn, pmn = crossover(flt, prod, N0)
    print(f"E24 values, one at a time: C1 {flt[0]*1e12:.0f} pF, R2 {flt[2]/1e3:.1f} kohm, C2 {flt[1]*1e12:.0f} pF, R3 {flt[3]/1e3:.1f} kohm, "
          f"C3 {C3*1e12:.0f} pF -> at the design product {fcn[0]/1e3:.1f} kHz, {pmn[0]:.1f} deg")
    tab = codes_for(flt)
    print("\nPer channel: counters, charge-pump code (CPI3-CPI1) and current, Kvco envelope, crossover and phase margin at its two ends,\n"
          "and the Kvco range for which the loop meets 01-1 with that code (criterion 02-2)")
    print("  channel  LO/N  B    A   code  Icp mA   Kvco MHz/V    crossover kHz   phase margin deg   01-1 met for Kvco MHz/V")
    ok, rows, fcs, pms = True, [], [], []
    for ch, lo, kmin, kmax, (m, c, fc, pm) in zip(CHANNELS, LO, K_LO, K_HI, tab):
        b, a = divmod(lo, P)
        icp = ICP_STEP * (c + 1)
        kw = k_window(flt, icp, lo)
        pw = crossover(flt, icp * np.array(kw), lo)[1]
        good = fc.min() >= FC_LO and fc.max() <= FC_HI and pm.min() >= PM_LO and pm.max() <= PM_HI and pw.min() >= PM_LO and pw.max() <= PM_HI
        ok &= bool(good)
        fcs += list(fc)
        pms += list(pm)
        rows.append(dict(channel_mhz=ch, lo_mhz=lo, n=lo, b=b, a=a, cpi=int(c), cpi_bits=f"{c:03b}", icp_ma=icp * 1e3,
                         kvco_mhz_per_v=[float(kmin / 1e6), float(kmax / 1e6)], fc_khz=[float(v / 1e3) for v in fc],
                         pm_deg=[float(v) for v in pm], kvco_01_1_mhz_per_v=[kw[0] / 1e6, kw[1] / 1e6]))
        print(f"  {ch}     {lo}  {b}  {a}   {c:03b}   {icp*1e3:5.3f}   {kmin/1e6:4.1f}-{kmax/1e6:4.1f}    {fc[0]/1e3:5.1f}-{fc[1]/1e3:5.1f}     "
              f"{pm.min():.1f}-{pm.max():.1f}          {kw[0]/1e6:4.1f}-{kw[1]/1e6:4.1f}{'' if good else '   OUTSIDE 01-1'}")
    fcs, pms = np.array(fcs), np.array(pms)
    used = sorted({r_["icp_ma"] for r_ in rows})
    print(f"All LO frequencies over the Kvco envelope: crossover {fcs.min()/1e3:.1f}-{fcs.max()/1e3:.1f} kHz (01-1: 75-130), "
          f"phase margin {pms.min():.1f}-{pms.max():.1f} deg (01-1: 45-55); currents used: " + ", ".join(f"{v:.3f} mA" for v in used))
    print(f"  smallest margin to the crossover window: {(fcs.min()/FC_LO-1)*100:.1f} % above 75 kHz, {(1-fcs.max()/FC_HI)*100:.1f} % below 130 kHz")

    print("\nInformation, not part of 01-1 as computed here:")
    f_lo = min(crossover(flt, ICP_STEP * (c + 1) * kmin * (1 - CP_ACC), lo)[0][0] for lo, kmin, (m, c, fc, pm) in zip(LO, K_LO, tab))
    f_hi = max(crossover(flt, ICP_STEP * (c + 1) * kmax * (1 + CP_ACC), lo)[0][0] for lo, kmax, (m, c, fc, pm) in zip(LO, K_HI, tab))
    print(f"  charge-pump current {CP_ACC*100:.0f} % low or high (data sheet typicals: 2.5 % absolute, 1.5 % over VCP, 2 % over temperature, "
          f"added): crossover {f_lo/1e3:.1f}-{f_hi/1e3:.1f} kHz at the Kvco envelope")
    pmax = max(ICP_STEP * (c + 1) * kmax / lo for lo, kmax, (m, c, fc, pm) in zip(LO, K_HI, tab))
    print(f"  open-loop gain at the 1 MHz reference, highest Icp Kvco / N: {20*np.log10(abs(gain(1e6, flt, pmax, 1))):.1f} dB")
    json.dump(dict(filter=dict(c1_pf=flt[0] * 1e12, c2_pf=flt[1] * 1e12, r2_kohm=flt[2] / 1e3, r3_kohm=flt[3] / 1e3, c3_pf=C3 * 1e12),
                   r_set_kohm=5.1, design_product_ma_mhz_per_v=prod * 1e-3, channels=rows),
              open("results/pll_loop_filter.json", "w"), indent=1)
    print(f"RESULT: {'PASS' if ok else 'FAIL'}")
    sys.exit(0 if ok else 2)
