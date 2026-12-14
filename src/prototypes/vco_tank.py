"""Colpitts (Clapp) VCO tank sizing (PRD 02 section 2).

f = 1 / (2 pi sqrt(L C_tot)),
C_tot = C1 C2 / (C1 + C2) + C_fix + C_par + C3 Cv / (C3 + Cv).
Solves the varactor coupling capacitor C3 and the fixed trim C_fix so the tank covers
F_LO at Vtune = 0.4 V (Cv max) and F_HI at 3.8 V (Cv min). The tuning window is set by the
charge-pump supply: VP is +5.0 V (an LDO from V_PA, PRD 06), and the charge pump
needs about 0.5 V of headroom; the 0.4-3.8 V window was sized for a 4.4 V supply and is kept.
Cv is the typical C-V table of the selected varactor (MACOM MAVR-001350-12790T); C_par is an estimate (task 02-EM-1).
L1 is a printed open loop on layer 1; the last part sizes it with the field solver of meander_inductor.py.
The second part of the output uses the whole C-V table to give the tuning voltage and the local Kvco in the band,
and repeats it with the varactor at the ends of its capacitance tolerance and with its package inductance.
"""
import numpy as np
from scipy.optimize import fsolve

L, C1, C2 = 7.5e-9, 2.7e-12, 3.0e-12      # L1 is a printed loop on layer 1 (sized at the end of this program)
CV_MAX, CV_MIN = 11.8e-12, 2.66e-12      # MACOM MAVR-001350-12790T typical C_T at 0.4 V / 3.8 V, read from datasheet MAVR-0013xx Rev V11 p.2 (11.4 pF at 0.5 V, 9.3 at 1.0; 2.9 at 3.5, 2.5 at 4.0), linear interpolation
C_PAR = 0.8e-12                          # everything else across the tank: transistor input, pads and the stray capacitance of the printed loop L1 (estimate, task 02-EM-1)
W_L1 = 0.30e-3                           # trace width of the loop L1: start value; side and width are continuous variables in task 02-EM-1
F_LO, F_HI, V_LO, V_HI = 885e6, 945e6, 0.4, 3.8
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
    c3, c_fix = fsolve(lambda x: [f_res(CV_MAX, *x) - F_LO, f_res(CV_MIN, *x) - F_HI], [2e-12, 0.3e-12])
    print(f"L = {L*1e9:.1f} nH, C1/C2 = {C1*1e12:.1f}/{C2*1e12:.1f} pF (series {C1*C2/(C1+C2)*1e12:.2f} pF), C_par = {C_PAR*1e12:.1f} pF")
    C3S, CFS = 2.2e-12, 0.2e-12   # E24 values chosen so that 902-928 MHz stays >= 14 MHz inside the window over the varactor's
    # capacitance tolerance with its package inductance, with a nominal 0.2 pF trim that can go both ways (0-0.5 pF)
    print(f"Solved: C3 = {c3*1e12:.2f} pF, C_fix = {c_fix*1e12:.2f} pF  -> standard values C3 = {C3S*1e12:.1f} pF, C_fix = {CFS*1e12:.1f} pF")
    for name, cc3, cf in (("solved", c3, c_fix), ("standard values", C3S, CFS)):
        lo, hi = f_res(CV_MAX, cc3, cf), f_res(CV_MIN, cc3, cf)
        print(f"  {name}: {lo/1e6:.0f} ... {hi/1e6:.0f} MHz over {V_LO}-{V_HI} V, average Kvco = {(hi-lo)/(V_HI-V_LO)/1e6:.1f} MHz/V")
    print("Sensitivity with the standard values (band must stay inside the tuning window):")
    for dl, dc in ((-0.02, 0), (0.02, 0), (0, -0.1e-12), (0, 0.1e-12), (0.02, 0.1e-12), (-0.02, -0.1e-12)):
        lo, hi = f_res(CV_MAX, C3S, CFS, L * (1 + dl), C_PAR + dc), f_res(CV_MIN, C3S, CFS, L * (1 + dl), C_PAR + dc)
        print(f"  L {dl*100:+.0f} %, C_par {dc*1e12:+.1f} pF: {lo/1e6:.0f} ... {hi/1e6:.0f} MHz  "
              f"({'covers' if lo <= 902e6 and hi >= 928e6 else 'DOES NOT cover'} 902-928 MHz)")

    print("\nIn-band tuning from the full C-V table (standard values); local Kvco by central difference over +/-50 mV:")
    from scipy.optimize import brentq
    for label, scale, ls in (("typical C-V", 1.0, 0.0), ("typical C-V with 0.6 nH package inductance", 1.0, LS_VAR),
                             (f"C_T low  ({CT_05V_MIN_PF} pF at 0.5 V, curve scaled)", CT_05V_MIN_PF / 11.4, LS_VAR),
                             (f"C_T high ({CT_05V_MAX_PF} pF at 0.5 V, curve scaled)", CT_05V_MAX_PF / 11.4, LS_VAR)):
        fv = lambda v: f_res(cv_of_v(v, scale, ls), C3S, CFS)
        print(f"  {label}: {fv(V_LO)/1e6:.0f} ... {fv(V_HI)/1e6:.0f} MHz over {V_LO}-{V_HI} V")
        for f0 in (902e6, 915e6, 928e6):
            if fv(V_LO) < f0 < fv(V_HI):
                v0 = brentq(lambda v: fv(v) - f0, V_LO, V_HI)
                k = (fv(v0 + 0.05) - fv(v0 - 0.05)) / 0.1
                print(f"     {f0/1e6:.0f} MHz at {v0:.2f} V, Kvco {k/1e6:.1f} MHz/V")
            else:
                print(f"     {f0/1e6:.0f} MHz is OUTSIDE the tuning window")

    import meander_inductor as mi
    lp = mi.solve_size(lambda a: (mi.loop_pts(a, W_L1), W_L1), L, 3 * W_L1 + 0.5e-3, 12e-3)
    print(f"\nTank inductor L1 as a printed open loop on layer 1 (field solution at 915 MHz, meander_inductor.py):")
    print(f"  trace {W_L1*1e3:.2f} mm, loop side {lp['p']*1e3:.2f} mm (centre line), outline {lp['x']*1e3:.2f} x {lp['y']*1e3:.2f} mm: L = {lp['L']*1e9:.2f} nH, "
          f"R = {lp['R']:.3f} ohm, Q = {lp['Q']:.0f} smooth, {lp['Q']/1.2:.0f} with the roughness factor 1.2")
    print(f"  stray capacitance to ground {lp['C']*1e12:.2f} pF; with one end of the loop at ground it loads the tank with a third of it, {lp['C']/3*1e12:.2f} pF, "
          f"which leaves {(C_PAR - lp['C']/3)*1e12:.2f} pF of C_par = {C_PAR*1e12:.1f} pF for the transistor input and the pads")
