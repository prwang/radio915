"""Battery-to-RF efficiency budget (PRD 00 section 1, PRD 06, design doc "Power and efficiency budget").

Power tree (single Li-ion cell, 3.0-4.2 V, 3.7 V nominal):
  cell -> TPS63070 VRM (forced PWM) -> V_PA (8.60 V) -> final drain (EPC2038, class F)
                                       -> 5.0 V LDO (0.45 mA quiescent) -> ADF4106 charge-pump supply VP (0.5 mA)
  cell -> buck (3.0 V)               -> RF low-level stages (LO stage at +13 dBm; one GRF2013 gain block as the driver)
                      -> LDOs (2.8 V) -> synthesizer, VCO, gate bias
Battery-to-RF efficiency = P_ant / (P_c / (eta_c * eta_vrm) + overhead).
Stage currents are design targets from the stage PRDs; converter efficiencies are assumptions
to be replaced by datasheet curves in task 06-SIM-1.
"""
import json
import os
import numpy as np
import jax
import jax.numpy as jnp
from epc2038_sizing import P_ANT_MIN, LOSS_DB, P_C, V_PA_NOM, V_PA_MIN

jax.config.update("jax_enable_x64", True)            # driver_mw is array-safe (JAX): double precision as in the programs that differentiate it
SYS3_MIN = 0.50              # battery-to-RF efficiency, all converters included (PRD 00, SYS-3): the judged figure of the stages
ETA_BUCK = 0.90
# TPS63070 efficiency in forced PWM (PS/SYNC low, the TX mode), read on 19 December 2026 from the vector curves of TI datasheet SLVSC58B
# (revised March 2019) Figure 14 (PWM only, V_OUT = 9 V, 25 C, TI's 1.5 uH inductor) at 110 mA: 85.5 % at V_IN = 3.0 V, 86.4 % at 4.2 V,
# 86.0 % at 3.7 V interpolated; over 100-121 mA 84.6-86.5 / 85.0-87.0 / 85.3-87.5 %. V_OUT = 8.6 V lies between Figure 12 (7 V) and
# Figure 14 (9 V); the 9 V figure is used.
ETA_VRM_READ = {3.0: 0.855, 3.7: 0.860, 4.2: 0.864}
# Drive of the final: computed by final_stage_drive.py (drain_hb.py's harmonic balance with an idealised network) from the EPC2038 datasheet curves.
# Driver: one Guerrilla RF GRF2013 gain block (class A, GaAs pHEMT), no pre-driver. Datasheet point: OP1dB 22.5 dBm at
# 5 V, 90 mA, 1.9 GHz, which is 39.5 % at compression. On the 3.0 V rail the knee takes a larger share: 34 % is assumed
# for +15.5 dBm (35.5 mW from 3.0 V x 35 mA), with the output proportional to the quiescent current (15-100 mA).
# Neither the 915 MHz compression point at 3.0 V nor that scaling has been read from data: task 04-DAT-1.
ETA_DRIVER = 35.5 / (3.0 * 35)
I_DRIVER_MIN_MA, I_DRIVER_MAX_MA = 15.0, 100.0
P_DRIVER_MAX_3V_MW = 60.0     # assumed ceiling of the GRF2013 on 3.0 V (about +17.8 dBm); not read from data
# LO chain raised so that one gain block is enough after the SAW: VCO 6 mA, cascode 4 mA, LO stage +13 dBm from
# 15 mA at 3.0 V (saturated, 44 %; the LO is a constant-envelope carrier). Start values, PRD 02.
I_VCO_MA, I_LO_MA = 10.0, 15.0

LOADS_2V8_MW = {"TCXO + ADF4106 (incl. charge pump)": 14 * 2.8, "VCO + cascode buffer": I_VCO_MA * 2.8,
                "Bias references, final gate bias": 3 * 2.8}
def driver_mw(p_out_mw):
    """DC power of the driver for this output power, inside the 15-100 mA quiescent-current range of the part (array-safe: also in JAX)."""
    return jnp.clip(p_out_mw / ETA_DRIVER, 3.0 * I_DRIVER_MIN_MA, 3.0 * I_DRIVER_MAX_MA)


LOADS_3V0_MW = {"LO output stage (+13 dBm)": I_LO_MA * 3.0}
CELL_DIRECT_MW = 2.0          # VRM control, protection, pull-ups
I_VP_LOAD_MA = 0.5            # ADF4106 charge-pump supply current
I_VP_LDO_Q_MA = 0.45          # quiescent current of the 5.0 V LDO (ROHM BD50FA1MG-M, DigiKey attribute 450 uA; confirm in its datasheet, 06-CHK-1)
VP_MW = (I_VP_LOAD_MA + I_VP_LDO_Q_MA) * V_PA_NOM   # both are drawn from V_PA
ETA_VRM_SMALL = 0.85          # VRM efficiency assumed for that small load


def fixed_overhead_mw():
    """Everything except the final and its driver, from the cell."""
    p2v8_at_3v0 = sum(LOADS_2V8_MW.values()) * 3.0 / 2.8
    return (p2v8_at_3v0 + sum(LOADS_3V0_MW.values())) / ETA_BUCK + CELL_DIRECT_MW + VP_MW / ETA_VRM_SMALL


def overhead_at_drive_mw(p_drive_mw):
    """Everything except the final, from the cell, when the driver delivers p_drive_mw."""
    return fixed_overhead_mw() + driver_mw(p_drive_mw) / ETA_BUCK


def system(r, eta_vrm):
    """Cell power and battery-to-RF efficiency for one solved operating point r of final_stage_drive.at_power()."""
    v_pa = r["p_drain"] / (r["eta_d"] * r["i_dc"])
    final = v_pa * r["i_dc"] * 1e3 / eta_vrm
    over = overhead_at_drive_mw(r["p_drive"] * 1e3)
    return final, over, r["p_ant"] * 1e3 / (final + over)


if __name__ == "__main__":
    from final_stage_drive import at_power, CORNERS, I_DQ
    P = P_ANT_MIN
    def point(v_pa, t_board, idq=None, dev=None, cs=1.0, **kw):
        return at_power(P, v_pa, I_DQ if idq is None else idq, t_board, dev or {}, cs, **kw)
    print(f"P_ant = {P*1e3:.0f} mW (+28.0 dBm), output loss {LOSS_DB} dB -> {P_C*1e3:.0f} mW at the drain")
    print("2.8 V loads [mW]:", {k: round(v, 1) for k, v in LOADS_2V8_MW.items()})
    print("3.0 V loads without the driver [mW]:", {k: round(v, 1) for k, v in LOADS_3V0_MW.items()})
    p2 = sum(LOADS_2V8_MW.values())
    print(f"  2.8 V subtotal {p2:.0f} mW -> {p2*3.0/2.8:.0f} mW at 3.0 V (LDO) -> {p2*3.0/2.8/ETA_BUCK:.0f} mW from the cell")
    print(f"  charge-pump supply from V_PA: {VP_MW:.1f} mW -> {VP_MW/ETA_VRM_SMALL:.1f} mW from the cell")
    print(f"  fixed overhead (everything except the final and its driver): {fixed_overhead_mw():.0f} mW from the cell")
    vrm = (0.80, 0.85, 0.865, 0.882, 0.892, 0.92)

    print("TPS63070 efficiency read from TI Figure 13 (V_OUT = 9 V, about 110 mA): "
          + ", ".join(f"{e*100:.1f} % at a {v:.1f} V cell" for v, e in ETA_VRM_READ.items()) + " (+/-1 point)")
    cells = tuple(ETA_VRM_READ.items())
    print("\n1. Operating points of the final from final_stage_drive.py (datasheet typical curves), +28.0 dBm at the antenna")
    print("   Battery-to-RF efficiency in % at the VRM efficiency read for each cell voltage, and at an assumed 85 %")
    print("   case                                         drain eff  drive at driver   driver DC        overhead  "
          + "  ".join(f"cell {v:.1f} V" for v, _ in cells) + "  VRM 85%   VRM needed for 50 %")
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
        over = overhead_at_drive_mw(pd)
        need = (r["p_drain"] / r["eta_d"] * 1e3) / (P * 1e3 / SYS3_MIN - over)
        flag = "  (above the driver's assumed 3.0 V ceiling)" if pd > P_DRIVER_MAX_3V_MW else ""
        print(f"   {name:44s} {r['eta_d']*100:5.1f} %   {pd:5.1f} mW {10*np.log10(pd):5.1f} dBm  {driver_mw(pd):5.0f} mW {driver_mw(pd)/3.0:3.0f} mA  "
              f"{over:5.0f} mW   " + "  ".join(f"  {system(r, e)[2]*100:6.1f}  " for _, e in cells) + f"  {system(r, 0.85)[2]*100:5.1f}     {need*100:5.1f} %{flag}")

    ref = point(V_PA_NOM, 25.0)
    over = overhead_at_drive_mw(ref["p_drive"] * 1e3)
    print(f"\n2. Design point: typical part, {V_PA_NOM:.2f} V, board 25 C, quiescent current {I_DQ*1e3:.0f} mA: drive {ref['p_drive']*1e3:.1f} mW, "
          f"gain {ref['gain_db']:.1f} dB, driver {driver_mw(ref['p_drive']*1e3):.0f} mW, overhead {over:.0f} mW; "
          f"break-even for 50 %: eta_d x eta_vrm >= {P_C*1e3/(P*1e3/SYS3_MIN - over)*100:.1f} %")
    print("  Battery-to-RF efficiency [%] at that drive (rows: final drain efficiency; columns: VRM efficiency)")
    print("    eta_d  " + "  ".join(f"{v*100:5.1f}% " for v in vrm))
    for ec in (0.65, 0.70, 0.73, ref["eta_d"], 0.78):
        print(f"    {ec*100:4.1f}%  " + "  ".join(f"{P*1e3/(P_C*1e3/(ec*v) + over)*100:6.1f} " for v in vrm))
    print("  Required final drain efficiency for 50 % overall: "
          + ", ".join(f"{P_C*1e3/(v*(P*1e3/SYS3_MIN - over))*100:.1f} % (VRM {v*100:.0f} %)" for v in vrm))
    fin = P_C * 1e3 / (0.68 * 0.882)
    print(f"  Class B fallback (3f not tuned, 68 % drain efficiency), VRM 88.2 %: {P*1e3/(fin + over)*100:.1f} %")
    print("\n3. Sensitivity of the overhead to the drive the final needs:")
    for pd in (20, 25, 30, 35, 40, 50, 60):
        oo = overhead_at_drive_mw(pd)
        print(f"  drive {pd} mW ({10*np.log10(pd):.1f} dBm, gain {10*np.log10(P_C*1e3/pd):.1f} dB): driver {driver_mw(pd):.0f} mW ({driver_mw(pd)/3.0:.0f} mA), "
              f"overhead {oo:.0f} mW, break-even eta_d x eta_vrm {P_C*1e3/(P*1e3/SYS3_MIN-oo)*100:.1f} %")
    net = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "output_network_printed.json")))
    print(f"\n4. With the output network as computed (results/output_network_printed.json: loss {net['loss_db']:.3f} dB instead of the "
          f"{LOSS_DB} dB allowance), same drain efficiency and drive as the design point:")
    print("  battery-to-RF " + ", ".join(f"{P*1e3/(P*1e3*10**(net['loss_db']/10)/(ref['eta_d']*e) + over)*100:.1f} % at a {v:.1f} V cell" for v, e in cells))
    eta_be = P_C * 1e3 / (ETA_VRM_READ[3.7] * (P * 1e3 / SYS3_MIN - over))
    print(f"\nBreak-even drain efficiency at the design point (VRM {ETA_VRM_READ[3.7]*100:.1f} % at the nominal 3.7 V cell, drive {ref['p_drive']*1e3:.1f} mW): {eta_be*100:.2f} % "
          "for 50 % battery-to-RF (results/efficiency_budget.json; output_network_printed.py reports each channel against it and holds battery-to-RF itself)")
    json.dump(dict(eta_d_break_even=float(eta_be), eta_vrm=ETA_VRM_READ[3.7], drive_mw=float(ref["p_drive"] * 1e3), overhead_mw=float(over), loss_allowance_db=LOSS_DB),
              open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "efficiency_budget.json"), "w"), indent=1)
