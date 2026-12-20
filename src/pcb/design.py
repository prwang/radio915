"""TX915 front end with the PA block (the PA as the rigid unit units/pa_block.kicad_pcb, its parts from its table): parts, pins and nets. The one source of the schematic
(gen_schematic.py) and of the board (gen_board.py); the board is checked against the schematic by DRC with schematic parity.

Values: from the stage PRDs and src/prototypes/results/*.json where they give one; otherwise an engineering start value,
marked "start" in the part's note. Part numbers: only those of 00_system/BOM_verified.md and the parts log; a part with
no number there is a generic footprint with the note "not selected" (BOM_verified.md, "Not covered").
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "prototypes", "results")
LF = json.load(open(os.path.join(RES, "pll_loop_filter.json")))["filter"]

# ---------------------------------------------------------------------------------------------------------------------
# Symbols: pins (number, name, electrical type); pins listed in "left" go on the left side, the rest on the right.
# ---------------------------------------------------------------------------------------------------------------------
P, PI, PO, I, O, B, NC = "passive", "power_in", "power_out", "input", "output", "bidirectional", "no_connect"

SYMS = {
    "R": dict(prefix="R", pins=[("1", "~", P), ("2", "~", P)], left=["1"]),
    "C": dict(prefix="C", pins=[("1", "~", P), ("2", "~", P)], left=["1"]),
    "L": dict(prefix="L", pins=[("1", "~", P), ("2", "~", P)], left=["1"]),
    "D": dict(prefix="D", pins=[("1", "K", P), ("2", "A", P)], left=["1"]),
    "ADF4106": dict(prefix="U", pins=[("1", "RSET", P), ("2", "CP", O), ("3", "CPGND", PI), ("4", "AGND", PI),
                                      ("5", "RFINB", I), ("6", "RFINA", I), ("7", "AVDD", PI), ("8", "REFIN", I),
                                      ("9", "DGND", PI), ("10", "CE", I), ("11", "CLK", I), ("12", "DATA", I),
                                      ("13", "LE", I), ("14", "MUXOUT", O), ("15", "DVDD", PI), ("16", "VP", PI)],
                    left=["8", "5", "6", "10", "11", "12", "13", "1"]),
    "TCXO": dict(prefix="Y", pins=[("1", "NC", NC), ("2", "GND", PI), ("3", "OUT", O), ("4", "VDD", PI)], left=["4", "2", "1"]),
    "SAV541": dict(prefix="Q", pins=[("1", "D", P), ("2", "S", P), ("3", "G", P), ("4", "S", P)], left=["3"]),
    "TANK": dict(prefix="L", pins=[("1", "HOT", P), ("2", "GND", P)], left=["1"]),
    "MCA1": dict(prefix="MX", pins=[("10", "LO", P), ("3", "IF", P), ("5", "RF", P), ("1", "GND", P), ("2", "GND", P),
                                    ("4", "GND", P), ("6", "GND", P), ("7", "GND", P), ("8", "GND", P), ("9", "GND", P)],
                 left=["10", "3"]),
    "SAW": dict(prefix="FL", pins=[("1", "IN", P), ("3", "OUT", P), ("2", "GND", P), ("4", "GND", P)], left=["1", "2"]),
    "BUF1G": dict(prefix="U", pins=[("1", "NC", NC), ("2", "A", I), ("3", "GND", PI), ("4", "Y", O), ("5", "VCC", PI)],
                  left=["2", "5", "3", "1"]),
    "AND3": dict(prefix="U", pins=[("1", "A", I), ("2", "GND", PI), ("3", "B", I), ("4", "Y", O), ("5", "VCC", PI), ("6", "C", I)],
                 left=["1", "3", "6", "5", "2"]),
    "OPAMP": dict(prefix="U", pins=[("1", "OUT", O), ("2", "V-", PI), ("3", "+IN", I), ("4", "-IN", I), ("5", "V+", PI)],
                  left=["3", "4", "5", "2"]),
    "SPST": dict(prefix="U", pins=[("1", "NO", P), ("2", "COM", P), ("3", "GND", PI), ("4", "IN", I), ("5", "V+", PI)],
                 left=["1", "4", "5", "3"]),
    "CSA": dict(prefix="U", pins=[("1", "OUT", O), ("2", "GND", PI), ("3", "IN+", P), ("4", "IN-", P), ("5", "VS", PI)],
                left=["3", "4", "5", "2"]),
    "LDO5": dict(prefix="U", pins=[("1", "IN", PI), ("2", "GND", PI), ("3", "EN", I), ("4", "NC", NC), ("5", "OUT", PO)],
                 left=["1", "3", "2", "4"]),
    "TPS63070": dict(prefix="U", pins=[("1", "PS/SYNC", I), ("2", "PG", O), ("3", "VAUX", P), ("4", "GND", PI),
                                       ("5", "FB", I), ("6", "FB2", P), ("7", "VOUT", PO), ("8", "VOUT", P),
                                       ("9", "L2", P), ("10", "PGND", PI), ("11", "L1", P), ("12", "VIN", PI),
                                       ("13", "VIN", PI), ("14", "EN", I), ("15", "VSEL", I)],
                     left=["12", "13", "14", "1", "15", "11", "3", "4", "10"]),
    "STM32U545CETxQ": dict(prefix="U", pins=None),   # read from the KiCad library (MCU_ST_STM32U5), below
    "UFL": dict(prefix="J", pins=[("1", "SIG", P), ("2", "GND", P)], left=["1"]),
    "CONN11": dict(prefix="J", pins=[(str(i), f"P{i}", P) for i in range(1, 12)], left=[str(i) for i in range(1, 12)]),
    "CONN2": dict(prefix="J", pins=[("1", "+", P), ("2", "-", P)], left=["1", "2"]),
    "EPC2038": dict(prefix="Q", pins=[("G", "G", I), ("D", "D", P), ("S", "S", P)], left=["G"]),
    "GRF2013": dict(prefix="U", pins=[("1", "VENABLE", I), ("2", "GND", PI), ("3", "RF_IN", I), ("4", "RF_OUT/VDD", PI),
                                       ("5", "GND", PI), ("6", "GND", PI), ("7", "PADDLE", PI)], left=["1", "3", "2"]),
    "PWR_FLAG": dict(prefix="#FLG", pins=[("1", "pwr", PO)], left=["1"]),
}


def stm32_pins():
    """Pin numbers, names and types of the STM32U545CETxQ (LQFP-48, Q version with the SMPS) from KiCad's library."""
    import re
    t = open("/usr/share/kicad/symbols/MCU_ST_STM32U5.kicad_sym").read()
    i = t.index('(symbol "STM32U545CETxQ"')
    s = t[i:t.index('(symbol "STM32U545CEUx"', i)]
    pins = []
    for m in re.finditer(r'\(pin (\w+) \w+.*?\(name "([^"]*)".*?\(number "([^"]*)"', s, re.S):
        pins.append((m.group(3), m.group(2), m.group(1)))
    return sorted(pins, key=lambda p: int(p[0]))


SYMS["STM32U545CETxQ"]["pins"] = [(n, nm, I if n == "44" else t) for n, nm, t in stm32_pins()]
# pin 44 is PH3-BOOT0, used here as BOOT0 (tied to ground: boot from flash), an input
SYMS["STM32U545CETxQ"]["left"] = [str(n) for n in range(1, 25)]

# ---------------------------------------------------------------------------------------------------------------------
# Footprints
# ---------------------------------------------------------------------------------------------------------------------
FP = {
    "0402R": "Resistor_SMD:R_0402_1005Metric", "0603R": "Resistor_SMD:R_0603_1608Metric",
    "0805R": "Resistor_SMD:R_0805_2012Metric", "1206R": "Resistor_SMD:R_1206_3216Metric",
    "0402C": "Capacitor_SMD:C_0402_1005Metric", "0603C": "Capacitor_SMD:C_0603_1608Metric",
    "0805C": "Capacitor_SMD:C_0805_2012Metric", "1206C": "Capacitor_SMD:C_1206_3216Metric",
    "0402L": "Inductor_SMD:L_0402_1005Metric", "0603L": "Inductor_SMD:L_0603_1608Metric",
    "0805L": "Inductor_SMD:L_0805_2012Metric", "2016L": "Inductor_SMD:L_Murata_DFE201610P",
    "XFL4020": "Inductor_SMD:L_Coilcraft_XxL4020",
}

PARTS = []


def part(ref, sym, value, nets, fp, stage, note="", mpn="", dnp=False, prd=""):
    PARTS.append(dict(ref=ref, sym=sym, value=value, nets=dict(nets), fp=fp, stage=stage, note=note, mpn=mpn, dnp=dnp, prd=prd))


def R(ref, value, a, b, stage, size="0402", **kw):
    part(ref, "R", value, {"1": a, "2": b}, FP[size + "R"], stage, **kw)


def C(ref, value, a, b, stage, size="0402", **kw):
    part(ref, "C", value, {"1": a, "2": b}, FP[size + "C"], stage, **kw)


def L(ref, value, a, b, stage, size="0402", **kw):
    part(ref, "L", value, {"1": a, "2": b}, FP.get(size + "L", FP.get(size)), stage, **kw)


G = "GND"
S1, S2, S3, S4, S6, S7, PA = "01 reference + PLL", "02 VCO + buffer", "03 digital IF modulator", "04 SAWs", \
    "06 power + bias", "07 MCU", "05 PA block"

# --- 01 reference and PLL (PRD 01) -----------------------------------------------------------------------------------
part("U1", "ADF4106", "ADF4106BRUZ", {"1": "PLL_RSET", "2": "CP", "3": G, "4": G, "5": "RFINB", "6": "RFINA",
                                      "7": "+2V8_SYN", "8": "REFIN", "9": G, "10": "+2V8_SYN", "11": "PLL_CLK_B",
                                      "12": "PLL_DATA", "13": "PLL_LE", "14": "MUXOUT", "15": "+2V8_SYN", "16": "VP_PLL"},
     "Package_SO:TSSOP-16_4.4x5mm_P0.65mm", S1, mpn="ADF4106BRUZ", note="CE tied to +2.8 V SYN (not in PRD 07)")
R("R101", "5.1k", "PLL_RSET", G, S1, note="R_SET, I_CP max 5 mA (PRD 01 §2)")
C("C101", "100n", "+2V8_SYN", G, S1, note="AVDD")
C("C102", "10p", "+2V8_SYN", G, S1, note="AVDD")
C("C103", "100n", "+2V8_SYN", G, S1, note="DVDD")
C("C104", "10p", "+2V8_SYN", G, S1, note="DVDD")
C("C105", "100n", "VP_PLL", G, S1, note="VP")
C("C106", "10p", "VP_PLL", G, S1, note="VP")
C("C107", "10u", "VP_PLL", G, S1, size="0805", note="VP filter (PRD 01 §1)")
R("R102", "100", "+5V0_VP_B", "VP_PLL", S1, note="VP filter (PRD 01 §1)")
part("Y1", "TCXO", "26 MHz TCXO", {"1": None, "2": G, "3": "REF_OSC", "4": "+2V8_SYN"},
     "Oscillator:Oscillator_SMD_SiT_PQFN-4Pin_2.0x1.6mm", S1, mpn="ABRACON FT1MHUPM26.0-T1",
     note="pin 1 assumed NC, pinout to be confirmed (task 01-DAT-1)")
C("C108", "100n", "+2V8_SYN", G, S1, note="TCXO supply")
R("R103", "220", "REF_OSC", "REF_26M", S1, note="slew limit (PRD 01 §1)")
C("C109", "10p", "REF_26M", G, S1, note="slew limit (PRD 01 §1)")
R("R104", "100", "REF_26M", "REF_SEL", S1, note="series 100 ohm (PRD 01 §3.1); remove when REF_EXT is used")
R("R105", "0", "REF_26M", "REF_MCU", S1, size="0603", mpn="Yageo RC0603JR-070RL",
  note="MCU branch of the reference; place for a series resistor (01-DAT-1); its pad gap carries +2V8_SYN")
C("C110", "1n", "REF_SEL", "REFIN", S1, note="AC coupling (PRD 01 §3.1)")
C("C111", f"{LF['c1_pf']:g}p", "CP", G, S1, prd="C1 (PRD 01)", note="loop filter, pll_loop_filter.json")
R("R107", f"{LF['r2_kohm']:g}k", "CP", "LF_R2", S1, prd="R2 (PRD 01)", note="loop filter")
C("C112", f"{LF['c2_pf']:g}p", "LF_R2", G, S1, prd="C2 (PRD 01)", note="loop filter")
R("R108", f"{LF['r3_kohm']:g}k", "CP", "VTUNE", S1, size="0603", prd="R3 (PRD 01)", note="loop filter; RF_FB passes between its pads")
C("C113", f"{LF['c3_pf']:g}p", "VTUNE", G, S1, prd="C3 (PRD 01)", note="loop filter")
R("R109", "51", "RF_FB", G, S1, note="RFIN termination (PRD 01 §3.3)")
C("C114", "100p", "RF_FB", "RFINA", S1, note="RFIN A coupling (PRD 01 §3.3)")
C("C115", "100p", "RFINB", G, S1, note="RFIN B AC ground (PRD 01 §3.3)")

# --- 02 VCO, cascode buffer, LO stage (PRD 02) -----------------------------------------------------------------------
SAV = "tx915:SOT-343_SAV541"   # pads 2 and 4 one source lead (jumper pad group)
part("Q1", "SAV541", "SAV-541+", {"1": "+2V8_VCO", "2": "VCO_S", "3": "VCO_G", "4": "VCO_S"}, SAV, S2,
     mpn="Mini-Circuits SAV-541+", prd="Q1", note="common-drain Colpitts (Clapp)")
part("L1", "TANK", "6.99n printed", {"1": "VCO_T", "2": G}, "tx915:VCO_TANK_LOOP", S2,
     prd="L1 (PRD 02)", note="printed loop on L1, from vco_tank.json")
C("C201", "100p", "VCO_T", "VCO_G", S2, note="gate DC block (start; not in PRD 02)")
R("R201", "100k", "+2V8_VCO", "VCO_G", S2, note="gate divider (start, 02-DAT-1)")
R("R202", "39k", "VCO_G", G, S2, note="gate divider (start, 02-DAT-1)")
C("C202", "2.7p", "VCO_G", "VCO_S", S2, prd="C1 (PRD 02)", note="feedback divider")
C("C203", "3.0p", "VCO_S", G, S2, prd="C2 (PRD 02)", note="feedback divider")
L("L201", "47n", "VCO_S", "VCO_SR", S2, note="source choke (start)")
R("R203", "68", "VCO_SR", G, S2, note="source resistor, 6 mA (start)")
C("C204", "3.0p", "VCO_T", "VTUNE_D", S2, mpn="Murata GJM1555C1H3R0WB01D", prd="C3 (PRD 02)", note="couples the varactor")
part("D1", "D", "MAVR-001350", {"1": "VTUNE_D", "2": G}, "Diode_SMD:D_SOD-523", S2, mpn="MACOM MAVR-001350-12790T",
     prd="D1", note="varactor, SC-79")
R("R204", "10k", "VTUNE", "VTUNE_D", S2, prd="R1 (PRD 02)", note="varactor feed")
C("C205", "0.2p", "VCO_T", G, S2, mpn="Murata GJM1555C1HR20WB01D", prd="C4 (PRD 02)", note="trim, 0-0.5 pF select on test")
C("C206", "100p", "+2V8_VCO", G, S2, note="Q1 drain decoupling")
C("C207", "10n", "+2V8_VCO", G, S2, note="Q1 drain decoupling")
C("C208", "1p", "VCO_S", "Q2A_G", S2, size="0603", note="tap to the cascode (PRD 02 §2); 0603: +2V8_VCO passes between its pads")
part("Q2", "SAV541", "SAV-541+", {"1": "Q2A_D", "2": "Q2A_S", "3": "Q2A_G", "4": "Q2A_S"}, SAV, S2,
     mpn="Mini-Circuits SAV-541+", prd="Q2a", note="cascode, common source")
R("R205", "100k", "+2V8_VCO", "Q2A_G", S2, note="bias (start)")
R("R206", "27k", "Q2A_G", G, S2, note="bias (start)")
R("R207", "100", "Q2A_S", G, S2, note="source resistor (start)")
C("C209", "100p", "Q2A_S", G, S2, note="source bypass")
part("Q3", "SAV541", "SAV-541+", {"1": "Q2B_D", "2": "Q2A_D", "3": "Q2B_G", "4": "Q2A_D"}, SAV, S2,
     mpn="Mini-Circuits SAV-541+", prd="Q2b", note="cascode, common gate")
R("R208", "100k", "+2V8_VCO", "Q2B_G", S2, note="bias (start)")
R("R209", "68k", "Q2B_G", G, S2, note="bias (start)")
C("C210", "100p", "Q2B_G", G, S2, note="common-gate bypass")
L("L202", "47n", "Q2B_D", "+2V8_VCO", S2, note="drain choke (PRD 02 §3.2)")
C("C211", "100p", "+2V8_VCO", G, S2, note="cascode decoupling (PRD 02 §3.2)")
C("C212", "10n", "+2V8_VCO", G, S2, note="cascode decoupling (PRD 02 §3.2)")
C("C213", "100p", "Q2B_D", "Q2C_G", S2, size="0603", note="interstage coupling; 0603: +2V8_VCO passes between its pads")
part("Q4", "SAV541", "SAV-541+", {"1": "Q2C_D", "2": "Q2C_S", "3": "Q2C_G", "4": "Q2C_S"}, SAV, S2,
     mpn="Mini-Circuits SAV-541+", prd="Q2c", note="LO stage, saturated")
R("R210", "100k", "+2V8_VCO", "Q2C_G", S2, note="bias (start, 02-SIM-1)")
R("R211", "33k", "Q2C_G", G, S2, note="bias (start, 02-SIM-1)")
R("R212", "100", "Q2C_S", G, S2, note="source resistor (start)")
C("C214", "100p", "Q2C_S", G, S2, note="source bypass")
L("L203", "47n", "Q2C_D", "+3V3_VCO", S2, note="drain choke; part of the match (02-SIM-1)")
C("C215", "100p", "+3V3_VCO", G, S2, note="LO stage decoupling")
C("C216", "10n", "+3V3_VCO", G, S2, note="LO stage decoupling")
L("L204", "33n", "Q2C_D", "LO_M", S2, note="L-match series (PRD 02 §3.2 hand value 35 nH)")
C("C217", "0.8p", "Q2C_D", G, S2, note="L-match shunt (PRD 02 §3.2)")
C("C218", "100p", "LO_M", "LO_OUT", S2, note="DC block to RP_02_LO")
R("R213", "180", "LO_OUT", "RF_FB", S2, prd="R_tap", note="PLL tap, value from 01-EM-1 (hand estimate 180 ohm)")
part("U3", "LDO5", "LP5907-2.8", {"1": "+3V3_VCO", "2": G, "3": "+3V3_VCO", "4": None, "5": "+2V8_VCO"},
     "Package_TO_SOT_SMD:SOT-23-5", S2, mpn="TI LP5907MFX-2.8/NOPB", prd="U3", note="+2.8 V VCO")
C("C219", "1u", "+3V3_VCO", G, S2, note="LDO input")
C("C220", "1u", "+2V8_VCO", G, S2, note="LDO output")

# --- 03 digital IF modulator (PRD 03) --------------------------------------------------------------------------------
part("U10", "BUF1G", "74LVC1G34", {"1": None, "2": "STREAM_B", "3": G, "4": "IF_DRV", "5": "+3V3_VCO"},
     "Package_TO_SOT_SMD:SOT-353_SC-70-5", S3, mpn="Nexperia 74LVC1G34GW,125", prd="U10", note="IF buffer")
C("C301", "100n", "+3V3_VCO", G, S3, note="U10 decoupling (PRD 03 §3)")
C("C302", "10p", "+3V3_VCO", G, S3, note="U10 decoupling (PRD 03 §3)")
L("L10", "2.2u", "IF_DRV", "IF_A", S3, size="0805", mpn="Coilcraft 0805CS-222XGRC", prd="L10", note="IF filter series")
C("C10", "47p", "IF_A", "IF", S3, mpn="Murata GRM1555C1H470JA01D", prd="C10", note="IF filter series")
L("L11", "100n", "IF", G, S3, size="0603", mpn="Coilcraft 0603CS-R10XGRW", prd="L11", note="IF filter shunt")
C("C11", "1000p", "IF", G, S3, mpn="Murata GRM1555C1H102JA01D", prd="C11", note="IF filter shunt")
part("MX1", "MCA1", "MCA1-24LH+", {"10": "LO_OUT", "3": "IF", "5": "RF_MIX", "1": G, "2": G, "4": G, "6": G, "7": G,
                                    "8": G, "9": G}, "tx915:MiniCircuits_DZ885", S3, mpn="Mini-Circuits MCA1-24LH+",
     prd="MX1", note="MAC-24LH+ fits the same land pattern")

# --- 04 SAWs (PRD 04); the driver is inside the PA block -------------------------------------------------------------
part("FL1", "SAW", "SF2098H", {"1": "RF_MIX", "3": "SAW_MID", "2": G, "4": G}, "tx915:RFM_SM2016-4", S4,
     mpn="RFMi SF2098H", prd="FL1")
part("FL2", "SAW", "SF2098H", {"1": "SAW_MID", "3": "SAW_OUT", "2": G, "4": G}, "tx915:RFM_SM2016-4", S4,
     mpn="RFMi SF2098H", prd="FL2")

# --- PA block: the rigid unit units/pa_block.kicad_pcb (pa_unit.py, the field model of record), placed whole by
# gen_board.py with pa_unit.place(); its parts with the refs, values and pad nets of units/pa_block.json (values as the
# unit's footprints carry them, for schematic parity)
PA_UNIT = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "units", "pa_block.json")))
PA_SYM = {"Q5": "EPC2038", "U8": "GRF2013", "J1": "UFL"}
PA_MPN = {"Q5": "EPC EPC2038", "U8": "Guerrilla RF GRF2013", "J1": "Hirose U.FL-R-SMT-1(10)"}
for _p in PA_UNIT["parts"]:
    _sym = PA_SYM.get(_p["ref"], _p["ref"][0])
    part(_p["ref"], _sym, _p["value"], _p["pads"], _p["footprint"], PA, mpn=PA_MPN.get(_p["ref"], ""),
         note=f"PA block unit: {_p['model']} of the field model (src/geometry/final_stage.py layout())")
PA_REFS = {_p["ref"] for _p in PA_UNIT["parts"]}

# --- 06 power and bias (PRD 06) --------------------------------------------------------------------------------------
part("J3", "CONN2", "cell", {"1": "V_CELL", "2": G}, "tx915:PADS_CELL_2x3mm", S6, note="Li-ion cell wire pads (no part)")
part("U9", "TPS63070", "TPS63070", {"1": "VRM_PS", "2": "VRM_PG", "3": "VAUX", "4": G, "5": "VRM_FB", "6": G,
                                    "7": "V_PA_RAW", "8": "V_PA_RAW", "9": "VRM_L2", "10": G, "11": "VRM_L1",
                                    "12": "V_CELL", "13": "V_CELL", "14": "VRM_ENI", "15": G},
     "tx915:TI_RNM0015A_VQFN-HR-15", S6, mpn="TI TPS63070RNMR", prd="U9", note="VRM, 8.643 V, forced PWM (PS/SYNC to ground)")
L("L601", "1.5u", "VRM_L1", "VRM_L2", S6, size="XFL4020", note="XFL4020-152ME class (PRD 06 §2), not selected")
C("C601", "10u", "V_CELL", G, S6, size="0805", note="VRM input (PRD 06 §2)")
C("C602", "10u", "V_CELL", G, S6, size="0805", note="VRM input (PRD 06 §2)")
C("C603", "100n", "V_CELL", G, S6, note="VRM input")
C("C604", "100n", "VAUX", G, S6, note="VAUX (PRD 06 §2)")
for k in range(4):
    C(f"C60{5 + k}", "22u 16V", "V_PA_RAW", G, S6, size="1206", note="VRM output, 4 x 22 uF (PRD 06 §2)")
R("R601", "100k", "V_PA_RAW", "VRM_FB", S6, size="0603", mpn="Vishay TNPW0603100KBEEA", note="feedback 0.1 % thin film: 0.8 V x (1 + 100/10.2) = 8.643 V")
R("R602", "10.2k", "VRM_FB", G, S6, size="0603", mpn="Vishay TNPW060310K2BEEA", note="feedback 0.1 % thin film, set-point 8.643 V")
R("R605", "270k", "V_CELL", "VRM_ENI", S6, note="EN divider: VRM held off below about 3.0 V (start)")
R("R606", "100k", "VRM_ENI", G, S6, note="EN divider (start)")
R("R607", "1k", "VRM_EN", "VRM_ENI", S6, note="MCU pulls EN low to turn the VRM off (start; PRD 06 open)")
R("R608", "100k", "+2V8_DIG", "VRM_PG", S6, note="VRM PG pull-up (PRD 06 §2)")
R("R623", "100k", "V_CELL", "VRM_PS", S6, size="0603", note="PS/SYNC tied high: power save (PRD 06 §2.1); VRM_EN passes between its pads to the EN pin")
part("D2", "D", "MMSZ5239B", {"1": "V_PA_RAW", "2": G}, "Diode_SMD:D_SOD-123", S6, mpn="Vishay MMSZ5239B-G3-08",
     prd="D2", note="9.1 V backstop (SYS-8)")
L("L602", "1u", "V_PA_RAW", "V_PA_F", S6, size="2016", note="post-filter (PRD 06 §2), not selected")
C("C610", "22u 16V", "V_PA_F", G, S6, size="1206", note="post-filter (PRD 06 §2)")
R("R609", "1", "V_PA_F", "V_PA", S6, size="0805", note="quiescent-current sense (PRD 06 §3)")
R("R610", "0", "V_PA_F", "V_PA", S6, size="0805", dnp=True, note="sense short, fitted after calibration (PRD 06 §3)")
part("U14", "CSA", "current-sense amp", {"1": "IDQ_SENSE", "2": G, "3": "V_PA_FK", "4": "V_PA", "5": "+3V3_PA_B"},
     "Package_TO_SOT_SMD:SOT-23-5", S6, note="not selected (PRD 06 §9.5); gain 100 start")
C("C611", "100n", "+3V3_PA_B", G, S6, note="U14 decoupling")
part("U7", "LDO5", "BD50FA1MG", {"1": "V_PA_F", "2": G, "3": "V_PA_F", "4": None, "5": "+5V0_VP"},
     "Package_TO_SOT_SMD:SOT-23-5", S6, mpn="ROHM BD50FA1MG-MTR", prd="U7", note="+5.0 V VP, SSOP5")
C("C612", "1u 25V", "V_PA_F", G, S6, size="0603", note="U7 input")
C("C613", "1u", "+5V0_VP", G, S6, size="0603", note="U7 output")
R("R611", "300k", "V_PA", "VPA_SENSE", S6, note="V_PA 0-10 V to 0-2.5 V (PRD 07 §1)")
R("R612", "100k", "VPA_SENSE", G, S6, note="V_PA divider")
C("C614", "10n", "VPA_SENSE", G, S6, note="ADC filter")
R("R613", "68k", "V_CELL", "VCELL_SENSE_B", S6, note="V_CELL to 0-2.5 V (PRD 07 §1)")
R("R614", "100k", "VCELL_SENSE_B", G, S6, note="V_CELL divider")
C("C615", "10n", "VCELL_SENSE_B", G, S6, note="ADC filter")
part("U2", "TPS63070", "TPS63070", {"1": "BUCK_PS", "2": None, "3": "BUCK_VAUX", "4": G, "5": "BUCK_FB", "6": G,
                                    "7": "+3V3_BUCK", "8": "+3V3_BUCK", "9": "BUCK_L2", "10": G, "11": "BUCK_L1",
                                    "12": "V_CELL", "13": "V_CELL", "14": "V_CELL", "15": G},
     "tx915:TI_RNM0015A_VQFN-HR-15", S6, mpn="TI TPS63070RNMR", prd="U2",
     note="+3.3 V RF buck-boost, power-save mode (PS/SYNC high); same parts and layout pattern as the VRM U9")
L("L603", "1.5u", "BUCK_L1", "BUCK_L2", S6, size="XFL4020", note="XFL4020-152ME class, the same part as L601 (PRD 06 §2), not selected")
C("C616", "10u", "V_CELL", G, S6, size="0805", note="U2 input, as C601")
C("C617", "10u", "V_CELL", G, S6, size="0805", note="U2 input, as C602")
C("C628", "100n", "V_CELL", G, S6, note="U2 input, as C603")
C("C629", "100n", "BUCK_VAUX", G, S6, note="U2 VAUX, as C604")
for k in range(4):
    C(f"C63{k}", "22u 16V", "+3V3_BUCK", G, S6, size="1206", note="U2 output, 4 x 22 uF, as C605-C608")
R("R615", "316k", "+3V3_BUCK", "BUCK_FB", S6, mpn="Panasonic ERJ-2RKF3163X", note="feedback 1 % (PRD 06): 0.8 V x (1 + 316/100) = 3.328 V")
R("R620", "100k", "BUCK_FB", G, S6, mpn="Panasonic ERJ-2RKF1003X", note="feedback 1 % (PRD 06)")
R("R621", "100k", "V_CELL", "BUCK_PS", S6, note="PS/SYNC pulled high: power-save mode (TI: 1 kohm to 1 Mohm)")
L("L604", "1u", "+3V3_BUCK", "+3V3_RF", S6, size="2016", note="post-filter (PRD 06 §1), not selected")
C("C618", "10u", "+3V3_RF", G, S6, size="0805", note="post-filter (PRD 06 §1)")
part("U4", "LDO5", "LP5907-2.8", {"1": "+3V3_VCO", "2": G, "3": "+3V3_VCO", "4": None, "5": "+2V8_SYN"},
     "Package_TO_SOT_SMD:SOT-23-5", S6, mpn="TI LP5907MFX-2.8/NOPB", prd="U4", note="+2.8 V SYN")
C("C619", "1u", "+3V3_VCO", G, S6, note="LDO input")
R("RJ1", "0", "+3V3_IF", "+3V3_RF", S6, size="1206", mpn="Yageo RC1206JR-070RL",
  note="crossing jumper: +3.3 V RF from U2 / U5 to the IF, PLL and PA side; VRM_PG and VRM_EN pass between its pads")
R("RJ3", "0", "VG_FINAL", "VG_PA", S6, size="1206", mpn="Yageo RC1206JR-070RL",
  note="crossing jumper: VG_FINAL into the PA block's west edge; the RF input SAW_OUT passes between its pads")
R("RJ4", "0", "+3V3_IF", "+3V3_PA", S6, size="1206", mpn="Yageo RC1206JR-070RL",
  note="crossing jumper: +3.3 V to the PA block's driver pad and U14; IDQ_SENSE and VPA_SENSE pass between its pads")
R("RJ14", "0", "+3V3_VCO", "+3V3_IF", S6, size="1206", mpn="Yageo RC1206JR-070RL",
  note="crossing jumper: +3.3 V west to the PLL's LDO U4, the IF buffer U10 and the VCO can; VG_TRIM, DRV_TRIM, IDQ_SENSE, STREAM and VPA_SENSE pass between its pads")
R("RJ7", "0", "PLL_CLK", "PLL_CLK_B", S6, size="0603", mpn="Yageo RC0603JR-070RL",
  note="crossing jumper: PLL_CLK into the PLL's pin 11 over REF_MCU (REF_MCU can only be PH0, below the PLL lines)")
R("RJ8", "0", "VCELL_SENSE", "VCELL_SENSE_B", S6, size="1206", mpn="Yageo RC1206JR-070RL",
  note="crossing jumper: VCELL_SENSE east to its divider over VRM_PG, VRM_EN and +3V3_RF")
R("RJ9", "0", "STREAM", "STREAM_B", S6, size="1206", mpn="Yageo RC1206JR-070RL",
  note="crossing jumper: STREAM west to U10 over VG_TRIM, DRV_TRIM and IDQ_SENSE")
R("RJ10", "0", "+5V0_VP", "+5V0_VP_B", S6, size="1206", mpn="Yageo RC1206JR-070RL",
  note="crossing jumper: +5.0 V VP from U7 to the gate buffer U12 and the PLL's VP filter R102 over VG_TRIM, DRV_TRIM, IDQ_SENSE, STREAM and VPA_SENSE")
R("RJ11", "0", "+3V3_PA", "+3V3_PA_B", S6, size="1206", mpn="Yageo RC1206JR-070RL",
  note="crossing jumper: U14's +3.3 V supply over VPA_SENSE and IDQ_SENSE")
R("RJ12", "0", "V_PA_F", "V_PA_FK", S6, size="0603", mpn="Yageo RC0603JR-070RL",
  note="crossing jumper: U14's Kelvin line to the shunt's V_PA_F end over the V_PA run from the shunt to the PA block")
C("C620", "1u", "+2V8_SYN", G, S6, note="LDO output")
part("U5", "LDO5", "LP5907-2.8", {"1": "+3V3_RF", "2": G, "3": "+3V3_RF", "4": None, "5": "+2V8_DIG"},
     "Package_TO_SOT_SMD:SOT-23-5", S6, mpn="TI LP5907MFX-2.8/NOPB", prd="U5", note="+2.8 V DIG")
C("C621", "1u", "+3V3_RF", G, S6, note="LDO input")
C("C622", "1u", "+2V8_DIG", G, S6, note="LDO output")
# bias (PRD 06 §3)
part("U12", "OPAMP", "op-amp", {"1": "VG_BUF", "2": G, "3": "VG_TRIM", "4": "VG_FB", "5": "+5V0_VP_B"},
     "Package_TO_SOT_SMD:SOT-23-5", S6, note="x1.25 gate-bias buffer on +5.0 V VP (PRD 06 §3); not selected")
C("C624", "100n", "+5V0_VP_B", G, S6, note="U12 decoupling")
R("R616", "2.49k", "VG_BUF", "VG_FB", S6, note="gain 1.25")
R("R617", "10k", "VG_FB", G, S6, note="gain 1.25")
R("R618", "1k", "VG_BUF", "VG_FINAL", S6, note="gate filter 1 kohm / 1 nF (PRD 06 §3)")
C("C625", "1n", "VG_FINAL", G, S6, note="gate filter 1 kohm / 1 nF (PRD 06 §3)")
R("R619", "100k", "VG_FINAL", G, S6, note="gate pull-down 100 kohm (PRD 06 §3)")
R("R622", "100k", "VG_TRIM", G, S6, note="pull-down at the DAC output: gate off while the MCU is in reset (PRD 06 §3)")

# --- 07 MCU (PRD 07); pin assignment proposed by this layout (task 07-DAT-1 is open) ----------------------------------
MCU = {"1": "+2V8_DIG", "2": "MUXOUT", "3": "PLL_LE", "4": "PLL_DATA", "5": "REF_MCU", "6": "PLL_CLK", "7": "NRST",
       "8": G, "9": "+2V8_DIG", "10": None, "11": None, "12": None,
       "13": None, "14": "VG_TRIM", "15": "DRV_TRIM", "16": "VPA_SENSE", "17": "STREAM", "18": "IDQ_SENSE",
       "19": "VCELL_SENSE", "20": "SMPS_LX", "21": "+2V8_DIG", "22": G, "23": "VDD11", "24": G,
       "25": "+2V8_DIG", "26": None, "27": None, "28": None, "29": "VRM_PG", "30": "VRM_EN", "31": None,
       "32": None, "33": None, "34": "SWDIO", "35": G, "36": "+2V8_DIG",
       "37": "SWCLK", "38": "VID_CS", "39": "VID_CLK", "40": "VID_MISO", "41": "VID_MOSI", "42": "UART_TX",
       "43": "UART_RX", "44": G, "45": "VID_READY", "46": "VDD11", "47": G, "48": "+2V8_DIG"}
part("U6", "STM32U545CETxQ", "STM32U545CET6Q", MCU, "Package_QFP:LQFP-48_7x7mm_P0.5mm", S7, mpn="ST STM32U545CET6Q",
     prd="U6", note="pin assignment by this layout (07-DAT-1 open)")
C("C701", "100n", "+2V8_DIG", G, S7, note="VDD pin 25")
C("C702", "100n", "+2V8_DIG", G, S7, note="VDD pin 36")
C("C703", "100n", "+2V8_DIG", G, S7, note="VDD pin 48, VBAT pin 1")
C("C704", "100n", "+2V8_DIG", G, S7, note="VDDA pin 9")
C("C706", "4.7u", "+2V8_DIG", G, S7, size="0603", note="bulk")
C("C707", "10u", "+2V8_DIG", G, S7, size="0805", note="VDDSMPS (DS14216)")
L("L701", "2.2u", "SMPS_LX", "VDD11", S7, size="2016", note="SMPS inductor (DS14216), not selected")
C("C708", "2.2u", "VDD11", G, S7, note="VDD11 pin 23 (DS14216)")
C("C709", "2.2u", "VDD11", G, S7, note="VDD11 (DS14216); at L701 with C708, pin 46 is reached under the body")
C("C710", "100n", "NRST", G, S7, note="reset")
part("J5", "CONN11", "video MCU, UART, SWD", {"1": "+2V8_DIG", "2": G, "3": "VID_READY", "4": "UART_RX",
                                              "5": "UART_TX", "6": "VID_MOSI", "7": "VID_MISO", "8": "VID_CLK",
                                              "9": "VID_CS", "10": "SWCLK", "11": "SWDIO"},
     "tx915:PADS_1x11_P1.27mm", S7, note="video MCU SPI (PRD 07 §1.1), test UART (07-HIL) and SWD: wire / pogo pads (no part)")

POWER_FLAGS = ["GND", "V_CELL", "+3V3_RF", "+3V3_IF", "+3V3_VCO", "+3V3_PA", "+3V3_PA_B", "+5V0_VP_B", "VP_PLL", "V_PA_F", "V_PA", "VDD11", "SMPS_LX"]


def nets():
    out = {}
    for p in PARTS:
        for pin, n in p["nets"].items():
            if n:
                out.setdefault(n, []).append((p["ref"], pin))
    return out


if __name__ == "__main__":
    n = nets()
    print(len(PARTS), "parts,", len(n), "nets")
    for k, v in sorted(n.items()):
        if len(v) < 2:
            print("single-pin net:", k, v)
