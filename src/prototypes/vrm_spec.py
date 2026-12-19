"""VRM design values for the TI TPS63070 buck-boost that feeds the final (PRD 06 section 2).

Mode: power save (PS/SYNC high): the converter runs in bursts below about 650 mA of inductor current, which covers the final's load at every
cell voltage; its ripple, the bursts and what they do to the carrier are computed by vpa_pfm.py (read here from results/vpa_pfm.json).
Datasheet facts used (TPS63070, SLVSC58B): V_FB = 0.8 V, accuracy -1 / +3 % in power save (V_IN >= 3 V), output typically 1 % above the
set-point in power save; output range 2.5-9 V, VOUT pin absolute maximum 12 V; soft start 850 us in boost mode after a 70 us delay; start-up
needs VIN >= 3.0 V while VOUT < 3.0 V; power good at 96 % rising; on-resistances at VIN = 5 V: buck high side 50 mohm, boost low side
80 mohm, boost high side 40 mohm; 1.5 uH inductor (XFL4020-152ME: 14.4 mohm); output capacitance 15-470 uF. No numeric efficiency is given
for this operating point: only curves (Figure 13, power save at V_OUT = 9 V, read in efficiency_budget.py).
"""
import numpy as np
import efficiency_budget as eb
import json
from epc2038_sizing import (V_PA_NOM, V_PA_SIZING, V_PA_MIN, V_PA_MAX, V_FB, FB_TOL_LO, FB_TOL_HI, DIV_TOL, R_TOL, R1, R2,
                            RON_TYP, RON_MAX, VDS_MAX, V_VRM_MAX, R_L, LOSS_DB, point)

V_CEILING = V_VRM_MAX                       # the TPS63070 output range ends at 9 V; the EPC2038 is rated 100 V
R_BUCK_HS, R_BOOST_LS, R_BOOST_HS, R_DCR = 0.050, 0.080, 0.040, 0.0144
I_LOAD = point(V_PA_MAX, RON_TYP, R_L)["i_dc"]
PFM = json.load(open("results/vpa_pfm.json"))
I_LB = PFM["i_lb_a"]                         # A, inductor current inside a burst (vpa_pfm.py, from SLVSC58B Figures 32 and 34)


def conduction_loss(v_in, v_out, i_out, eta=0.9):
    """Boost region of the buck-boost in bursts: buck high side on, boost leg switching; the inductor carries I_LB for the fraction
    i_l / I_LB of the time, so its mean square is I_LB x i_l."""
    i_l = i_out * v_out / (v_in * eta)
    d = 1 - v_in / v_out
    return i_l, I_LB * i_l * (R_BUCK_HS + R_DCR + d * R_BOOST_LS + (1 - d) * R_BOOST_HS)


if __name__ == "__main__":
    print(f"Feedback divider R1 = {R1/1e3:.0f} k, R2 = {R2/1e3:.1f} k, {R_TOL*100:.1f} % -> V_PA = {V_FB*(1+R1/R2):.3f} V "
          f"(divider current {V_FB/R2*1e6:.1f} uA)")
    print(f"Window, power save: reference -{FB_TOL_LO*100:.0f} / +{FB_TOL_HI*100:.0f} %, divider +/-{DIV_TOL*100:.2f} %: {V_PA_MIN:.3f} ... {V_PA_MAX:.3f} V; "
          f"typically {PFM['v_typ']:.3f} V (+1 %)")
    print(f"  lower edge vs the load's sizing corner ({V_PA_SIZING} V): {(V_PA_MIN-V_PA_SIZING)*1e3:+.0f} mV")
    print(f"  upper edge vs the {V_CEILING} V ceiling: {(V_CEILING-V_PA_MAX)*1e3:.0f} mV left for ripple and turn-off overshoot; crest with the whole "
          f"burst ripple above the window's top and a load release inside a burst {PFM['crest_v']:.3f} V (vpa_pfm.py; converter output range; the "
          f"transistor is rated {VDS_MAX:.0f} V)")
    print("Output power at the antenna:")
    for v, name in ((V_PA_MIN, "minimum"), (V_PA_NOM, "nominal"), (V_PA_MAX, "maximum")):
        print(f"  V_PA = {v:.2f} V ({name}): {10*np.log10(point(v, RON_MAX, R_L)['p_c']*1e3)-LOSS_DB:5.2f} dBm with RDS(on) {RON_MAX} ohm, "
              f"{10*np.log10(point(v, RON_TYP, R_L)['p_c']*1e3)-LOSS_DB:5.2f} dBm with {RON_TYP} ohm")
    print(f"Load: {I_LOAD*1e3:.0f} mA DC at the upper edge (ideal class F); the part is rated 2 A")
    print("Operating region: V_CELL 3.0-4.2 V is always below V_PA, so the converter always boosts.")
    print(f"Conduction loss only, from the datasheet on-resistances, bursts at {I_LB:.2f} A (switching loss is not published):")
    for v_in in (3.0, 3.7, 4.2):
        i_l, p = conduction_loss(v_in, V_PA_NOM, I_LOAD)
        print(f"  V_CELL = {v_in:.1f} V: inductor current {i_l*1e3:.0f} mA, "
              f"conduction loss {p*1e3:.1f} mW = {p/(V_PA_NOM*I_LOAD)*100:.1f} % of the output")
    print("Start-up: needs V_CELL >= 3.0 V while V_PA < 3.0 V; delay 70 us + soft start 850 us; power good at 96 %.")
    print(f"\n+3.3 V RF rail: a second TPS63070, power save (PS/SYNC high), same 1.5 uH inductor and layout; divider R1 = {eb.R1_RF/1e3:.0f} k, "
          f"R2 = {eb.R2_RF/1e3:.0f} k (1 %) -> {V_FB*(1+eb.R1_RF/eb.R2_RF):.3f} V")
    i_rf = eb.I_3V3_FIXED_MA + float(eb.lo_stage_ma(eb.LO_DBM)) + eb.I_DRV_MA
    print(f"  load {i_rf:.1f} mA (2.8 V LDO loads, IF buffer, LO stage at LO {eb.LO_DBM:+.1f} dBm, driver at {eb.I_DRV_MA:.1f} mA); efficiency {float(eb.eta_rf(i_rf))*100:.1f} % at a 3.7 V cell "
          "(Figure 38, 5 V out: the nearest curve TI publishes)")
    print("  From a 3.0-4.2 V cell to 3.3 V the converter runs in buck mode above about 3.4 V of cell and in its buck-boost region below: the 5 V curve "
          "is boost-mode data; 06-MEAS-1 measures it")
    print("  Start-up: needs V_CELL >= 3.0 V while the rail is below 3.0 V, as for V_PA: an empty cell starts neither converter")
    print(f"\nV_PA bursts (vpa_pfm.py): {PFM['burst_khz'][0]:.0f} ... {PFM['burst_khz'][1]:.0f} kHz over the cell, the load and the output capacitance "
          f"({PFM['c_out_eff_uf'][0]:.0f} ... {PFM['c_out_eff_uf'][-1]:.0f} uF effective), 50 mV p-p at the converter; at the drain feed up to "
          f"{PFM['feed_ripple_res_mv']:.0f} mV peak where a burst rate meets the post-filter's resonance: {PFM['sideband_res_dbc']:.1f} dBc per sideband")
    print(f"No set-point trim: the window's top ({V_PA_MAX:.3f} V) and the ripple leave {(V_CEILING-PFM['crest_v'])*1e3:.0f} mV under {V_CEILING} V, and an "
          f"upward trim of the FB node would take a high part above it; the output power is set by the drive (PRD 05 section 4.1)")
