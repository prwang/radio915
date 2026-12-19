"""Battery-to-RF efficiency budget (PRD 00 section 1, PRD 06, design doc "Power and efficiency budget").

Power tree (single Li-ion cell, 3.0-4.2 V, 3.7 V nominal):
  cell -> TPS63070 (forced PWM) -> V_PA (8.64 V) -> final drain (EPC2038, class F)
                                                 -> 5.0 V LDO (0.45 mA quiescent) -> ADF4106 charge-pump supply VP (0.5 mA)
  cell -> TPS63070 (power save) -> +3.3 V RF     -> driver (GRF2013, class A, its quiescent current), LO output stage (15 mA)
                                                 -> LDOs (2.8 V) -> synthesizer, VCO, gate bias: their current drawn from 3.3 V
Battery-to-RF efficiency = P_ant / (P_DC of the final / eta_vrm + overhead), overhead = everything else from the cell (overhead_mw).
Both converters start only with the cell at 3.0 V or more while their output is below 3.0 V (SLVSC58B): an empty cell does not start them.
Stage currents are design targets from the stage PRDs.
"""
import json
import os
import numpy as np
import jax
import jax.numpy as jnp
from epc2038_sizing import P_ANT_MIN, LOSS_DB, P_C, V_PA_NOM, V_PA_MIN

jax.config.update("jax_enable_x64", True)            # driver_mw is array-safe (JAX): double precision as in the programs that differentiate it
SYS3_MIN = 0.50              # battery-to-RF efficiency, all converters included (PRD 00, SYS-3): the judged figure of the stages
# TPS63070 efficiency in forced PWM (PS/SYNC low, the TX mode), read on 19 December 2026 from the vector curves of TI datasheet SLVSC58B
# (revised March 2019) Figure 14 (PWM only, V_OUT = 9 V, 25 C, TI's 1.5 uH inductor) at 110 mA: 85.5 % at V_IN = 3.0 V, 86.4 % at 4.2 V,
# 86.0 % at 3.7 V interpolated; over 100-121 mA 84.6-86.5 / 85.0-87.0 / 85.3-87.5 %. V_OUT = 8.6 V lies between Figure 12 (7 V) and
# Figure 14 (9 V); the 9 V figure is used.
ETA_VRM_READ = {3.0: 0.855, 3.7: 0.860, 4.2: 0.864}
# Drive of the final: computed by final_stage_drive.py (drain_hb.py's harmonic balance with an idealised network) from the EPC2038 datasheet curves.
# Driver: one Guerrilla RF GRF2013 gain block (class A, GaAs pHEMT) on the +3.3 V RF rail, no pre-driver; its input is -3.5 dBm from the SAW
# (PRD 04). Data read on 19 December 2026 (PRD 04 section 2), all at 3.3 V: OP1dB 14.1 dBm at 20 mA (tune note, 941 MHz) and 17.9 dBm at 56 mA
# (tune note, 1000 MHz), interpolated linearly in dBm against the quiescent current between the two points (an interpolation, not data); small-
# signal S21 at 915 MHz from the measured S-parameters at 15 / 30 / 50 / 70 mA (data/grf2013_spars_3v3.json), interpolated in current. Its DC
# power is 3.3 V times the quiescent current: the current under compression is not published.
V_RF = 3.3
I_DRV_LO_MA, I_DRV_HI_MA = 20.0, 56.0          # range of the quiescent current with measured compression points at its ends
OP1_POINTS = ((20.0, 14.1), (56.0, 17.9))      # (mA, dBm)
P_IN_DRV_DBM = -3.5                            # the driver's input from the SAW (PRD 04)
_GRF = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "grf2013_spars_3v3.json")))["sets"]
_I_S21 = sorted(float(k[:-2]) for k in _GRF)
_S21_DB = []
for _i in _I_S21:
    _st = _GRF[f"{_i:.0f}mA"]
    _j = int(np.argmin(np.abs(np.array(_st["f_Hz"]) - 915e6)))
    _S21_DB.append(20 * np.log10(abs(complex(*_st["ri"][_j][2:4]))))


def op1_dbm(i_ma):
    """GRF2013 output 1 dB compression point at 3.3 V [dBm] for the quiescent current i_ma (20-56 mA), interpolated between the two measured points. JAX."""
    (i0, p0), (i1, p1) = OP1_POINTS
    return p0 + (i_ma - i0) * (p1 - p0) / (i1 - i0)


def gain_db(i_ma, p_out_dbm):
    """GRF2013 gain at 915 MHz [dB] at quiescent current i_ma for output p_out_dbm: small-signal S21 less the compression, modelled as
    1 dB x P_out / P_1dB (linear powers; 1 dB at OP1dB, 0.1 dB 10 dB below it). JAX."""
    return jnp.interp(i_ma, jnp.asarray(_I_S21), jnp.asarray(_S21_DB)) - 10 ** ((p_out_dbm - op1_dbm(i_ma)) / 10)


def driver_mw(i_ma):
    """DC power of the driver [mW] at quiescent current i_ma, from the +3.3 V rail. JAX."""
    return V_RF * i_ma


# LO chain raised so that one gain block is enough after the SAW: VCO 6 mA, cascode 4 mA, LO stage +13 dBm from 15 mA on the +3.3 V RF rail
# (saturated; the LO is a constant-envelope carrier). Start values, PRD 02.
I_VCO_MA, I_LO_MA = 10.0, 15.0

I_2V8_MA = {"TCXO + ADF4106 (incl. charge pump)": 14.0, "VCO + cascode buffer": I_VCO_MA, "Bias references, final gate bias": 3.0}   # the 2.8 V LDO loads
I_3V3_FIXED_MA = sum(I_2V8_MA.values()) + I_LO_MA        # on the +3.3 V rail besides the driver: the LDOs pass their load current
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


def overhead_mw(i_drv_ma):
    """Everything except the final, from the cell [mW], with the driver at quiescent current i_drv_ma: the +3.3 V RF rail (LDO loads, LO stage,
    driver) through its converter, the charge-pump supply from V_PA, the loads on the cell. JAX."""
    i_rf = I_3V3_FIXED_MA + i_drv_ma
    return V_RF * i_rf / eta_rf(i_rf) + CELL_DIRECT_MW + VP_MW / ETA_VRM_SMALL


I_DRV_MA = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "output_network_printed.json")))["i_drv_ma"]   # the design's
#                                                                                       driver current, chosen by output_network_printed.py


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
    i_rf = I_3V3_FIXED_MA + I_DRV_MA
    print(f"+3.3 V RF rail (TPS63070, power save, {0.8*(1+R1_RF/R2_RF):.3f} V): 2.8 V LDO loads {I_2V8_MA} mA, LO stage {I_LO_MA:.0f} mA, driver "
          f"{I_DRV_MA:.1f} mA (output_network_printed.py): {i_rf:.1f} mA, {V_RF*i_rf:.0f} mW; converter {float(eta_rf(i_rf))*100:.1f} % at a 3.7 V cell "
          f"(Figure 38, 5 V out, the nearest TI curve) -> {V_RF*i_rf/float(eta_rf(i_rf)):.0f} mW from the cell")
    print(f"  charge-pump supply from V_PA: {VP_MW:.1f} mW -> {VP_MW/ETA_VRM_SMALL:.1f} mW from the cell; loads on the cell {CELL_DIRECT_MW:.0f} mW")
    over = float(overhead_mw(I_DRV_MA))
    print(f"  overhead (everything except the final): {over:.0f} mW from the cell")
    print("V_PA converter (TPS63070, forced PWM) read from TI Figure 14 (V_OUT = 9 V, 110 mA): "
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
    net = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "output_network_printed.json")))
    print(f"\n4. With the output network as computed (results/output_network_printed.json: loss {net['loss_db']:.3f} dB instead of the "
          f"{LOSS_DB} dB allowance), same drain efficiency and drive as the design point:")
    print("  battery-to-RF " + ", ".join(f"{P*1e3/(P*1e3*10**(net['loss_db']/10)/(ref['eta_d']*e) + over)*100:.1f} % at a {v:.1f} V cell" for v, e in cells))
    eta_be = P_C * 1e3 / (ETA_VRM_READ[3.7] * (P * 1e3 / SYS3_MIN - over))
    print(f"\nBreak-even drain efficiency at the design point (VRM {ETA_VRM_READ[3.7]*100:.1f} % at the nominal 3.7 V cell, drive {ref['p_drive']*1e3:.1f} mW): {eta_be*100:.2f} % "
          "for 50 % battery-to-RF (results/efficiency_budget.json; output_network_printed.py reports each channel against it and holds battery-to-RF itself)")
    json.dump(dict(eta_d_break_even=float(eta_be), eta_vrm=ETA_VRM_READ[3.7], drive_mw=float(ref["p_drive"] * 1e3), overhead_mw=float(over), loss_allowance_db=LOSS_DB),
              open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "efficiency_budget.json"), "w"), indent=1)
