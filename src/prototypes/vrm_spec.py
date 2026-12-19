"""VRM design values for the TI TPS63070 buck-boost that feeds the final (PRD 06 section 2).

Mode: forced PWM (PS/SYNC low) whenever the converter feeds the final: the tighter reference accuracy and a fixed
switching frequency with its low ripple.
Datasheet facts used (TPS63070, SLVSC58B): V_FB = 0.8 V, accuracy +/-1 % with PS/SYNC = GND (forced PWM);
fsw 2.1/2.4/2.7 MHz; output range 2.5-9 V, VOUT pin absolute maximum 12 V;
soft start 850 us in boost mode after a 70 us delay; start-up needs VIN >= 3.0 V while VOUT < 3.0 V;
power good at 96 % rising; on-resistances at VIN = 5 V: buck high side 50 mohm, boost low side
80 mohm, boost high side 40 mohm; 1.5 uH inductor (XFL4020-152ME: 14.4 mohm); output capacitance
15-470 uF. No numeric efficiency is given for this operating point: only curves (Figure 14, forced PWM at
V_OUT = 9 V, read in efficiency_budget.py).
"""
import numpy as np
import efficiency_budget as eb
from epc2038_sizing import (V_PA_NOM, V_PA_SIZING, V_PA_MIN, V_PA_MAX, V_FB, FB_TOL, DIV_TOL, R_TOL, VK, R1, R2,
                            RON_TYP, RON_MAX, VDS_MAX, V_VRM_MAX, R_L, LOSS_DB, point)

V_CEILING = V_VRM_MAX                       # the TPS63070 output range ends at 9 V; the EPC2038 is rated 100 V
R_TRIM, V_TRIM_MAX = 620e3, 8.8              # optional set-point trim into FB from a filtered MCU PWM output; the firmware's ceiling for V_PA
R_BUCK_HS, R_BOOST_LS, R_BOOST_HS, R_DCR = 0.050, 0.080, 0.040, 0.0144
I_LOAD = point(V_PA_MAX, RON_TYP, R_L)["i_dc"]


def conduction_loss(v_in, v_out, i_out, eta=0.9):
    """Boost region of the buck-boost: buck high side on, boost leg switching."""
    i_l = i_out * v_out / (v_in * eta)
    d = 1 - v_in / v_out
    return i_l, i_l ** 2 * (R_BUCK_HS + R_DCR + d * R_BOOST_LS + (1 - d) * R_BOOST_HS)


if __name__ == "__main__":
    print(f"Feedback divider R1 = {R1/1e3:.0f} k, R2 = {R2/1e3:.1f} k, {R_TOL*100:.1f} % -> V_PA = {V_FB*(1+R1/R2):.3f} V "
          f"(divider current {V_FB/R2*1e6:.1f} uA)")
    print(f"Window, forced PWM: reference +/-{FB_TOL*100:.0f} %, divider +/-{DIV_TOL*100:.2f} %: {V_PA_MIN:.3f} ... {V_PA_MAX:.3f} V")
    print(f"  lower edge vs the load's sizing corner ({V_PA_SIZING} V): {(V_PA_MIN-V_PA_SIZING)*1e3:+.0f} mV")
    print(f"  upper edge vs the {V_CEILING} V ceiling: {(V_CEILING-V_PA_MAX)*1e3:.0f} mV left for ripple and "
          f"turn-off overshoot (converter output range; the transistor is rated {VDS_MAX:.0f} V)")
    print("Output power at the antenna:")
    for v, name in ((V_PA_MIN, "minimum"), (V_PA_NOM, "nominal"), (V_PA_MAX, "maximum")):
        print(f"  V_PA = {v:.2f} V ({name}): {10*np.log10(point(v, RON_MAX, R_L)['p_c']*1e3)-LOSS_DB:5.2f} dBm with RDS(on) {RON_MAX} ohm, "
              f"{10*np.log10(point(v, RON_TYP, R_L)['p_c']*1e3)-LOSS_DB:5.2f} dBm with {RON_TYP} ohm")
    print(f"Load: {I_LOAD*1e3:.0f} mA DC at the upper edge (ideal class F); the part is rated 2 A")
    print("Operating region: V_CELL 3.0-4.2 V is always below V_PA, so the converter always boosts.")
    print("Conduction loss only, from the datasheet on-resistances (switching loss is not published):")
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
    print("Load release at TX turn-off, dV = I * t_loop / C_out (loop response is not published; simulate with TI's PSpice model):")
    for c_uf, t_us in ((44, 20), (66, 20), (66, 50), (88, 50)):
        print(f"  C_out = {c_uf:3d} uF effective, response {t_us} us: dV = {I_LOAD*t_us*1e-6/(c_uf*1e-6)*1e3:4.0f} mV")
    print("Ripple to AM, AM = ripple / (V_PA - Vk):")
    for name, r_pk in (("20 mV pk at the feed (06-5)", 0.020), ("8 mV pk", 0.008), ("2 mV pk", 0.002)):
        print(f"  {name}: {20*np.log10(r_pk/(V_PA_NOM-VK)/2):5.1f} dBc per sideband")
    up, dn = R1 / R_TRIM * V_FB, -R1 / R_TRIM * (2.8 - V_FB)
    print(f"Set-point trim from a 0-2.8 V output through {R_TRIM/1e3:.0f} kohm into FB: {up*1e3:+.0f} mV (0 V) ... {dn*1e3:+.0f} mV (2.8 V); "
          f"over the window {V_PA_MIN+dn:.2f} ... {V_PA_MAX+up:.2f} V; firmware keeps V_PA <= {V_TRIM_MAX} V, {(V_CEILING-V_TRIM_MAX)*1e3:.0f} mV below the ceiling")
