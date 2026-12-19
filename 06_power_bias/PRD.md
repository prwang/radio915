# PRD 06 — Power: TPS63070 VRM, low-voltage rails and bias (single Li-ion cell)

**Read first:** `00_system/PRD.md`. Prototype programs: `src/prototypes/vrm_spec.py` and `src/prototypes/efficiency_budget.py` (outputs in `src/prototypes/results/`).
**Principle:** only the final's drain current (and 0.5 mA for the charge-pump supply) goes through the VRM. Every other stage runs from the cell through a buck and LDOs, so the VRM's loss applies to nothing else.

## 1. Rails

| Rail | Voltage | Source | Loads | Load in TX | Regulator |
|---|---|---|---|---|---|
| V_CELL | 3.0–4.2 V | Li-ion cell | VRM, buck | — | Pack protection |
| V_PA | 8.28 V (8.05–8.68 V with tolerance) | VRM from V_CELL | Stage 05 drain (EPC2038, through the printed LF feed loop); the +5.0 V VP LDO | 106–121 mA | **TI TPS63070** (§2) |
| +5.0 V VP | 5.0 V | LDO from V_PA | ADF4106 charge-pump supply VP (its range ends at 5.5 V, so it cannot take V_PA directly) | 0.5 mA load + 0.45 mA regulator quiescent | **ROHM BD50FA1MG-MTR** (5.0 V fixed, input to 25 V, SSOP5; DigiKey attributes: quiescent 450 µA; 4,696 in stock, Active); 100 Ω + 10 µF at the VP pin. The quiescent current is in `efficiency_budget.py` |
| +3.0 V RF | 3.0 V | Buck from V_CELL | Stage 02 LO stage (3.2 mA), stage 03 IF buffer U10 (10.2 mA, 30.6 mW), stage 04 driver U8 (25 mA at the design point, 15–40 mA by calibration and temperature) | 38 mA typical, 28–53 mA; plus the 2.8 V rails behind it (about 27 mA counted, and the MCU's 7.4 mA) | **TI TPS62842DGRR** (1.8–6.5 V input, 750 mA, HVSSOP-8; Mouser: 5,189 in stock, Active). Output set to 3.0 V by the VSET resistor (TI SLVSEC6 table, 2.4–3.6 V range in 100 mV steps for this version); MODE pin tied high for forced PWM; this version has no STOP pin. 100 % duty near an empty cell and the efficiency at 40–80 mA are to be read from the datasheet (06-CHK-2). LC post-filter 1 µH + 10 µF |
| +2.8 V VCO | 2.8 V | LDO from +3.0 V | VCO (6 mA) + cascode (4 mA) | 10 mA | **TI LP5907MFX-2.8/NOPB** (250 mA, SOT-23-5, input to 5.5 V; DigiKey: 70,914 in stock, Active). Dropout at 0.2 V headroom and output noise to be read from its datasheet (06-CHK-3) |
| +2.8 V SYN | 2.8 V | LDO from +3.0 V | ADF4106 (AVDD/DVDD 2.7–3.3 V), TCXO, bias references | 17 mA | TI LP5907MFX-2.8/NOPB |
| +2.8 V DIG | 2.8 V | LDO from +3.0 V | STM32U545CET6Q: supply and I/O on this rail; its core from its internal step-down converter (2.2 µH, 10 µF and 2 × 2.2 µF, ST DS14216), at 1.2 V (voltage range 1, needed above 110 MHz) | 7.35 mA typical at 160 MHz, peripherals off, with the converter (DS14216 Table 40); 13.0 mA with the core on its linear regulator instead. The video MCU is not on this rail; excluded from the efficiency target (00 §1) | TI LP5907MFX-2.8/NOPB |

Load figures are the design targets used in `efficiency_budget.py`.

## 2. VRM: TI TPS63070

Datasheet facts (SLVSC58B): buck-boost, V_IN 2.0–16 V once started (3.0 V needed to start while V_OUT < 3.0 V), V_OUT 2.5–9 V, 2 A; V_FB 0.8 V, ±1 % in forced PWM (PS/SYNC low), −1/+3 % in power-save mode (PS/SYNC high); f_SW 2.1 / 2.4 / 2.7 MHz, external sync 2.1–2.8 MHz; power-save below about 650 mA of inductor current; start delay 70 µs, soft start 850 µs in boost mode; open-drain PG at 96 % rising, 92 % falling; precise EN (0.8 V rising, 0.7 V falling); no output discharge on this variant; load disconnect in shutdown; switch on-resistances 50 mΩ (buck high side), 80 mΩ (boost low side), 40 mΩ (boost high side); inductor 1.5 µH; output capacitance 15–470 µF; power-save ripple about 50 mV p-p with 22 µF effective; VQFN 2.5 × 3 mm. TI offers an unencrypted PSpice transient model.

Design values. Source: `vrm_spec.py` → `results/vrm_spec.txt` (tolerance stack in `epc2038_sizing.py`).

| Item | Design value | Derivation |
|---|---|---|
| Set-point | 8.28 V; feedback divider R1 = 187 kΩ, R2 = 20.0 kΩ (8.280 V, 40 µA) | V_PA = 0.8 V × (1 + R1/R2) |
| Window, 1 % resistors | 8.05–8.51 V forced PWM; 8.05–8.68 V power save | Feedback accuracy + worst-case divider error (±1.8 % at this ratio) |
| Lower margin | +8 mV over the stage-05 sizing corner (8.04 V) | The load line gives +28.0 dBm at 8.04 V with the maximum R_DS(on) if the gate is driven to 5 V; at the design drive the output is set by the drive (PRD 05 §4.1) |
| Upper margin | 322 mV below 9.0 V, for ripple and turn-off overshoot | 9 V is the end of the TPS63070 output range, not a transistor limit (the EPC2038 is rated 100 V). Its absolute maximum output voltage must be read from the datasheet (06-CHK-1) |
| Output power across the window | At the design drive (±1.45 V at the gate), typical curves: +27.83 / +28.00 / +28.18 / +28.29 dBm at 8.05 / 8.28 / 8.51 / 8.68 V. Fully driven it saturates at +28.9 to +29.5 dBm | `final_stage_drive.py`; the load-line figures of `epc2038_sizing.py` assume a fully driven gate |
| Operating region | Always boosting: V_CELL ≤ 4.2 V < V_PA | — |
| Inductor current at 121 mA out | 370 / 300 / 264 mA at V_CELL 3.0 / 3.7 / 4.2 V | Below the power-save threshold: the part runs power-save unless PS/SYNC is low |
| Conduction loss | 17.8 / 11.4 / 8.7 mW (1.8 / 1.1 / 0.9 % of the output) | On-resistances + 14.4 mΩ inductor; switching loss is not published |
| Efficiency | **86.5 % at a 3.0 V cell, 88.2 % at 3.7 V, 89.2 % at 4.2 V**, at 100–120 mA | Read on 11 December 2026 from TI datasheet SLVSC58B Figure 13 (V_OUT = 9 V, PS/SYNC low, 25 °C, TI's 1.5 µH inductor). The plot is a small bitmap: ±1 point. V_OUT = 8.28 V lies between Figure 11 (7 V) and Figure 13; the 9 V figure is the lower one. Forced PWM (Figure 14) was not read. Task 06-MEAS-1 confirms it with the chosen inductor |
| Mode in TX | Default forced PWM (PS/SYNC low, or an external 2.1–2.8 MHz clock); power save is the alternative | Decide on measured efficiency and spectrum (task 06-MEAS-1) |
| Inductor | 1.5 µH, I_sat ≥ 3 A, low DCR (datasheet example XFL4020-152ME, 14.4 mΩ) | Datasheet |
| Output capacitors | 4 × 22 µF X7R, ≥ 16 V rated (66 µF effective assumed; the DC-bias derating at 8.3 V must be confirmed) | ΔV = I·t/C: 37–91 mV for a 121 mA release and a 20–50 µs response |
| Input capacitors | 2 × 10 µF + 100 nF on VAUX | Datasheet |
| Post-filter to the stage-05 feed | 1 µH (≥ 0.5 A, low DCR) + 22 µF | Ripple ≤ 20 mV peak at the feed: −57 dBc AM sidebands; 8 mV gives −65 dBc |
| Enable / UVLO | EN from the MCU through a divider that also holds the VRM off below V_CELL ≈ 3.0 V rising | Start-up needs ≥ 3.0 V |
| Power good | PG pulled up to +2.8 V DIG; gates the PLL lock wait and `PA_EN` | 96 % of the set-point |
| Set-point trim (optional) | 1.2 MΩ from a filtered MCU PWM output (0–2.8 V) into FB: +125 / −312 mV | Calibrates output power; firmware keeps V_PA ≤ 8.8 V |
| Backstop | **Vishay MMSZ5239B-G3-08** (9.1 V, 0.5 W, 5 %, SOD-123; Mouser: 9,058 in stock, Active) at V_PA | SYS-8; protects the converter output and the VP LDO, not the transistor. Its leakage at 8.28 V (5 % low part: 8.65 V knee) must be read from the datasheet and added to the budget if it exceeds 10 µA (06-CHK-1) |

## 3. Bias networks (all positive)

All values are start values.

| Bias | Circuit | Value | Control |
|---|---|---|---|
| Final gate (EPC2038), `VG_FINAL` | MCU DAC (0–2.8 V) through a ×1.25 non-inverting buffer on the +5.0 V VP rail (0–3.5 V), an RC (10 kΩ, 100 nF) and an analog switch; 470 Ω feed to the gate trace (stage 05) | Set per unit for 10 mA of quiescent drain current: 2.33 V on the typical curve, 1.4–3.2 V over the threshold spread (0.8–2.5 V at 0.1 mA). The DAC alone (2.8 V) would not reach a part at the threshold maximum | `PA_EN` from the MCU closes the switch, gated in hardware by PLL lock (MUXOUT) and VRM power good; RC ramp ≈ 10 µs. With the switch open a 10 kΩ pull-down holds the gate at 0 V (the device is normally off) |
| Quiescent-current sense | 1 Ω in the V_PA feed, shorted by a 0 Ω link or a MOSFET after calibration; differential amplifier to an MCU ADC | 10 mV at 10 mA | Used only during the per-unit bias calibration (stage 07) |
| Driver U8 (GRF2013) quiescent current | MCU DAC `DRV_TRIM` through the series resistor into VENABLE (value per the datasheet curves, 04-DAT-1) | 25 mA at the design point; 15–40 mA, set per unit with a temperature term (stage 07) | `PA_EN` gates VENABLE; below 0.2 V is off |
| LO stage (Q2c) | Gate divider from +2.8 V VCO with a source resistor, run into saturation | 3.2 mA (start value, PRD 02 task 02-SIM-1) | Enabled with the rail |
| VCO, cascode | Emitter resistor and base divider from +2.8 V VCO | 6 mA + 4 mA | Enabled with the rail |
| Charge pump VP | +5.0 V VP LDO from V_PA, 100 Ω and 10 µF at the pin | 5.0 V | Needs the VRM on before lock |

**Turn-on order:** VRM enable → power good (about 1 ms) → program the PLL → lock → `PA_EN` (final gate bias and the driver's VENABLE pin) → drive ramp. Turn-off in reverse; the VRM may stay on between packets. No part depends on this order for protection: the final is normally off with its gate at 0 V, and its drain rating is far above V_PA. After the VRM is disabled, V_PA decays through its loads (no output discharge).

## 4. Efficiency budget

Source: `efficiency_budget.py` → `results/efficiency_budget.txt`.

- The driver is one class A gain block (GRF2013, stage 04) and there is no pre-driver; the level it needs comes from the diode mixer of stage 03, switched by the IF current of a logic buffer, with the LO at +6 dBm. A class A block needs more current the more drive the final asks for, so the overhead follows the drive.
- The operating points of the final come from `final_stage_drive.py` (harmonic balance on the EPC2038 datasheet curves, PRD 05 §4.1).
- VRM efficiency is read from TI's curve (§2): 86.5 / 88.2 / 89.2 % at a 3.0 / 3.7 / 4.2 V cell.
- Fixed overhead (everything except the final and its driver): 2.8 V loads 76 mW → 90 mW from the cell; LO stage 9.7 mW → 10.8 mW; IF buffer 30.6 mW → 34.0 mW (both from `results/digital_if_chain.json`); charge-pump supply 7.9 mW from V_PA → 9.3 mW; 2 mW direct: **146 mW**.

| Operating point (+28.0 dBm, typical curves) | Drain efficiency | Drive | Driver | Overhead | Battery-to-RF at a 3.0 / 3.7 / 4.2 V cell | VRM needed for 50 % |
|---|---|---|---|---|---|---|
| **Design point: 8.28 V, board 25 °C, 10 mA** | 75.5 % | 25.7 mW | 76 mW, 25 mA | 231 mW | **50.3 / 51.1 / 51.6 %** | 85.9 % |
| Board 60 °C | 74.8 % | 31.1 mW | 92 mW, 31 mA | 248 mW | 49.2 / 50.0 / 50.5 % | 88.2 % |
| Board 60 °C, V_PA 8.05 V | 76.5 % | 34.7 mW | 103 mW, 34 mA | 260 mW | 49.7 / 50.5 / 50.9 % | 87.2 % |
| Board −20 °C | 76.2 % | 21.7 mW | 64 mW, 21 mA | 217 mW | 51.2 / 52.1 / 52.5 % | 84.0 % |
| Quiescent current 2 mA, 25 °C | 77.2 % | 34.1 mW | 101 mW, 34 mA | 258 mW | 50.1 / 50.9 / 51.4 % | 86.2 % |
| Quiescent current 30 mA, 25 °C | 72.8 % | 19.8 mW | 58 mW, 19 mA | 211 mW | 49.6 / 50.4 / 50.9 % | 87.4 % |
| Class B fallback (3f not tuned, 68 %), 3.7 V cell | 68 % | 25.7 mW | 76 mW | 231 mW | 46.9 % (fails) | — |
| Limit case: R_DS(on) 3.3 Ω and C_ISS 8.4 pF together, 25 °C | 74.2 % | 47–54 mW | 140–160 mW | 302–324 mW | 46.2–48.1 % (fails) | 93.8–96.0 % |

- **Design point: 51.1 % at a 3.7 V cell, 50.3 % at 3.0 V, 51.6 % at 4.2 V**, with the 0.25 dB allowance for the output network. Break-even: drain efficiency × VRM efficiency ≥ 64.8 %, which is 73.5 % drain efficiency at an 88.2 % VRM against a computed 75.5 %. With the board at 60 °C and the cell at 3.0 V the estimate is 49.2 %: the requirement is met at room temperature with 0.3 to 1.6 points of margin and is not met hot with an empty cell. With the output network's computed loss (0.21 dB) the design point is 51.5 % and 50.7 %.
- The limit case is not a measured part. It stacks two datasheet maxima and assumes how such a part's transfer curve looks (PRD 05 §4.1). If parts like that ship, they miss 50 % and need more drive than the stage-04 driver gives on 3.0 V.
- Assumptions still in the budget: buck 90 % (TPS62842 at about 40 mA and 3.0 V out: to be read from TI's efficiency curves, 06-CHK-2; one point of buck efficiency moves the overhead by 2.5 mW, which is 0.10 points of battery-to-RF efficiency, so with 0.3 points in hand at a 3.0 V cell the buck must reach 87 %); driver 34 % at +15.5 dBm with output proportional to its quiescent current (04-DAT-1); LO stage +6.3 dBm at 44 % (02-SIM-1); IF buffer 30.6 mW from the 74LVC1G34 data sheet and the ring model (03-MEAS-1); source inductance of the final 0.25 nH; the static device model. The MCU is excluded: the STM32U545 takes about 21 mW on +2.8 V DIG, 24 mW from the cell (`efficiency_budget.py`).

## 5. Layout

- TPS63070 per the datasheet layout: input and output capacitors tight to the pins, inductor adjacent, PGND return short. Place it and the buck ≥ 20 mm from the VCO can and the PLL. Nothing switched routes under an RF stage.
- V_PA runs along the board edge to the stage-05 feed through the LC post-filter.
- Second-stage LC on the buck output before the LDOs.

## 6. Tasks

1. **06-SIM-1, VRM efficiency.** Digitise TI's efficiency curves nearest to this point (V_OUT 9 V or the highest published, V_IN 3 V and 4.2 V, 100–150 mA, both modes); if the datasheet has no curve above 5 V out, say so and rely on 06-MEAS-1. Put the values into `efficiency_budget.py` in place of the 85 % assumption, for V_CELL = 3.0 / 3.7 / 4.2 V. Refresh the results file and §4. If the forced-PWM value is below 85 %, state the power-save value and the efficiency the final then needs.
2. **06-SIM-2, V_PA transients.** If TI's transient model is encrypted or will not run in ngspice or Xyce, use an averaged open model of a 2.4 MHz four-switch buck-boost with the datasheet compensation, and say so. Otherwise run TI's PSpice transient model of the TPS63070 (ngspice or Xyce) with this stage's L, C and the stage-05 load stepping 0 ↔ 121 mA, in both modes: overshoot at turn-off, dip at turn-on, soft start, PG timing. Confirm SYS-8 and size the output capacitors.
3. **06-SIM-3, spur budget.** Ripple at the drain feed in forced PWM (2.4 MHz and its tolerance band 2.1–2.7 MHz) and in power-save mode (burst frequency versus load) → AM sidebands on the carrier; coupling into the +2.8 V VCO rail through the LDO's PSRR. Check carriers at 903 and 927 MHz, where a ±2.4 MHz spur lands outside the band. Add the STM32U545's step-down converter (its switching frequency from DS14216): its current pulses on +2.8 V DIG reach the +3.0 V RF rail through the DIG LDO, and ripple on +3.0 V RF at the IF buffer U10 is amplitude noise on the IF. If it shows on the carrier, firmware switches the core to its linear regulator while transmitting (5.6 mA more, PRD 07).
4. **06-EM-1, feed check (with stage 05).** The V_PA island, its bypass capacitors and the post-filter at the cold end of the printed LF feed loop must not change Z at `RP_05_PAD` by more than 1 %.
5. **06-MEAS-1 (bench, prepared by the agent).** Test plan for the first board: VRM efficiency at 90 / 110 / 130 mA and V_CELL 3.0 / 3.7 / 4.2 V in both modes; V_PA accuracy; turn-off overshoot; spectrum with each mode.

## 7. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 06-1 | Overhead from the cell (everything except the final), TX, V_CELL 3.7 V | ≤ 231 mW at the design point (driver at 25 mA); ≤ 260 mW with the board at 60 °C and V_PA at its minimum (the budget's own figures) |
| 06-2 | V_PA in regulation, both modes, 1 % resistors | 8.05–8.68 V |
| 06-3 | V_PA in all states incl. soft start and turn-off overshoot (06-SIM-2) | ≤ 9.0 V |
| 06-4 | VRM efficiency at 105–110 mA, 8.28 V, chosen mode | ≥ 86 % at V_CELL 3.0 V; ≥ 88 % at 3.7 V |
| 06-5 | Ripple at the stage-05 feed | ≤ 20 mV peak |
| 06-6 | Ripple on +2.8 V VCO | ≤ 20 µV rms (10 kHz–10 MHz) |
| 06-7 | Converter spurs on the carrier | ≤ −50 dBc; out-of-band emissions per 15.247(d) |
| 06-8 | VRM start at V_CELL = 3.0 V with the charge-pump load | PG within 1.5 ms |

## 8. Deliverables

`src/params/stage06.yaml`; `src/circuit/power_tree.py` (promoted from the prototype); `src/circuit/models/tps63070_trans.lib` (TI model) and `src/circuit/vpa_transient.cir`; `src/tests/test_stage06.py`; KiCad sub-sheet; `docs/stage06/REPORT.md`; refreshed `src/prototypes/results/efficiency_budget.txt` and `vrm_spec.txt`.

## 9. Open questions

1. TPS63070 efficiency at 8.28 V out with the chosen inductor and in forced PWM: the budget uses the power-save curve for 9 V out (86.5–89.2 %). Measure both modes (06-MEAS-1). Every point of VRM efficiency is 0.45 points of battery-to-RF efficiency.
2. **06-CHK-1:** the TPS63070 absolute maximum output voltage and its behaviour above 9 V; the BD50FA1MG-M datasheet (quiescent current over load and temperature, dropout, stability with 10 µF); the MMSZ5239B leakage at 8.3–8.8 V.
3. **06-CHK-2:** TPS62842 datasheet: VSET resistor for 3.0 V, efficiency at 40–80 mA from 3.0–4.2 V in forced PWM, behaviour at 100 % duty, switching frequency (for the post-filter and for spurs on the LO).
4. **06-CHK-3:** LP5907 datasheet: dropout at 30 mA (0.2 V of headroom is available), noise and PSRR at the buck's switching frequency.
5. **Not selected yet, so not verified (00 §4.3):** the op-amps (gate-bias buffer, current-sense amplifier), the analog switch, the sense MOSFET, and the inductor and capacitors of the STM32U545's step-down converter. Each needs a part number and a live check before layout.
