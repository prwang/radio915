# PRD 06 — Power: two TI TPS63070 converters (V_PA and +3.3 V RF), LDOs and bias (single Li-ion cell)

**Read first:** `00_system/PRD.md`. Prototype programs: `src/prototypes/vrm_spec.py` and `src/prototypes/efficiency_budget.py` (outputs in `src/prototypes/results/`).
**Principle:** the V_PA converter carries only the final's drain current (and about 1 mA for the charge-pump supply). Every other stage runs from the cell through the second TPS63070, the +3.3 V RF converter, and the 2.8 V LDOs behind it, so the V_PA converter's loss applies to nothing else.

## 1. Rails

| Rail | Voltage | Source | Loads | Load in TX | Regulator |
|---|---|---|---|---|---|
| V_CELL | 3.0–4.2 V | Li-ion cell | Both TPS63070 converters | — | Pack protection |
| V_PA | 8.643 V (8.541–8.745 V with tolerance) | TPS63070 (U9) from V_CELL, forced PWM | Stage 05 drain (EPC2038, through the printed LF feed loop); the +5.0 V VP LDO | 98–105 mA (`epc2038_sizing.py` load line over the window) | **TI TPS63070** in forced PWM (§2.1) |
| +5.0 V VP | 5.0 V | LDO from V_PA | ADF4106 charge-pump supply VP (its range ends at 5.5 V, so it cannot take V_PA directly) | 0.5 mA load + 0.45 mA regulator quiescent | **ROHM BD50FA1MG-MTR** (5.0 V fixed, input to 25 V, SSOP5; DigiKey attributes: quiescent 450 µA; 4,696 in stock, Active); 100 Ω + 10 µF at the VP pin. The quiescent current is in `efficiency_budget.py` |
| +3.3 V RF | 3.328 V | TPS63070 (U2) from V_CELL, power save | Stage 04 driver U8 (its quiescent current, 20–56 mA; 24.1 mA in the budget, its value is PRD 04 task 04-SIM-2), stage 02 LO stage Q2c (+6.3 dBm, 5.3 mA with its drain swing at the 5 V rating), stage 03 IF buffer U10 (11.5 mA, 37.8 mW), the three 2.8 V LDOs (27 mA counted, and the MCU's 7.35 mA) | 67.9 mA at the design point (`efficiency_budget.py`) | **TI TPS63070** in power-save mode (§2.2), divider R1_RF = 316 kΩ, R2_RF = 100 kΩ, 1 % 0402; LC post-filter 1 µH + 10 µF before the LDOs, the driver feed and the IF buffer |
| +2.8 V VCO | 2.8 V | LDO from +3.3 V RF | VCO (6 mA) + cascode (4 mA) | 10 mA | **TI LP5907MFX-2.8/NOPB** (250 mA, SOT-23-5, input to 5.5 V; DigiKey: 70,914 in stock, Active). 0.53 V of headroom; dropout and output noise to be read from its datasheet (06-CHK-3) |
| +2.8 V SYN | 2.8 V | LDO from +3.3 V RF | ADF4106 (AVDD/DVDD 2.7–3.3 V), TCXO, bias references | 17 mA | TI LP5907MFX-2.8/NOPB |
| +2.8 V DIG | 2.8 V | LDO from +3.3 V RF | STM32U545CET6Q: supply and I/O on this rail; its core from its internal step-down converter (2.2 µH, 10 µF and 2 × 2.2 µF, ST DS14216), at 1.2 V (voltage range 1, needed above 110 MHz) | 7.35 mA typical at 160 MHz, peripherals off, with the converter (DS14216 Table 40); 13.0 mA with the core on its linear regulator instead. The video MCU is not on this rail; excluded from the efficiency target (00 §1) | TI LP5907MFX-2.8/NOPB |

Load figures are the design targets used in `efficiency_budget.py`.

## 2. The two TPS63070 converters

Datasheet facts (SLVSC58B): buck-boost, V_IN 2.0–16 V once started (3.0 V needed to start while V_OUT < 3.0 V), V_OUT 2.5–9 V (VOUT pin absolute maximum 12 V), 2 A; V_FB 0.8 V, ±1 % in forced PWM (PS/SYNC low), −1/+3 % in power-save mode (PS/SYNC high); f_SW 2.1 / 2.4 / 2.7 MHz, external sync 2.1–2.8 MHz; power-save below about 650 mA of inductor current; start delay 70 µs, soft start 850 µs in boost mode; open-drain PG at 96 % rising, 92 % falling; precise EN (0.8 V rising, 0.7 V falling); no output discharge on this variant; load disconnect in shutdown; switch on-resistances 50 mΩ (buck high side), 80 mΩ (boost low side), 40 mΩ (boost high side); inductor 1.5 µH; output capacitance 15–470 µF; power-save ripple about 50 mV p-p with 22 µF effective; VQFN 2.5 × 3 mm. TI offers an unencrypted PSpice transient model.

**Start-up at an empty cell.** Both converters need V_CELL ≥ 3.0 V to start while their output is below 3.0 V: a cell below 3.0 V starts neither of them.

### 2.1 V_PA converter (U9), forced PWM

Design values. Source: `vrm_spec.py` → `results/vrm_spec.txt` (tolerance stack in `epc2038_sizing.py`).

| Item | Design value | Derivation |
|---|---|---|
| Mode | **Forced PWM (PS/SYNC low)** whenever the converter feeds the final: the tighter reference accuracy and a fixed switching frequency | The one TX mode of V_PA |
| Set-point | 8.643 V; feedback divider R1 = 100 kΩ, R2 = 10.2 kΩ, 0.1 % thin film 0603 (Vishay TNPW0603100KBEEA, TNPW060310K2BEEA); divider current 78 µA | V_PA = 0.8 V × (1 + R1/R2) |
| Window | 8.541–8.745 V | Reference ±1 % (forced PWM) + divider ±0.18 % = ±1.18 % |
| Lower margin | +1 mV over the stage-05 sizing corner (8.54 V) | The load (R_L = 56.5 Ω) is sized for +28.0 dBm at 8.54 V with the maximum RDS(on) 3.3 Ω (`epc2038_sizing.py`) |
| Upper margin | 255 mV below 9.0 V, for ripple and turn-off overshoot | 9 V is the end of the TPS63070 output range (VOUT pin absolute maximum 12 V), not a transistor limit (the EPC2038 is rated 100 V) |
| Output power across the window | Load line, gate fully driven (`vrm_spec.txt`): +28.00 / +28.10 / +28.21 dBm at 8.54 / 8.64 / 8.75 V with RDS(on) 3.3 Ω; +28.39 / +28.49 / +28.59 dBm with 2.1 Ω. At the design drive the output is set by the drive (PRD 05 §4.1); the output across the window at the design drive and with the driver at 40 mA is task 06-SIM-4 | `vrm_spec.py`, `epc2038_sizing.py` |
| Operating region | Always boosting: V_CELL ≤ 4.2 V < V_PA | — |
| Inductor current at 105 mA out (the window's upper edge) | 336 / 272 / 240 mA at V_CELL 3.0 / 3.7 / 4.2 V | Below 650 mA of inductor current: at this load PS/SYNC low is what holds the converter at its fixed switching frequency |
| Conduction loss | 14.7 / 9.4 / 7.2 mW (1.6 / 1.0 / 0.8 % of the output) | On-resistances + 14.4 mΩ inductor; switching loss is not published |
| Efficiency | **85.5 % at a 3.0 V cell, 86.0 % at 3.7 V, 86.4 % at 4.2 V** at 110 mA (84.6–86.5 / 85.0–87.0 / 85.3–87.5 % over 100–121 mA) | Read on 19 December 2026 from the vector curves of TI datasheet SLVSC58B (revised March 2019) page 21, Figure 14 (V_OUT = 9 V, PWM, PS/SYNC low), 25 °C, TI's 1.5 µH inductor; 3.7 V interpolated between the 3.0 and 4.2 V curves. V_OUT = 8.64 V lies between Figure 12 (7 V) and Figure 14; the 9 V figure is used. Task 06-MEAS-1 confirms it with the chosen inductor |
| Inductor | 1.5 µH, I_sat ≥ 3 A, low DCR: Coilcraft XFL4020-152ME (14.4 mΩ, the datasheet's example) | Datasheet; live stock check open (06-CHK-4) |
| Output capacitors | 4 × 22 µF X7R, ≥ 16 V rated (66 µF effective assumed; the DC-bias derating at 8.6 V must be confirmed) | ΔV = I·t/C: 32–79 mV for a 105 mA release and a 20–50 µs response (`vrm_spec.txt`) |
| Input capacitors | 2 × 10 µF + 100 nF on VAUX | Datasheet |
| Post-filter to the stage-05 feed | 1 µH (≥ 0.5 A, low DCR) + 22 µF | Ripple 20 mV peak at the feed gives −58 dBc AM sidebands; 8 mV gives −66 dBc (`vrm_spec.txt`) |
| Enable / UVLO | EN from the MCU through a divider that also holds the converter off below V_CELL ≈ 3.0 V rising | Start-up needs ≥ 3.0 V |
| Power good | PG pulled up to +2.8 V DIG, read by the MCU (`VRM_PG`); the firmware waits for it before the PLL lock wait and the bias DACs | 96 % of the set-point |
| Set-point trim (optional) | 620 kΩ from a filtered MCU PWM output (0–2.8 V) into FB: +129 / −323 mV, so 8.22–8.87 V over the window; firmware keeps V_PA ≤ 8.8 V (200 mV below 9 V) | Calibrates output power (`vrm_spec.py`) |
| Backstop | **Vishay MMSZ5239B-G3-08** (9.1 V, 0.5 W, 5 %, SOD-123; Mouser: 9,058 in stock, Active) at V_PA | SYS-8; protects the converter output and the VP LDO, not the transistor. A 5 % low part has its nominal knee at 8.65 V, which lies inside the V_PA window (8.54–8.75 V): its current at 8.64 V and over 8.54–8.75 V must be read from the datasheet (06-CHK-1) and added to the budget if it exceeds 10 µA |

### 2.2 +3.3 V RF converter (U2), power save

| Item | Design value | Derivation |
|---|---|---|
| Part | TI TPS63070, the same part and the same 1.5 µH inductor (XFL4020-152ME) as the V_PA converter, with the same input and output capacitors: a copy of the V_PA converter's layout (§5) | One converter type on the board |
| Mode | Power save (PS/SYNC high) | Light load (68 mA) |
| Set-point | 3.328 V; divider R1_RF = 316 kΩ, R2_RF = 100 kΩ, 1 % 0402 (Panasonic ERJ-2RKF3163X, ERJ-2RKF1003X) | 0.8 V × (1 + 316/100) |
| Load | 67.9 mA at the design point: LDO loads 27 mA, LO stage 5.3 mA, IF buffer 11.5 mA, driver 24.1 mA; 224 mW out | `efficiency_budget.py` |
| Operating region | From a 3.0–4.2 V cell to 3.3 V the converter runs in buck mode above about 3.4 V of cell and in its buck-boost region below | `vrm_spec.txt` |
| Efficiency | About **91.7 % at a 3.7 V cell** at 67.9 mA. TI publishes no curve for 3.3 V out; the nearest is the fixed 5 V version, SLVSC58B page 28, Figure 38 (V_OUT 5 V, PFM, 25 °C): at 60 / 90 / 120 mA 90.5 / 91.0 / 91.2 % at a 3.0 V cell and 92.4 / 92.5 / 93.0 % at 4.2 V; Figure 39 (PWM) at 90 mA 88.6 / 90.3 %. The budget interpolates Figure 38 at the rail current and the cell voltage | Figure 38 is boost-mode data; this converter mostly bucks. Task 06-MEAS-1 measures it |
| Post-filter | LC 1 µH + 10 µF on the rail output, before the LDOs and the driver feed | The PFM bursts reach the driver supply directly through L_D (PRD 05 §4.1) and reach the LDOs; their spur budget is 06-SIM-3 |

## 3. Bias networks (all positive)

All values are start values.

| Bias | Circuit | Value | Control |
|---|---|---|---|
| Final gate (EPC2038), `VG_FINAL` | MCU DAC (0–2.8 V, 100 kΩ pull-down at the DAC pin) through a ×1.25 non-inverting rail-to-rail buffer on the +5.0 V VP rail (0–3.5 V), an RC filter (1 kΩ, 1 nF), a 100 kΩ pull-down at the gate feed; 470 Ω feed to the gate trace (stage 05) | Set per unit for 10 mA of quiescent drain current: 2.33 V on the typical curve, 1.4–3.2 V over the threshold spread (0.8–2.5 V at 0.1 mA). The DAC alone (2.8 V) would not reach a part at the threshold maximum | The DAC is the enable: the firmware ramps it from 0 V to the unit's value in about 10 µs to transmit and sets it to 0 V to stop, only after PLL lock and V_PA power good (PRD 07 §3). While the MCU is in reset or VP is off, the two pull-downs hold the gate at 0 V (the device is normally off) |
| Quiescent-current sense | 1 Ω in the V_PA feed, shorted by a 0 Ω link or a MOSFET after calibration; differential amplifier to an MCU ADC | 10 mV at 10 mA | Used only during the per-unit bias calibration (stage 07) |
| Driver U8 (GRF2013) quiescent current | MCU DAC `DRV_TRIM` through the series resistor into VENABLE (value per the datasheet curves, 04-DAT-1) | 24.1 mA at the design point (`output_network_printed.py`); 40 mA hot (firmware temperature term, stage 07); range 20–56 mA, between the GRF2013's measured compression points. At these currents the driver does not reach the gain it needs: PRD 04 task 04-SIM-2 sets them again | The DAC at 0 V is off (below 0.2 V); ramped up to transmit, after lock and power good |
| LO stage (Q2c) | Gate divider from +2.8 V VCO with a source resistor; drain from +3.3 V RF through a choke, swing held to the 5 V rating (328 Ω load); run into saturation | 5.3 mA for +6.3 dBm at 24.3 % (`efficiency_budget.lo_stage`, PRD 02 §2.1; simulated in task 02-SIM-1); the resistor values are a stage-02 task (no program computes them) | Enabled with the rail |
| VCO, cascode | Source resistor and gate divider from +2.8 V VCO | 6 mA + 4 mA | Enabled with the rail |
| Charge pump VP | +5.0 V VP LDO from V_PA, 100 Ω and 10 µF at the pin | 5.0 V | Needs V_PA on before lock |

**Turn-on order:** +3.3 V RF converter on (it feeds the three LDOs, the MCU's among them; how it is enabled is open question 2) → V_PA converter enable → power good (about 1 ms) → program the PLL → lock → the bias DACs ramp the final's gate bias and the driver's VENABLE (`VG_TRIM`, `DRV_TRIM`) → drive. Turn-off in reverse; the V_PA converter may stay on between packets. No part depends on this order for protection: the final is normally off with its gate at 0 V, and its drain rating is far above V_PA. After the V_PA converter is disabled, V_PA decays through its loads (no output discharge).

## 4. Efficiency budget

Source: `efficiency_budget.py` → `results/efficiency_budget.txt` and `.json`.

- The driver is one class A gain block (GRF2013, stage 04) on +3.3 V RF and there is no pre-driver; the level it gets comes from the diode mixer of stage 03, switched by the IF current of a logic buffer, with the LO at +6 dBm at the mixer (the stored design; the LO level is a design variable of `output_network_printed.py`, +6 to +10 dBm), through two SAWs: −5.60 dBm (`results/digital_if_chain.json`). Its DC power is 3.3 V × its quiescent current (the current under compression is not published): 80 mW at 24.1 mA. The current that gives it the gain it needs is open (PRD 04, task 04-SIM-2); every row below is at 24.1 mA.
- The operating points of the final come from `final_stage_drive.py` (harmonic balance on the EPC2038 datasheet curves into an idealised network, PRD 05 §4.1).
- V_PA converter efficiency, forced PWM (§2.1): 85.5 / 86.0 / 86.4 % at a 3.0 / 3.7 / 4.2 V cell.
- Overhead (everything except the final): +3.3 V RF rail 224 mW → 244 mW from the cell (converter 91.7 %): 2.8 V LDO loads 27 mA, LO stage 5.3 mA (+6.3 dBm at 24.3 %, its drain swing held to the SAV-541+'s 5 V rating; PRD 02 §2.1), IF buffer 11.5 mA (`results/digital_if_chain.json`), driver 24.1 mA; charge-pump supply from V_PA 8.2 mW → 9.7 mW; loads on the cell 2 mW: **256 mW**. Against the LO level at the mixer (driver at 24.1 mA): 256.0 / 260.9 / 267.1 / 274.9 / 284.7 mW at +6 / +7 / +8 / +9 / +10 dBm, the LO stage taking 5.3 / 6.7 / 8.4 / 10.6 / 13.4 mA (`efficiency_budget.txt` section 3).

Driver at 24.1 mA, LO +6 dBm (overhead 256 mW) in every row:

| Operating point (+28.0 dBm, typical curves unless stated) | Drain efficiency | Drive | Driver OP1dB margin (14.53 dBm at 24.1 mA) | Battery-to-RF at a 3.0 / 3.7 / 4.2 V cell |
|---|---|---|---|---|
| **Design point: 8.64 V, board 25 °C, quiescent current 10 mA** | 77.9 % | 21.3 mW (13.3 dBm) | +1.24 dB | **50.1 / 50.3 / 50.5 %** |
| Board 60 °C | 77.2 % | 26.1 mW | +0.37 dB | 49.7 / 49.9 / 50.1 % |
| Board 60 °C, V_PA 8.54 V | 77.8 % | 27.6 mW | +0.12 dB | 50.1 / 50.3 / 50.5 % |
| Board −20 °C | 78.7 % | 18.0 mW | +1.97 dB | 50.5 / 50.7 / 50.9 % |
| Quiescent current 2 mA, 25 °C | 79.9 % | 29.0 mW | −0.10 dB | 51.1 / 51.3 / 51.5 % |
| Quiescent current 30 mA, 25 °C | 74.9 % | 15.9 mW | +2.51 dB | 48.6 / 48.8 / 49.0 % |
| Limit case: RDS(on) maximum, same current (R only), 25 °C | 76.4 % | 41.9 mW | −1.68 dB | 49.3 / 49.6 / 49.8 % |
| Limit case: RDS(on) maximum, less current (R and I), 25 °C | 76.5 % | 47.6 mW | −2.24 dB | 49.4 / 49.6 / 49.8 % |
| Limit case, R only, 60 °C | 75.3 % | 57.8 mW | −3.09 dB | 48.8 / 49.0 / 49.2 % |
| Limit case, R and I, 60 °C | 75.5 % | 66.4 mW | −3.69 dB | 48.9 / 49.1 / 49.3 % |

- **Design point: 50.3 % at a 3.7 V cell, 50.1 % at 3.0 V**, with the 0.25 dB allowance for the output network, the driver at 24.1 mA and the LO at +6 dBm. Break-even: drain efficiency × converter efficiency ≥ 66.4 %, which is 77.25 % drain efficiency at 86.0 % (`results/efficiency_budget.json`). With the output network's computed loss (0.270 dB): 49.9 / 50.2 / 50.3 %.
- At 24.1 mA the driver does not give the gain it needs from −5.60 dBm (PRD 04 §3). Overhead against the driver's quiescent current: 241 / 259 / 277 / 313 / 370 mW at 20 / 25 / 30 / 40 / 56 mA, break-even η_d × η_VRM 65.5 / 66.7 / 67.9 / 70.4 / 74.9 % (`efficiency_budget.txt` section 3). Every 10 mA of driver current costs about 36 mW from the cell. The output network design (`output_network_printed.py`) chooses the driver current and the LO level with the network and finds no point at which the driver's gain and SYS-3 hold together: with every other condition held, 928 MHz stays 0.16 dB short of compressed gain at LO +9.70 dBm and 25.9 mA, SYS-3 binding at 902 MHz (task 04-SIM-2).
- Hot, the firmware raises the driver to 40 mA, where its OP1dB is 16.21 dBm; the overhead is then 313 mW (`efficiency_budget.txt` section 3). The battery-to-RF efficiency of the hot cases with the driver at 40 mA is task 06-SIM-5.
- The limit cases are not measured parts. They stack datasheet maxima and assume how such a part's transfer curve looks (PRD 05 §4.1).
- Assumptions in the budget: the +3.3 V RF converter's efficiency from the 5 V curve (Figure 38); the driver's DC power at its quiescent current; LO stage +6.3 dBm at 24.3 %, the 44 % start value for a full swing scaled to the swing the 5 V rating allows (02-SIM-1); IF buffer 37.8 mW from the 74LVC1G34 data sheet and the ring model (03-MEAS-1); VCO and cascode 10 mA; source inductance of the final 0.164 nH (field solution); the static device model. The MCU is excluded: the STM32U545 takes about 21 mW on +2.8 V DIG, 26 mW from the cell through the +3.3 V RF converter (`efficiency_budget.py`).

## 5. Layout

- Both TPS63070 converters per the datasheet layout: input and output capacitors tight to the pins, inductor adjacent, PGND return short. The +3.3 V RF converter is a copy of the V_PA converter's layout (same part, inductor and capacitor placement; only the divider differs). Orient each converter (its layout may be mirrored) so that its switching side, the inductor and the SW nodes with their input and output current loops, faces away from the VCO can and the PLL; only the filtered output (V_PA after its LC filter, +3.3 V RF after its post-filter) runs toward them. Nothing switched routes under an RF stage.
- V_PA runs along the board edge to the stage-05 feed through the LC post-filter.
- Second-stage LC on the +3.3 V RF output before the LDOs and the driver feed.

## 6. Tasks

1. **06-SIM-2, transients.** Run TI's PSpice transient model of the TPS63070 (ngspice or Xyce); if it is encrypted or will not run, use an averaged open model of a 2.4 MHz four-switch buck-boost with the datasheet compensation, and say so. V_PA converter in forced PWM with this stage's L, C and the stage-05 load stepping 0 ↔ 105 mA: overshoot at turn-off, dip at turn-on, soft start, PG timing. Confirm SYS-8 and size the output capacitors. +3.3 V RF converter in power save with the driver's load step when `DRV_TRIM` ramps up (0 to the driver's current on top of the fixed load).
2. **06-SIM-3, spur budget.** (a) +3.3 V RF rail in power save: burst frequency against load (44 mA without the driver, up to 100 mA with it at 56 mA), the burst ripple after the LC post-filter, the AM it puts on the driver output (the driver is fed through L_D straight from the rail) and on the IF (the IF buffer U10 switches the mixer from this rail), and the LDO's PSRR at the burst frequency to the +2.8 V VCO rail. (b) V_PA in forced PWM: ripple at the drain feed at 2.4 MHz and over its tolerance band 2.1–2.7 MHz → AM sidebands on the carrier. Check carriers at 903 and 927 MHz, where a ±2.4 MHz spur lands outside the band. (c) The STM32U545's step-down converter (its switching frequency from DS14216): its current pulses on +2.8 V DIG reach the +3.3 V RF rail through the DIG LDO, and ripple on +3.3 V RF at U10 is amplitude noise on the IF. If it shows on the carrier, firmware switches the core to its linear regulator while transmitting (5.6 mA more, PRD 07).
3. **06-SIM-4, output power across the V_PA window.** With `drain_hb.py` at the design drive (driver at 24.1 mA) and with the driver at 40 mA: output at 8.54, 8.64 and 8.75 V, typical part, board −20, 25 and 60 °C. Gives SYS-2, 05-3 and 07-4 their computed figures. Again after task 04-SIM-2 if it moves the driver currents.
4. **06-SIM-5, hot cases with the driver at 40 mA.** Battery-to-RF efficiency of the 60 °C rows of §4 with the overhead at the driver's 40 mA, from `efficiency_budget.py`; again after task 04-SIM-2 if it moves the driver currents.
5. **06-EM-1, feed check (with stage 05).** The V_PA island, its bypass capacitors and the post-filter at the cold end of the printed LF feed loop must not change Z at `RP_05_PAD` by more than 1 %.
6. **06-MEAS-1 (bench, prepared by the agent).** Test plan for the first board: V_PA converter efficiency in forced PWM at 90 / 105 / 120 mA and V_CELL 3.0 / 3.7 / 4.2 V; +3.3 V RF converter efficiency in power save at 44 / 68 / 100 mA and the same cell voltages; V_PA and +3.3 V RF accuracy; turn-off overshoot; spectrum at the antenna port with both converters running.

## 7. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 06-1 | Overhead from the cell (everything except the final), TX, V_CELL 3.7 V | ≤ 247 mW at the design point (driver at 24.1 mA); ≤ 304 mW with the driver at 40 mA; both move with the driver currents of PRD 04 task 04-SIM-2. **Not met by the budget:** 256 / 313 mW with the LO stage's drain swing held to its 5 V rating (5.3 mA, PRD 02 §2.1); the owner decides (BACKLOG item 8) |
| 06-2 | V_PA in regulation, forced PWM, 0.1 % divider | 8.541–8.745 V |
| 06-3 | V_PA in all states incl. soft start and turn-off overshoot (06-SIM-2) | ≤ 9.0 V |
| 06-4 | V_PA converter efficiency at 110 mA, 8.64 V, forced PWM | ≥ 85.5 % at V_CELL 3.0 V; ≥ 86.0 % at 3.7 V |
| 06-5 | Ripple at the stage-05 feed | ≤ 20 mV peak |
| 06-6 | Ripple on +2.8 V VCO | ≤ 20 µV rms (10 kHz–10 MHz) |
| 06-7 | Converter spurs on the carrier (forced PWM on V_PA, power save on +3.3 V RF) | ≤ −50 dBc; out-of-band emissions per 15.247(d) |
| 06-8 | Both converters start at V_CELL = 3.0 V with their loads | PG within 1.5 ms |

## 8. Deliverables

`src/params/stage06.yaml`; `src/circuit/power_tree.py` (promoted from the prototype); `src/circuit/models/tps63070_trans.lib` (TI model) and `src/circuit/vpa_transient.cir`; `src/tests/test_stage06.py`; KiCad sub-sheet; `docs/stage06/REPORT.md`; refreshed `src/prototypes/results/efficiency_budget.txt` and `vrm_spec.txt`.

## 9. Open questions

1. TPS63070 efficiency with the chosen inductor: 8.64 V out in forced PWM (the budget uses the 9 V curve, 85.5–86.4 % at 110 mA) and 3.3 V out in power save (the budget uses the 5 V curve, 91.7 %), by 06-MEAS-1. Every point of V_PA converter efficiency is about 0.45 points of battery-to-RF efficiency.
2. **Enable of the +3.3 V RF converter.** It feeds the +2.8 V DIG LDO and so the MCU: its EN cannot come from the MCU alone. The enable source and its place in the turn-on and sleep sequence are open.
3. **06-CHK-1:** the TPS63070's behaviour between 9 V and its 12 V VOUT absolute maximum (overshoot only); the BD50FA1MG-M datasheet (quiescent current over load and temperature, dropout, stability with 10 µF); the MMSZ5239B current at 8.64 V and over 8.54–8.75 V: a 5 % low part's nominal knee (8.65 V) is inside the V_PA window, so if the datasheet shows it conducting there, the backstop is re-chosen.
4. **06-CHK-2:** the TPS63070 at 3.3 V out: stability with the capacitors of the copied V_PA layout, the burst frequency and ripple in power save at 40–100 mA, the start-up into the LDO loads.
5. **06-CHK-3:** LP5907 datasheet: dropout at 30 mA (0.53 V of headroom from 3.328 V), noise and PSRR at the +3.3 V RF converter's burst frequency.
6. **06-CHK-4, live stock check (00 §4.3):** the inductor Coilcraft XFL4020-152ME (two per unit); it has no row yet in `00_system/parts_live_check.md`.
7. **Not selected yet, so not verified (00 §4.3):** the op-amps (gate-bias buffer, current-sense amplifier), the sense MOSFET, and the inductor and capacitors of the STM32U545's step-down converter. Each needs a part number and a live check before layout.
