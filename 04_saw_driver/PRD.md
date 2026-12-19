# PRD 04 — Two SAW filters and the driver (one Guerrilla RF GRF2013 gain block, no pre-driver)

**Read first:** `00_system/PRD.md` (§4.3 parts rule). The wanted signal is constant-envelope; the driver runs compressed. It runs from +3.3 V RF (the second TPS63070, PRD 06 §2.2), the supply at which Guerrilla RF's data are measured, never from V_PA.
**Prototype programs:** `src/prototypes/output_network_printed.py` (chooses the driver's quiescent current together with the output network: its OP1dB and compressed-gain conditions, its DC power in the objective), `src/prototypes/input_stage.py` (the network between the driver and the final's gate, the driver's stability and drive margins), `src/prototypes/final_stage_drive.py` (drive the final needs, from the EPC2038 datasheet curves), `src/prototypes/digital_if_chain.py` (level from stage 03 through the two SAWs, the driver's input; masks with one and two SAWs), `src/prototypes/grf2013.py` (the driver model), `src/prototypes/efficiency_budget.py` (what this stage costs).

**Architecture (owner's decision).** No transistor and no pre-driver after the SAWs: the driver is one MMIC gain block of about 20 dB, because discrete RF bipolar transistors are being discontinued across vendors (00 §4.3). The level at its input comes from stage 03: the IF current switches the diode mixer, whose output follows the LO level, −1.6 dBm at `RP_03_RF` with the +6 dBm LO of the stored design. Two SAWs in series remove the image and the stream's noise that the saturated final would otherwise mix above 960 MHz; with one, channels 920–927 MHz miss that limit (PRD 03 §2.4). The driver's output is matched straight to the final's gate by the input network of PRD 05 §4.1 (`src/prototypes/INPUT_STAGE.md`); that network presents |Γ| ≤ 0.10 against 50 Ω at its RF_OUT pin, the load all of Guerrilla RF's data are measured into.

**Open: the driver's gain does not close (task 04-SIM-2).** `output_network_printed.py` chooses the driver's current and the LO level at the mixer (+6 to +10 dBm, which raises the driver's input from −5.60 to −3.48 dBm) together with the network, and at the stored design (24.1 mA, LO +6 dBm) the gain is short. With the V_PA converter in power save (88.1 % at a 3.7 V cell, PRD 06 §2.1) and the field's source inductance (0.164 nH), the same program meets every condition, the driver's compressed gain included, at LO +9.35 dBm and 20.0 mA (battery-to-RF 52.3 / 51.3 / 52.7 % at 915 / 902 / 928 MHz), but the stage as drawn with the field trim is 12.04 × 11.90 mm, outside 12 × 12 mm, so the run ends FAIL; nothing is stored: the stored network stays until the owner decides how the gain is closed (BACKLOG item 4). Stages 04 and 05 do not pass until the owner decides how the gain is closed.

## 1. Function and interfaces

| Port | Description | Level |
|---|---|---|
| `RP_04_IN` | From stage 03 `RP_03_RF`, 50 Ω, to FL1 | −1.6 dBm typical; −2.3 dBm with the IF buffer at its data-sheet limits (PRD 03 §2.3) |
| `RP_04_SAW_OUT` | FL2 output pad = driver input | −5.60 dBm typical (two SAWs at 2.0 dB; `results/digital_if_chain.json`, read by `efficiency_budget.py`); −8.30 dBm with the buffer at its limits and both SAWs at their 3.0 dB maximum (information, `src/CLAUDE.md` rule 4) |
| `RP_04_OUT` | GRF2013 RF_OUT pin into the stage-05 input network (PRD 05 §4.1), |Γ| ≤ 0.10 against 50 Ω over 902–928 MHz | +13.96 / +13.93 / +14.29 dBm at 915 / 902 / 928 MHz at the design point (24.90 / 24.73 / 26.88 mW); 31.1–36.0 mW with the board at 60 °C and V_PA at 8.54 V (reported); set per unit, with a temperature term |
| Rails | +3.3 V RF through L_D, the printed shunt loop of the stage-05 input network | quiescent current set by `DRV_TRIM`, range 20–56 mA: 24.1 mA at the design point (`results/output_network_printed.json`) and 40 mA hot (`input_stage.py`); at these currents the gain needed is not reached (task 04-SIM-2) |
| `DRV_TRIM` | MCU DAC (stage 07) → series resistor → U8 VENABLE: sets the quiescent current, and with it the gain and compression point of the driver and the output power of the transmitter; the DAC at 0 V turns the driver off (below 0.2 V; the on-die pull-down holds it off while the MCU is in reset) | 20–56 mA; off at 0 V |

The drive level comes from `output_network_printed.py`: for each channel its harmonic balance (`drain_hb.py`, on the EPC2038 datasheet curves) solves the gate swing that gives +28.0 dBm at the antenna, so the network values set the final's load and its drive together. The drive figures include 0.3 dB for the final's input match; the input network as designed loses 0.151 dB (`input_stage.py`, reported).

## 2. Device data (Guerrilla RF GRF2013, datasheet "Released")

| Quantity | Value |
|---|---|
| Type | Broadband linear gain block, GaAs pHEMT, 0.05–8 GHz, internally matched to 50 Ω; one match covers 0.7–3.8 GHz. External parts: DC blocks, an output bias feed, a series resistor at VENABLE |
| Supply | 2.7–8.0 V |
| Quiescent current | 15–100 mA, set by VENABLE and its series resistor |
| At 5 V, 90 mA, 1.9 GHz | Gain 18.5 dB; OP1dB 22.5 dBm (21.0 min); OIP3 38.5 dBm; NF 1.3 dB |
| Limits | RF input 22 dBm (load VSWR < 2:1) |
| Enable | Off below 0.2 V at VENABLE (on-die pull-down); rise time 500 ns |
| Package | DFN-6, 1.5 × 1.5 mm: 1 VENABLE, 3 RF_IN, RF_OUT and VDD through the bias feed, base = ground |
| Open data | `GRF2013_SPARS.zip` on the product page, and tune notes that cover this band: "3.3V 20mA 100-1000 MHz", "700-900 MHz S11 S22 optimized", "400-1000 MHz". No nonlinear model, and none is needed |
| Stock, 11 December 2026 | Richardson RFPD 94,650 on reels, about $1.24; also listed at Mouser and RFMW. An AEC-Q100 version exists (GRF2013W) |

**Read on 19 December 2026** (data sheet Release A, 18 December 2025; the tune notes' data tables; `data/grf2013_spars_3v3.json`):

| Source | Bias | Frequency | Gain | OP1dB |
|---|---|---|---|---|
| S-parameters, −25 dBm in | 3.3 V, 15 / 30 / 50 / 70 mA | 915 MHz | 18.0 / 19.2 / 19.9 / 20.2 dB (S11 −12 to −21 dB, S22 −11 to −16 dB) | — |
| Tune note "3.3V 20mA 100-1000 MHz" | 3.3 V, 20 mA | 941 MHz | 18.3 dB | 14.1 dBm |
| Tune note "3.3V 56mA 100-6000 MHz" | 3.3 V, 56 mA | 1000 MHz | 19.4 dB | 17.9 dBm |
| Tune note "700-900 MHz S11 S22 optimized" | 4.8 V, 85 mA | 900 MHz | 20.4 dB | 22.3 dBm |

**Driver model of the design** (`grf2013.py`, through `efficiency_budget.py` used by `output_network_printed.py` and `input_stage.py`, and by `diode_ring.py` and `digital_if_chain.py`), all on 3.3 V:
- **OP1dB** is interpolated linearly in dBm against the quiescent current between the two measured points, 14.1 dBm at 20 mA (941 MHz) and 17.9 dBm at 56 mA (1000 MHz). It is an interpolation, not data, and it takes the two tune-note frequencies as 915 MHz.
- **Gain** is the measured small-signal S21 at 915 MHz (15 / 30 / 50 / 70 mA, interpolated in current) less the compression, modelled as 1 dB × P_out / P_1dB in linear powers (1 dB at OP1dB, 0.1 dB 10 dB below it).
- **DC power** is 3.3 V × the quiescent current: the current under compression is not published.

Guerrilla RF publishes no saturated power and no current under compression at any supply; only a bench measurement gives them (04-MEAS-1). Its lifecycle status is not stated on the maker's page.

## 3. Circuit (start values)

| Ref | Part | Start values | Level |
|---|---|---|---|
| FL1, FL2 | **RFMi SF2098H** SAW, two in series, 902–928 MHz, 2 dB, 50 Ω, 2.0 × 1.6 mm (Mouser listing; 52,747 in stock, Active). Datasheet (RFM edition of 9/20/11): loss 2.0 dB typical, 3.0 dB maximum; ripple 0.8 dB typical, 1.5 dB maximum; input +15 dBm maximum in the passband; attenuation minimum / typical 40 / 55 dB at 10–857.5 MHz, 35 / 48 dB at 857.5–882.5 and 970–1005 MHz, 45 / 52 dB at 1005–1110 MHz, 30 / 35 dB at 1110–3000 MHz (covers 1830 and 2745 MHz). Nothing is guaranteed at 882.5–902 and 928–970 MHz. Confirm against the current RFMi edition (04-DAT-1) | 50 Ω line between them, as short as the layout allows (04-EM-1) | −1.6 → −3.6 → −5.6 dBm |
| U8 | GRF2013 driver on +3.3 V RF, quiescent current set by `DRV_TRIM` (20–56 mA) | C_IN 100 pF DC block at RF_IN; bias feed and output DC block are the stage-05 input network (L_D 3.70 nH printed to +3.3 V RF, C_BYP 68 pF, C_BLK 56 pF; PRD 05 §4.1); series resistor R_EN at VENABLE (04-DAT-1) | −5.60 → +13.96 dBm at 915 MHz; compressed gain 17.86 / 17.87 / 17.79 dB at 915 / 902 / 928 MHz at 24.1 mA for 19.56 / 19.53 / 19.89 dB needed |

**Driver current and LO level, chosen with the output network** (`output_network_printed.py`). The quiescent current (range 20–56 mA, start 30 mA) and the LO level at the mixer (+6 to +10 dBm, start +6 dBm) are design variables. The driver's DC power (3.3 V × I) and the LO stage's (PRD 02 §2.1: 5.3 mA at +6 dBm, 13.4 mA at +10 dBm) are in the objective, the power from the cell. On each channel the drive must stay at or below OP1dB(I) and the compressed gain must reach the gain needed, the output less the driver's input at that LO level. The input is a smooth function of the LO level through the ring's table (`diode_ring.py`, `digital_if_chain.py`): −5.60 / −4.84 / −4.25 / −3.81 / −3.48 dBm at +6 / +7 / +8 / +9 / +10 dBm. With the stored stage-05 network (driver 24.1 mA, LO +6 dBm, OP1dB 14.53 dBm) the gain needed is 19.56 / 19.53 / 19.89 dB at 915 / 902 / 928 MHz against 17.86 / 17.87 / 17.79 dB given. With the V_PA converter in power save (88.1 % at a 3.7 V cell, PRD 06 §2.1) and the field's source inductance (0.164 nH), the same program meets every condition, the driver's compressed gain included, at LO +9.35 dBm and 20.0 mA (battery-to-RF 52.3 / 51.3 / 52.7 % at 915 / 902 / 928 MHz), but the stage as drawn with the field trim is 12.04 × 11.90 mm, outside 12 × 12 mm, so the run ends FAIL; nothing is stored: the stored network stays until the owner decides how the gain is closed (BACKLOG item 4). Task 04-SIM-2.

Gain budget at the drive of the idealised network (`digital_if_chain.py`): compressed gain the driver needs, and in brackets the margin against the GRF2013's compressed gain at that drive at 56 mA, the top of its current range (`grf2013.py`).

| Drive of the final | Stage 03 output | SAWs at 2.0 dB each (typical) | SAWs at 3.0 dB each (maximum) |
|---|---|---|---|
| +13.85 dBm, design point | −1.6 dBm, buffer typical | **19.5 dB (+0.1)** | 21.5 dB (−1.9) |
| +13.85 dBm, design point | −2.3 dBm, buffer at its data-sheet limits | 20.2 dB (−0.6) | 22.2 dB (−2.6) |
| +14.91 dBm, board 60 °C and V_PA 8.54 V | −1.6 dBm | 20.5 dB (−1.1) | 22.5 dB (−3.1) |
| +14.91 dBm, board 60 °C and V_PA 8.54 V | −2.3 dBm | 21.2 dB (−1.8) | 23.2 dB (−3.8) |

Only the typical design point closes, and only at 56 mA, where the overhead is 370 mW and the break-even η_d × η_VRM 74.9 % (`efficiency_budget.txt` section 3) against 66.7 % at 25 mA.

What the chain costs the system (`results/efficiency_budget.txt`; driver at 24.1 mA, LO +6 dBm, overhead 256 mW; the LO stage and the IF buffer are included):

| Operating point of the final (+28.0 dBm) | Drive | Driver OP1dB margin | Battery-to-RF at a 3.0 / 3.7 / 4.2 V cell |
|---|---|---|---|
| Design point: typical curves, 8.64 V, board 25 °C | 21.3 mW | +1.24 dB | 50.6 / 51.3 / 51.8 % |
| Board 60 °C | 26.1 mW | +0.37 dB | 50.2 / 50.9 / 51.4 % |
| Board 60 °C, V_PA 8.54 V | 27.6 mW | +0.12 dB | 50.6 / 51.3 / 51.7 % |

Overhead against the driver's current: 241 / 259 / 277 / 313 / 370 mW at 20 / 25 / 30 / 40 / 56 mA; against the LO level, 256.0 / 260.9 / 267.1 / 274.9 / 284.7 mW at +6 / +7 / +8 / +9 / +10 dBm (`efficiency_budget.txt` section 3). The hot rows show the OP1dB margin at 24.1 mA; the firmware runs those cases at 40 mA (OP1dB 16.21 dBm, `input_stage.py` margin +1.38 dB), where the overhead is 313 mW, and their battery-to-RF figure is task 06-SIM-5.

## 4. Tasks

1. **04-DAT-1, data and sourcing.** The VENABLE series resistor for 20–56 mA at 3.3 V (the selection curves are for 5 V only); lifecycle status from Guerrilla RF and stock at two distributors, with the date. Read the SF2098H's current RFMi edition: power rating, attenuation, passband ripple and group delay over 902–928 MHz (for PRD 03 task 03-SIM-1).
2. **04-SIM-2, driver gain (open).** With the LO at the mixer from +6 to +10 dBm (the mixer's level) and the GRF2013 on 3.3 V in its 20–56 mA range, the compressed gain needed on the three channels and SYS-3 are both met once the V_PA converter runs in power save and the source inductance is the field's (`output_network_printed.py`: LO +9.35 dBm, 20.0 mA), but the stage as drawn is then 12.04 mm wide, outside 12 × 12 mm; see above. The final's input-match loss in `drain_hb.py` is a fixed 0.3 dB allowance; `input_stage.py` computes 0.152–0.164 dB for structure B; whether `drain_hb.py` takes the computed figure is the owner's decision. The owner decides how the gain is closed; then `digital_if_chain.py`, `efficiency_budget.py`, `output_network_printed.py`, `input_stage.py`, `output_network_tuning.py` and `stage05_end_to_end.py` are run again in the order of `run_all.sh`, and this PRD and PRD 05 take the result.
3. **04-EM-1, SAW footprints.** Vendor land pattern for FL1 and FL2; ground pads to L2 with ≥ 2 vias each; input and output of each on opposite sides, ≥ 5 mm apart; the line between them short. EM of the two footprints and that line with each SAW as a 2-port from vendor S-parameters (scikit-rf cascade): outside its band each SAW reflects, so the pair is checked as a cascade. Rejection at 1830 and 2745 MHz and from 928 to 1240 MHz must not degrade by more than 5 dB against the product of the two datasheet responses.
4. **04-EM-2, driver.** The U8 lands, L_D and the +3.3 V RF feed are part of the full-wave model of both stages (PRD 05, 05-EM-2). From it: gain and stability 10 MHz–6 GHz with FL2's out-of-band impedance at the input and the stage-05 input network at the output.
5. **04-MEAS-1 (bench, prepared by the agent).** On a driver coupon with the same land pattern and a 50 Ω output: output power, gain, OP1dB and supply current against quiescent current (20–56 mA) at 902, 915 and 928 MHz on 3.3 V; harmonics at the output. On the first board: the gate swing of the final against `DRV_TRIM`.

No harmonic-balance task: there is no nonlinear model for this part, and the stage does not need one.

## 5. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 04-1 | Compressed gain at 902 / 915 / 928 MHz, 3.3 V, into 50 Ω (driver coupon), at the design drive, at the current of 04-SIM-2 | ≥ 19.53 / 19.56 / 19.89 dB (the gain needed from −5.60 dBm) |
| 04-2 | OP1dB at 915 MHz, 3.3 V, into 50 Ω (driver coupon) | ≥ the drive (+14.29 dBm at 928 MHz) at the current of 04-SIM-2 |
| 04-3 | +3.3 V RF current of U8 | 24.1 mA at the design point, 40 mA hot, inside 20–56 mA (`DRV_TRIM`); both are set again by task 04-SIM-2 |
| 04-4 | Stability with FL2 and the stage-05 input network, 10 MHz–10 GHz, 15–70 mA | \|Γ_in\| < 1 for any passive source (`input_stage.py`: largest 0.943); loop of the driver's output and the final's input below 1 |
| 04-5 | Rejection of the two SAWs after layout, 1830 / 2745 MHz and 928–1240 MHz | within 5 dB of the product of the datasheet responses |
| 04-6 | Parts | Active and in stock at two distributors on the release date (00 §4.3) |

## 6. Deliverables

`src/params/stage04.yaml`; `src/geometry/stage04.py` (SAW footprint and the driver coupon; the U8 lands are drawn with stage 05 by `src/geometry/final_stage.py`); `src/em/stage04/…`; `src/circuit/stage04_cascade.py` (S-parameter cascade); `src/tests/test_stage04.py`; KiCad sub-sheet; `docs/stage04/REPORT.md`.

## 7. Open questions

1. Saturated power and current under compression of the GRF2013 at 915 MHz on 3.3 V (04-MEAS-1). The design's OP1dB between 20 and 56 mA is an interpolation between two tune notes at 941 and 1000 MHz.
2. With one block there is no pad between FL2 and the amplifier. If the SAW's out-of-band impedance upsets stability, a 1–2 dB pad at the driver input is the fix, and it adds to the gain of task 04-SIM-2.
