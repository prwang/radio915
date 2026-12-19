"""Battery-to-RF efficiency budget (PRD 00 section 1, PRD 06, design doc "Power and efficiency budget").

Power tree (single Li-ion cell, 3.0-4.2 V, 3.7 V nominal):
  cell -> TPS63070 (power save) -> V_PA (8.64 V) -> final drain (EPC2038, class F)
                                                 -> 5.0 V LDO (0.45 mA quiescent) -> ADF4106 charge-pump supply VP (0.5 mA)
  cell -> TPS63070 (power save) -> +3.3 V RF     -> driver (GRF2013, class A, its quiescent current), LO stage Q2c, 74LVC1G34 IF buffer
                                                 -> LDOs (2.8 V) -> synthesizer, VCO, gate bias: their current drawn from 3.3 V;
                                                                    MCU on +2.8 V DIG (outside the target, printed for information)
Battery-to-RF efficiency = P_ant / (P_DC of the final / eta_vrm + overhead), overhead = everything else from the cell (overhead_mw).
Both converters start only with the cell at 3.0 V or more while their output is below 3.0 V (SLVSC58B): an empty cell does not start them.
Stage currents are design targets from the stage PRDs. The IF buffer's supply and the driver's input from the SAWs against the LO level are read
from results/digital_if_chain.json (digital_if_chain.py); the GRF2013's compression point and gain from grf2013.py. Two variables of the design are
chosen by output_network_printed.py and read from its result: the driver's quiescent current and the LO level at the mixer. Both are arguments of
overhead_mw, and the driver's input is a smooth function of the LO level (p_drv_in_dbm), so that the optimiser differentiates through them.
LO stage Q2c (PRD 02): its load is sized so that the drain swing stays inside the SAV-541+'s 5 V rating (lo_stage); its DC current follows the LO level.
"""
import json
import os
import numpy as np
import jax.numpy as jnp
import diode_ring
from epc2038_sizing import P_ANT_MIN, LOSS_DB, P_C, V_PA_NOM, V_PA_MIN
from grf2013 import I_DRV_LO_MA, I_DRV_HI_MA, OP1_POINTS, op1_dbm, gain_db   # noqa: F401  (the driver's conditions read them from here)

SYS3_MIN = 0.50              # battery-to-RF efficiency, all converters included (PRD 00, SYS-3): the judged figure of the stages
# TPS63070 efficiency in power save (PS/SYNC high), read on 19 December 2026 from the vector curves of TI datasheet SLVSC58B (revised March 2019)
# page 21, Figure 13 (PFM/PWM, V_OUT = 9 V, 25 C, TI's 1.5 uH inductor; overlay data/tps63070_slvsc58b_fig13_read.png) at 110 mA: 86.6 % at
# V_IN = 3.0 V, 89.1 % at 4.2 V, 88.1 % at 3.7 V interpolated; over 100-121 mA 86.2-87.1 / 87.6-88.5 / 88.7-89.4 %. V_OUT = 8.6 V lies between
# Figure 11 (7 V) and Figure 13 (9 V); the 9 V figure is used. The bursts and what they do to the carrier: vpa_pfm.py.
ETA_VRM_READ = {3.0: 0.866, 3.7: 0.881, 4.2: 0.891}
# Drive of the final: computed by final_stage_drive.py (drain_hb.py's harmonic balance with an idealised network) from the EPC2038 datasheet curves.
# Driver: one GRF2013 gain block on the +3.3 V RF rail, no pre-driver (grf2013.py: OP1dB and gain at 3.3 V). Its input is the mixer's output
# through the two SAWs, typical buffer and typical SAW loss (digital_if_chain.py). Its DC power is 3.3 V times the quiescent current.
V_RF = 3.3
HERE = os.path.dirname(os.path.abspath(__file__))
CHAIN = json.load(open(os.path.join(HERE, "results", "digital_if_chain.json")))
NET = json.load(open(os.path.join(HERE, "results", "output_network_printed.json")))
I_DRV_MA, LO_DBM = NET["i_drv_ma"], NET["lo_mixer_dbm"]   # the design's driver current [mA] and LO level at the mixer [dBm], chosen by output_network_printed.py
LO_RANGE_DBM = CHAIN["lo_range_dbm"]           # range of the LO variable: +6 dBm to the MCA1-24LH+'s level 10 (+10 dBm), the ring's table (diode_ring.py)
p_drv_in_dbm = diode_ring.curve(CHAIN["drv_in_table"]["lo_mixer_dbm"], CHAIN["drv_in_table"]["p_drv_in_dbm"])   # the driver's input from the SAWs
#                                              [dBm] against the LO level at the mixer [dBm] (PRD 03, PRD 04): smooth, monotone, JAX
P_IN_DRV_DBM = float(p_drv_in_dbm(LO_DBM))     # dBm, at the design's LO level


def driver_mw(i_ma):
    """DC power of the driver [mW] at quiescent current i_ma, from the +3.3 V rail. JAX."""
    return V_RF * i_ma


# VCO 6 mA and cascode 4 mA on +2.8 V VCO (start values, PRD 02). The 74LVC1G34's supply from digital_if_chain.py, on the +3.3 V RF rail.
I_VCO_MA = 10.0
I_BUF_MA = CHAIN["buffer_mw"] / CHAIN["buffer_v"]
# LO stage Q2c (PRD 02): SAV-541+ common source on the +3.3 V RF rail (3.328 V), drain fed through a choke, run into saturation (the LO is a
# constant-envelope carrier), output LO + LINE_DB into 50 ohm. The drain swings about the rail: its peak V_RAIL + V1 stays inside the part's 5 V rating
# (PRD 02 section 2.1, the DigiKey page and the datasheet's front page; the absolute maximum is read in task 02-DAT-1), so V1 = 5.0 - 3.328 = 1.67 V,
# the largest amplitude the rating allows, and the load at the drain is R_D = V1^2 / (2 P_out), sized for each LO level by the output match.
# Efficiency: 44 % at the full swing of the rail, V_RAIL - 0.3 V of knee (the hand estimate of task 02-SIM-1, a start value); for the same current
# waveform the DC current follows the fundamental current, so the efficiency scales with the amplitude: 44 % x 1.67 / 3.03 = 24.3 %. With the
# load free the rating bounds the swing, not the power: the LO's ceiling is the mixer's own level (LO_RANGE_DBM). Task 02-SIM-1 replaces the
# efficiency by the large-signal simulation.
V_RATING_LO, V_KNEE_LO, ETA_LO_FULL = 5.0, 0.3, 0.44
LINE_DB = CHAIN["line_db"]                     # dB between the LO stage and the mixer (digital_if_chain.py)


def lo_stage(lo_dbm):
    """LO stage Q2c for the LO level lo_dbm at the mixer: output [mW], drain amplitude V1 [V], peak drain voltage [V], load at the drain [ohm],
    efficiency, DC current [mA] from the +3.3 V RF rail. JAX."""
    v_rail = 0.8 * (1 + R1_RF / R2_RF)
    v1 = V_RATING_LO - v_rail
    eta = ETA_LO_FULL * v1 / (v_rail - V_KNEE_LO)
    p_mw = 10 ** ((lo_dbm + LINE_DB) / 10)
    return dict(p_mw=p_mw, v1=v1, v_peak=v_rail + v1, r_d=v1 ** 2 / (2 * p_mw * 1e-3), eta=eta, i_ma=p_mw / (eta * V_RF))


def lo_stage_ma(lo_dbm):
    """DC current of the LO stage [mA] from the +3.3 V RF rail for the LO level lo_dbm at the mixer. JAX."""
    return lo_stage(lo_dbm)["i_ma"]
# MCU: STM32U545 with its internal step-down converter on +2.8 V DIG (an LDO from +3.3 V RF), 7.35 mA typical at 160 MHz, peripherals off
# (ST DS14216 Table 40, given at 3.0 V). Outside the efficiency target (PRD 00 section 1); printed for information.
I_MCU_MA = 7.35

I_2V8_MA = {"TCXO + ADF4106 (incl. charge pump)": 14.0, "VCO + cascode buffer": I_VCO_MA, "Bias references, final gate bias": 3.0}   # the 2.8 V LDO loads
I_3V3_FIXED_MA = sum(I_2V8_MA.values()) + I_BUF_MA   # on the +3.3 V rail besides the driver and the LO stage: the LDOs pass their load current
# +3.3 V RF converter: a second TPS63070 in power-save mode (PS/SYNC high), divider 0.8 V x (1 + R1_RF / R2_RF). Its efficiency, read on 19 December
# 2026 from the vector curves of TI datasheet SLVSC58B page 28, Figure 38 (fixed 5 V version, V_OUT 5 V, PFM, 25 C): the nearest curve TI publishes,
# none is at 3.3 V out. At 60 / 90 / 120 mA: 90.5 / 91.0 / 91.2 % at a 3.0 V cell, 92.4 / 92.5 / 93.0 % at 4.2 V; 3.7 V interpolated. With 3.3 V out
# from a 3.0-4.2 V cell the converter runs mostly in buck mode, not the boost of the 5 V curve: task 06-MEAS-1 measures it.
R1_RF, R2_RF = 316e3, 100e3                        # 0.8 V x (1 + 316k / 100k) = 3.328 V, 1 % (E96)
_ETA_RF_I = (60.0, 90.0, 120.0)
_ETA_RF = {3.0: (0.905, 0.910, 0.912), 4.2: (0.924, 0.925, 0.930)}
ETA_RF_37 = tuple(a + (b - a) * (3.7 - 3.0) / 1.2 for a, b in zip(_ETA_RF[3.0], _ETA_RF[4.2]))
CELL_DIRECT_MW = 2.0          # VRM control, protection, pull-ups
I_VP_LOAD_MA = 0.5            # ADF4106 charge-pump supply current
I_VP_LDO_Q_MA = 0.45          # quiescent current of the 5.0 V LDO (ROHM BD50FA1MG-M, DigiKey attribute 450 uA; confirm in its datasheet, 06-CHK-1)
VP_MW = (I_VP_LOAD_MA + I_VP_LDO_Q_MA) * V_PA_NOM   # both are drawn from V_PA
ETA_VRM_SMALL = 0.85          # VRM efficiency assumed for that small load


def eta_rf(i_ma):
    """Efficiency of the +3.3 V RF converter at a 3.7 V cell for the rail current i_ma (Figure 38, interpolated in current; flat beyond the read points). JAX."""
    return jnp.interp(i_ma, jnp.asarray(_ETA_RF_I), jnp.asarray(ETA_RF_37))


def overhead_mw(i_drv_ma, lo_dbm=LO_DBM):
    """Everything except the final, from the cell [mW], with the driver at quiescent current i_drv_ma and the LO level lo_dbm at the mixer: the
    +3.3 V RF rail (LDO loads, IF buffer, LO stage, driver) through its converter, the charge-pump supply from V_PA, the loads on the cell. JAX."""
    i_rf = I_3V3_FIXED_MA + lo_stage_ma(lo_dbm) + i_drv_ma
    return V_RF * i_rf / eta_rf(i_rf) + CELL_DIRECT_MW + VP_MW / ETA_VRM_SMALL


def system(r, eta_vrm, i_drv_ma=I_DRV_MA):
    """Cell power, overhead and battery-to-RF efficiency for one solved operating point r of final_stage_drive.at_power()."""
    v_pa = r["p_drain"] / (r["eta_d"] * r["i_dc"])
    final = v_pa * r["i_dc"] * 1e3 / eta_vrm
    over = float(overhead_mw(i_drv_ma))
    return final, over, r["p_ant"] * 1e3 / (final + over)


if __name__ == "__main__":
    from final_stage_drive import at_power, CORNERS, I_DQ
    P = P_ANT_MIN
    def point(v_pa, t_board, idq=None, dev=None, cs=1.0, **kw):
        return at_power(P, v_pa, I_DQ if idq is None else idq, t_board, dev or {}, cs, **kw)
    print(f"P_ant = {P*1e3:.0f} mW (+28.0 dBm), output loss {LOSS_DB} dB -> {P_C*1e3:.0f} mW at the drain")
    lo = {k: float(v) for k, v in lo_stage(LO_DBM).items()}
    i_rf = I_3V3_FIXED_MA + lo["i_ma"] + I_DRV_MA
    print(f"LO stage Q2c (SAV-541+, PRD 02) for LO {LO_DBM:+.2f} dBm at the mixer (output_network_printed.py): {LO_DBM + LINE_DB:+.2f} dBm out "
          f"({lo['p_mw']:.2f} mW), drain amplitude {lo['v1']:.2f} V about the 3.328 V rail, peak {lo['v_peak']:.2f} V against the {V_RATING_LO:.1f} V rating; "
          f"load at the drain {lo['r_d']:.0f} ohm; efficiency {lo['eta']*100:.1f} %; {lo['i_ma']:.2f} mA, {V_RF*lo['i_ma']:.1f} mW from the rail. "
          f"PRD 02 criterion 02-4 (at most 3.5 mA): {'met' if lo['i_ma'] <= 3.5 else 'NOT MET'}; 3.5 mA at this efficiency gives "
          f"{10*np.log10(3.5*lo['eta']*V_RF) - LINE_DB:+.2f} dBm at the mixer. The rating bounds the swing, not the power (the load is sized for each level): "
          f"the LO's ceiling is the mixer's level, {LO_RANGE_DBM[1]:+.1f} dBm")
    print(f"+3.3 V RF rail (TPS63070, power save, {0.8*(1+R1_RF/R2_RF):.3f} V): 2.8 V LDO loads {I_2V8_MA} mA, "
          f"LO stage {lo['i_ma']:.1f} mA, 74LVC1G34 IF buffer {I_BUF_MA:.1f} mA, driver "
          f"{I_DRV_MA:.1f} mA (output_network_printed.py): {i_rf:.1f} mA, {V_RF*i_rf:.0f} mW; converter {float(eta_rf(i_rf))*100:.1f} % at a 3.7 V cell "
          f"(Figure 38, 5 V out, the nearest TI curve) -> {V_RF*i_rf/float(eta_rf(i_rf)):.0f} mW from the cell")
    print(f"  charge-pump supply from V_PA: {VP_MW:.1f} mW -> {VP_MW/ETA_VRM_SMALL:.1f} mW from the cell; loads on the cell {CELL_DIRECT_MW:.0f} mW")
    over = float(overhead_mw(I_DRV_MA))
    print(f"  overhead (everything except the final): {over:.0f} mW from the cell")
    i_mcu = i_rf + I_MCU_MA
    print(f"  outside the target: STM32U545 on +2.8 V DIG, {I_MCU_MA * 2.8:.0f} mW ({I_MCU_MA} mA typical at 160 MHz) -> "
          f"{V_RF * I_MCU_MA / float(eta_rf(i_mcu)):.0f} mW from the cell through the +3.3 V RF converter")
    print(f"  driver input from the SAWs {P_IN_DRV_DBM:.2f} dBm at LO {LO_DBM:+.2f} dBm (digital_if_chain.py)")
    print("V_PA converter (TPS63070, power save) read from TI Figure 13 (V_OUT = 9 V, PFM/PWM, 110 mA): "
          + ", ".join(f"{e*100:.1f} % at a {v:.1f} V cell" for v, e in ETA_VRM_READ.items()))
    cells = tuple(ETA_VRM_READ.items())
    print(f"\n1. Operating points of the final from final_stage_drive.py (datasheet typical curves), +28.0 dBm at the antenna, driver at {I_DRV_MA:.1f} mA")
    print("   case                                         drain eff  drive at driver   driver OP1dB margin  " + "  ".join(f"cell {v:.1f} V" for v, _ in cells))
    cases = []
    for idq in (0.002, 0.005, 0.010, 0.020, 0.030):
        cases.append((f"typical part, {V_PA_NOM:.2f} V, board 25 C, {idq*1e3:.0f} mA", point(V_PA_NOM, 25.0, idq)))
    for idq in (0.002, 0.010, 0.020):
        cases.append((f"typical part, {V_PA_NOM:.2f} V, board 60 C, {idq*1e3:.0f} mA", point(V_PA_NOM, 60.0, idq)))
    cases.append((f"typical part, {V_PA_MIN:.2f} V, board 60 C, 10 mA", point(V_PA_MIN, 60.0, I_DQ)))
    cases.append((f"typical part, {V_PA_NOM:.2f} V, board -20 C, 10 mA", point(V_PA_NOM, -20.0, I_DQ)))
    cases.append(("typical, 25 C, 10 mA, bias feed 2.2 kohm", point(V_PA_NOM, 25.0, I_DQ, r_bias=2200.0)))
    for name, (dev, cs) in list(CORNERS.items())[1:]:
        cases.append((f"LIMIT {name[13:]}, 25 C, 10 mA", point(V_PA_NOM, 25.0, I_DQ, dev, cs)))
        cases.append((f"LIMIT {name[13:]}, 60 C, 10 mA", point(V_PA_NOM, 60.0, I_DQ, dev, cs)))
    for name, r in cases:
        if r is None:
            print(f"   {name:44s} +28.0 dBm not reached"); continue
        pd = r["p_drive"] * 1e3
        print(f"   {name:44s} {r['eta_d']*100:5.1f} %   {pd:5.1f} mW {10*np.log10(pd):5.1f} dBm  {float(op1_dbm(I_DRV_MA)) - 10*np.log10(pd):+6.2f} dB          "
              + "  ".join(f"  {system(r, e)[2]*100:6.1f}  " for _, e in cells))
    ref = point(V_PA_NOM, 25.0)
    print(f"\n2. Design point: typical part, {V_PA_NOM:.2f} V, board 25 C, quiescent current {I_DQ*1e3:.0f} mA: drive {ref['p_drive']*1e3:.1f} mW, "
          f"gain {ref['gain_db']:.1f} dB, overhead {over:.0f} mW; break-even for 50 %: eta_d x eta_vrm >= {P_C*1e3/(P*1e3/SYS3_MIN - over)*100:.1f} %")
    print("\n3. Overhead against the driver's quiescent current (its OP1dB at 3.3 V, interpolated):")
    for i_ma in (20.0, 25.0, 30.0, 40.0, 56.0):
        oo = float(overhead_mw(i_ma))
        print(f"  {i_ma:4.0f} mA: OP1dB {float(op1_dbm(i_ma)):5.2f} dBm, driver {float(driver_mw(i_ma)):5.0f} mW, overhead {oo:.0f} mW, "
              f"break-even eta_d x eta_vrm {P_C*1e3/(P*1e3/SYS3_MIN-oo)*100:.1f} %")
    print(f"   Overhead against the LO level at the mixer, driver at {I_DRV_MA:.1f} mA (the LO stage at the 5 V rating):")
    for lo_ in np.arange(LO_RANGE_DBM[0], LO_RANGE_DBM[1] + 0.01, 1.0):
        q = {k: float(v) for k, v in lo_stage(lo_).items()}
        print(f"  {lo_:+5.1f} dBm: driver input {float(p_drv_in_dbm(lo_)):6.2f} dBm, LO stage {q['i_ma']:5.2f} mA into {q['r_d']:4.0f} ohm, "
              f"overhead {float(overhead_mw(I_DRV_MA, lo_)):.1f} mW")
    net = NET
    print(f"\n4. With the output network as computed (results/output_network_printed.json: loss {net['loss_db']:.3f} dB instead of the "
          f"{LOSS_DB} dB allowance), same drain efficiency and drive as the design point:")
    print("  battery-to-RF " + ", ".join(f"{P*1e3/(P*1e3*10**(net['loss_db']/10)/(ref['eta_d']*e) + over)*100:.1f} % at a {v:.1f} V cell" for v, e in cells))
    eta_be = P_C * 1e3 / (ETA_VRM_READ[3.7] * (P * 1e3 / SYS3_MIN - over))
    print(f"\nBreak-even drain efficiency at the design point (VRM {ETA_VRM_READ[3.7]*100:.1f} % at the nominal 3.7 V cell, drive {ref['p_drive']*1e3:.1f} mW): {eta_be*100:.2f} % "
          "for 50 % battery-to-RF (results/efficiency_budget.json; output_network_printed.py reports each channel against it and holds battery-to-RF itself)")
    json.dump(dict(eta_d_break_even=float(eta_be), eta_vrm=ETA_VRM_READ[3.7], drive_mw=float(ref["p_drive"] * 1e3), overhead_mw=float(over), loss_allowance_db=LOSS_DB,
                   lo_mixer_dbm=LO_DBM, lo_stage=lo, i_drv_ma=I_DRV_MA),
              open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "efficiency_budget.json"), "w"), indent=1)
