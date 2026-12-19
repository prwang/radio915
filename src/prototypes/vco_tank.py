"""Colpitts (Clapp) VCO tank sizing (PRD 02 section 2).

f = 1 / (2 pi sqrt(L C_tot)),
C_tot = C1 C2 / (C1 + C2) + C_fix + C_par + C3 Cv / (C3 + Cv).
The VCO is the LO of the digital IF modulator: 15 MHz below the carrier for channels 903-920 MHz (LO 888-905 MHz) and 15 MHz
above it for 921-927 MHz (LO 936-942 MHz), PRD 01 and PRD 03. Solves the varactor coupling capacitor C3 and the fixed trim C_fix
so the tank reaches F_LO at Vtune = 0.4 V (Cv max) and F_HI at 3.8 V (Cv min), 10 MHz outside the LO band. The tuning window is set by the
charge-pump supply: VP is +5.0 V (an LDO from V_PA, PRD 06), and the charge pump
needs about 0.5 V of headroom; the 0.4-3.8 V window was sized for a 4.4 V supply and is kept.
Cv is the typical C-V table of the selected varactor (MACOM MAVR-001350-12790T); C_par is an estimate (task 02-EM-1).
L1 is a printed open loop on layer 1; the last part sizes it with the field solver of meander_inductor.py.
The second part of the output uses the whole C-V table to give the tuning voltage and the local Kvco at the LO frequencies,
and repeats it with the varactor at the ends of its capacitance tolerance and with its package inductance.
Writes results/vco_tank.json (window and Kvco range at the LO frequencies), read by pll_loop_filter.py.
"""
import json
import numpy as np
from scipy.optimize import fsolve

L, C1, C2 = 7.5e-9, 2.7e-12, 3.0e-12      # L1 is a printed loop on layer 1 (sized at the end of this program)
CV_MAX, CV_MIN = 11.8e-12, 2.66e-12      # MACOM MAVR-001350-12790T typical C_T at 0.4 V / 3.8 V, read from datasheet MAVR-0013xx Rev V11 p.2 (11.4 pF at 0.5 V, 9.3 at 1.0; 2.9 at 3.5, 2.5 at 4.0), linear interpolation
C_PAR = 0.8e-12                          # everything else across the tank: transistor input, pads and the stray capacitance of the printed loop L1 (estimate, task 02-EM-1)
W_L1 = 0.30e-3                           # trace width of the loop L1: start value; side and width are continuous variables in task 02-EM-1
IF, SPLIT = 15e6, 920e6                  # IF and the last channel with the LO below the carrier (PRD 03)
LO_FREQS = [c * 1e6 - IF for c in range(903, 921)] + [c * 1e6 + IF for c in range(921, 928)]   # 888-905 and 936-942 MHz
BAND = (min(LO_FREQS), max(LO_FREQS))
F_LO, F_HI, V_LO, V_HI = BAND[0] - 10e6, BAND[1] + 10e6, 0.4, 3.8
# Typical total capacitance of the MAVR-001350 at 1 MHz, datasheet MAVR-0013xx Rev V11 page 2: reverse voltage [V] -> C_T [pF]
CV_TABLE_V = np.array([0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0])
CV_TABLE_PF = np.array([11.4, 9.3, 7.6, 5.9, 4.5, 3.4, 2.9, 2.5, 2.2, 2.0])
CT_05V_MIN_PF, CT_05V_MAX_PF = 9.5, 13.5  # datasheet limits on C_T at 0.5 V (typical 11.4 pF)
LS_VAR = 0.6e-9                           # package series inductance, same datasheet


def cv_of_v(v, scale=1.0, ls=0.0, f=915e6):
    """Varactor capacitance at tuning voltage v: log-linear interpolation of the table, scaled for tolerance;
    with ls > 0 the series package inductance raises the effective capacitance, C / (1 - w^2 ls C)."""
    c = scale * 1e-12 * np.exp(np.interp(v, CV_TABLE_V, np.log(CV_TABLE_PF),
                                         left=np.log(CV_TABLE_PF[0]) + (v - 0.5) * (np.log(9.3 / 11.4) / 0.5)))
    return c / (1 - (2 * np.pi * f) ** 2 * ls * c) if ls else c


def f_res(cv, c3, c_fix, l=L, c_par=C_PAR):
    c = C1 * C2 / (C1 + C2) + c_fix + c_par + c3 * cv / (c3 + cv)
    return 1 / (2 * np.pi * np.sqrt(l * c))


if __name__ == "__main__":
    covers = lambda lo, hi: lo <= BAND[0] and hi >= BAND[1]
    print(f"LO frequencies: {LO_FREQS[0]/1e6:.0f}-{LO_FREQS[17]/1e6:.0f} MHz (channels 903-920 MHz) and {LO_FREQS[18]/1e6:.0f}-"
          f"{LO_FREQS[-1]/1e6:.0f} MHz (921-927 MHz); the window must cover {BAND[0]/1e6:.0f}-{BAND[1]/1e6:.0f} MHz")
    c3, c_fix = fsolve(lambda x: [f_res(CV_MAX, *x) - F_LO, f_res(CV_MIN, *x) - F_HI], [2e-12, 0.3e-12])
    print(f"L = {L*1e9:.1f} nH, C1/C2 = {C1*1e12:.1f}/{C2*1e12:.1f} pF (series {C1*C2/(C1+C2)*1e12:.2f} pF), C_par = {C_PAR*1e12:.1f} pF")
    C3S, CFS = 2.2e-12, 0.2e-12   # C3: the E24 value of the solved C3. C4 = C_fix: 0.2 pF, the value that leaves margin at both ends
    # with the package inductance over the varactor's capacitance tolerance (below), with a trim that can go both ways (0-0.5 pF)
    print(f"Solved for {F_LO/1e6:.0f}-{F_HI/1e6:.0f} MHz: C3 = {c3*1e12:.2f} pF, C_fix = {c_fix*1e12:.2f} pF  -> standard values "
          f"C3 = {C3S*1e12:.1f} pF, C_fix = {CFS*1e12:.1f} pF")
    for name, cc3, cf in (("solved", c3, c_fix), ("standard values", C3S, CFS)):
        lo, hi = f_res(CV_MAX, cc3, cf), f_res(CV_MIN, cc3, cf)
        print(f"  {name}: {lo/1e6:.0f} ... {hi/1e6:.0f} MHz over {V_LO}-{V_HI} V, average Kvco = {(hi-lo)/(V_HI-V_LO)/1e6:.1f} MHz/V")
    print("Sensitivity with the standard values, C-V table end points without package inductance (the C4 trim corrects a miss):")
    for dl, dc in ((-0.02, 0), (0.02, 0), (0, -0.1e-12), (0, 0.1e-12), (0.02, 0.1e-12), (-0.02, -0.1e-12)):
        lo, hi = f_res(CV_MAX, C3S, CFS, L * (1 + dl), C_PAR + dc), f_res(CV_MIN, C3S, CFS, L * (1 + dl), C_PAR + dc)
        print(f"  L {dl*100:+.0f} %, C_par {dc*1e12:+.1f} pF: {lo/1e6:.0f} ... {hi/1e6:.0f} MHz  "
              f"({'covers' if covers(lo, hi) else 'DOES NOT cover'} {BAND[0]/1e6:.0f}-{BAND[1]/1e6:.0f} MHz)")

    print("\nTuning at the LO frequencies from the full C-V table (standard values); local Kvco by central difference over +/-50 mV:")
    from scipy.optimize import brentq
    kv, vt, win = [], [], {}
    for label, scale, ls in (("typical C-V", 1.0, 0.0), ("typical C-V with 0.6 nH package inductance", 1.0, LS_VAR),
                             (f"C_T low  ({CT_05V_MIN_PF} pF at 0.5 V, curve scaled)", CT_05V_MIN_PF / 11.4, LS_VAR),
                             (f"C_T high ({CT_05V_MAX_PF} pF at 0.5 V, curve scaled)", CT_05V_MAX_PF / 11.4, LS_VAR)):
        fv = lambda v: f_res(cv_of_v(v, scale, ls), C3S, CFS)
        lo, hi = fv(V_LO), fv(V_HI)
        print(f"  {label}: {lo/1e6:.1f} ... {hi/1e6:.1f} MHz over {V_LO}-{V_HI} V; margin {(BAND[0]-lo)/1e6:+.1f} MHz below, "
              f"{(hi-BAND[1])/1e6:+.1f} MHz above ({'covers' if covers(lo, hi) else 'DOES NOT cover'} the LO band)")
        if ls:
            win[label] = (lo, hi)
        for f0 in (888e6, 905e6, 936e6, 942e6):
            if lo < f0 < hi:
                v0 = brentq(lambda v: fv(v) - f0, V_LO, V_HI)
                k = (fv(v0 + 0.05) - fv(v0 - 0.05)) / 0.1
                print(f"     {f0/1e6:.0f} MHz at {v0:.2f} V, Kvco {k/1e6:.1f} MHz/V")
                if ls:
                    kv.append(k)
                    vt.append(v0)
            else:
                print(f"     {f0/1e6:.0f} MHz is OUTSIDE the tuning window")
    ks = [((lambda fv: (fv(v + 0.05) - fv(v - 0.05)) / 0.1)(lambda v_: f_res(cv_of_v(v_, s_, LS_VAR), C3S, CFS)))
          for s_ in (1.0, CT_05V_MIN_PF / 11.4, CT_05V_MAX_PF / 11.4)
          for v in [brentq(lambda v_: f_res(cv_of_v(v_, s_, LS_VAR), C3S, CFS) - f0, V_LO, V_HI) for f0 in LO_FREQS
                    if f_res(cv_of_v(V_LO, s_, LS_VAR), C3S, CFS) < f0 < f_res(cv_of_v(V_HI, s_, LS_VAR), C3S, CFS)]]
    print(f"  over all {len(LO_FREQS)} LO frequencies, with package inductance and over the tolerance: Kvco {min(ks)/1e6:.1f}-"
          f"{max(ks)/1e6:.1f} MHz/V, tuning voltage {min(vt):.2f}-{max(vt):.2f} V")
    json.dump(dict(band_mhz=[BAND[0] / 1e6, BAND[1] / 1e6], kvco_min=min(ks), kvco_max=max(ks), vtune=[min(vt), max(vt)],
                   window_mhz={k: [a / 1e6, b / 1e6] for k, (a, b) in win.items()}, c3=C3S, c4=CFS),
              open("results/vco_tank.json", "w"), indent=1)

    import meander_inductor as mi
    lp = mi.solve_size(lambda a: (mi.loop_pts(a, W_L1), W_L1), L, 3 * W_L1 + 0.5e-3, 12e-3)
    print(f"\nTank inductor L1 as a printed open loop on layer 1 (field solution at 915 MHz, meander_inductor.py):")
    print(f"  trace {W_L1*1e3:.2f} mm, loop side {lp['p']*1e3:.2f} mm (centre line), outline {lp['x']*1e3:.2f} x {lp['y']*1e3:.2f} mm: L = {lp['L']*1e9:.2f} nH, "
          f"R = {lp['R']:.3f} ohm, Q = {lp['Q']:.0f} smooth, {lp['Q']/1.2:.0f} with the roughness factor 1.2")
    print(f"  stray capacitance to ground {lp['C']*1e12:.2f} pF; with one end of the loop at ground it loads the tank with a third of it, {lp['C']/3*1e12:.2f} pF, "
          f"which leaves {(C_PAR - lp['C']/3)*1e12:.2f} pF of C_par = {C_PAR*1e12:.1f} pF for the transistor input and the pads")
