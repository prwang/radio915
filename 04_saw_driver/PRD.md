# PRD 04 — SAW filter and driver (one Guerrilla RF GRF2013 gain block, no pre-driver)

**Read first:** `00_system/PRD.md` (§4.3 parts rule). All signals here are constant-envelope; the driver runs compressed. It runs from +3.3 V RF (the second TPS63070, PRD 06 §2.2), the supply at which Guerrilla RF's data are measured, never from V_PA.
**Prototype programs:** `src/prototypes/output_network_printed.py` (chooses the driver's quiescent current together with the output network: its OP1dB and compressed-gain conditions, its DC power in the objective), `src/prototypes/input_stage.py` (the network between the driver and the final's gate, the driver's stability and drive margins), `src/prototypes/final_stage_drive.py` (drive the final needs, from the EPC2038 datasheet curves), `src/prototypes/efficiency_budget.py` (the driver model and what this stage costs).

**Architecture (owner's decision).** No transistor and no pre-driver after the SAW: the driver is one MMIC gain block of about 20 dB, because discrete RF bipolar transistors are being discontinued across vendors (00 §4.3). The level it needs at its input comes from the LO: stage 02 delivers +13 dBm and stage 03 passes that on as −1.5 dBm. The driver's output is matched straight to the final's gate by the input network of PRD 05 §4.1 (`src/prototypes/INPUT_STAGE.md`); that network presents |Γ| ≤ 0.10 against 50 Ω at its RF_OUT pin, the load all of Guerrilla RF's data are measured into.

## 1. Function and interfaces

| Port | Description | Level |
|---|---|---|
| `RP_04_IN` | From stage 03 `RP_03_RF`, 50 Ω | −1.5 dBm typical (PRD 03 §2.1) |
| `RP_04_SAW_OUT` | SAW output pad = driver input | −3.5 dBm typical (−5.1 dBm at the mixer's maximum loss) |
| `RP_04_OUT` | GRF2013 RF_OUT pin into the stage-05 input network (PRD 05 §4.1), |Γ| ≤ 0.10 against 50 Ω over 902–928 MHz | +13.96 / +13.93 / +14.29 dBm at 915 / 902 / 928 MHz at the design point (24.90 / 24.73 / 26.88 mW); 31.1–36.0 mW with the board at 60 °C and V_PA at 8.54 V (reported); set per unit, with a temperature term |
| Rails | +3.3 V RF through L_D, the printed shunt loop of the stage-05 input network | 24.1 mA at the design point; 40 mA hot; range 20–56 mA |
| `PA_EN` | Enables U8 through its VENABLE pin (stage 06/07) | logic; below 0.2 V is off |
| `DRV_TRIM` | MCU DAC (stage 07) → series resistor → U8 VENABLE: sets the quiescent current, and with it the gain and compression point of the driver and the output power of the transmitter | 20–56 mA |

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

**Driver model of the design** (`efficiency_budget.py`, used by `output_network_printed.py` and `input_stage.py`), all on 3.3 V:
- **OP1dB** is interpolated linearly in dBm against the quiescent current between the two measured points, 14.1 dBm at 20 mA (941 MHz) and 17.9 dBm at 56 mA (1000 MHz). It is an interpolation, not data, and it takes the two tune-note frequencies as 915 MHz.
- **Gain** is the measured small-signal S21 at 915 MHz (15 / 30 / 50 / 70 mA, interpolated in current) less the compression, modelled as 1 dB × P_out / P_1dB in linear powers (1 dB at OP1dB, 0.1 dB 10 dB below it).
- **DC power** is 3.3 V × the quiescent current: the current under compression is not published.

Guerrilla RF publishes no saturated power and no current under compression at any supply; only a bench measurement gives them (04-MEAS-1). Its lifecycle status is not stated on the maker's page.

## 3. Circuit (start values)

| Ref | Part | Start values | Level |
|---|---|---|---|
| FL1 | **RFMi SF2098H** SAW, 902–928 MHz, 2 dB, 50 Ω, 2.0 × 1.6 mm (Mouser listing; 52,747 in stock, Active). Input power rating, passband ripple and rejection at 1830 / 2745 MHz to be read from its datasheet (04-DAT-1) | — | −1.5 → −3.5 dBm |
| U8 | GRF2013 driver on +3.3 V RF, quiescent current 24.1 mA at the design point, set by `DRV_TRIM` (20–56 mA) | C_IN 100 pF DC block at RF_IN; bias feed and output DC block are the stage-05 input network (L_D 3.70 nH printed to +3.3 V RF, C_BYP 68 pF, C_BLK 56 pF; PRD 05 §4.1); series resistor R_EN at VENABLE (04-DAT-1) | −3.5 → +13.96 dBm at 915 MHz; compressed gain 17.86 / 17.87 / 17.79 dB at 915 / 902 / 928 MHz for 17.46 / 17.43 / 17.79 dB needed |

**Driver current, chosen with the output network** (`output_network_printed.py`). The quiescent current is a design variable (range 20–56 mA, start 30 mA): its DC power (3.3 V × I) is in the objective, the power from the cell, and on each channel the drive must stay at or below OP1dB(I) and the compressed gain must reach the gain needed (output less the −3.5 dBm input). Result: **24.1 mA (80 mW from 3.3 V), OP1dB 14.53 dBm**; drive 13.96 / 13.93 / 14.29 dBm at 915 / 902 / 928 MHz; the compressed gain at 928 MHz is the binding condition. The drive margin of the input network against OP1dB is +0.77 dB at the design point (`input_stage.py`). Hot (board 60 °C, V_PA 8.54 V) the firmware's temperature term runs the driver at 40 mA (OP1dB 16.21 dBm): margin +1.38 dB.

With a mixer at its maximum loss the SAW output is −5.1 dBm (`modulator_level.py`), which asks 1.6 dB more gain than the design's −3.5 dBm input. That case is not a condition of `output_network_printed.py`; the current it needs is task 04-SIM-1.

What the chain costs the system (`results/efficiency_budget.txt`; driver at 24.1 mA, overhead 250 mW):

| Operating point of the final (+28.0 dBm) | Drive | Driver OP1dB margin | Battery-to-RF at a 3.0 / 3.7 / 4.2 V cell |
|---|---|---|---|
| Design point: typical curves, 8.64 V, board 25 °C | 24.3 mW | +0.68 dB | 50.4 / 50.6 / 50.8 % |
| Board 60 °C | 29.4 mW | −0.14 dB | 50.0 / 50.2 / 50.4 % |
| Board 60 °C, V_PA 8.54 V | 31.0 mW | −0.38 dB | 50.3 / 50.6 / 50.7 % |

The hot rows show the margin at 24.1 mA; the firmware runs those cases at 40 mA, where the overhead is 306 mW (`efficiency_budget.txt` section 3) and the battery-to-RF figure is task 06-SIM-5. Overhead against the driver's current: 235 / 253 / 271 / 306 / 363 mW at 20 / 25 / 30 / 40 / 56 mA.

## 4. Tasks

1. **04-DAT-1, data and sourcing.** The VENABLE series resistor for 20–56 mA at 3.3 V (the selection curves are for 5 V only); the SAW's power rating, ripple and rejection; lifecycle status from Guerrilla RF and stock at two distributors, with the date.
2. **04-SIM-1, maximum-loss mixer.** With −5.1 dBm at the SAW output: the driver current that meets the gain needed on each channel, its OP1dB margin, and its DC power; whether `DRV_TRIM`'s 56 mA covers it.
3. **04-EM-1, SAW footprint.** Vendor land pattern; ground pads to L2 with ≥ 2 vias each; input and output on opposite sides, ≥ 5 mm apart. EM of the footprint with the SAW as a 2-port from vendor S-parameters (scikit-rf cascade). Rejection at 1830 and 2745 MHz must not degrade by more than 5 dB.
4. **04-EM-2, driver.** The U8 lands, L_D and the +3.3 V RF feed are part of the full-wave model of both stages (PRD 05, 05-EM-2). From it: gain and stability 10 MHz–6 GHz with the SAW's out-of-band impedance at the input and the stage-05 input network at the output.
5. **04-MEAS-1 (bench, prepared by the agent).** On a driver coupon with the same land pattern and a 50 Ω output: output power, gain, OP1dB and supply current against quiescent current (20–56 mA) at 902, 915 and 928 MHz on 3.3 V; harmonics at the output. On the first board: the gate swing of the final against `DRV_TRIM`.

No harmonic-balance task: there is no nonlinear model for this part, and the stage does not need one.

## 5. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 04-1 | Compressed gain at 902 / 915 / 928 MHz, 3.3 V, 24.1 mA, into 50 Ω (driver coupon), at the design drive | ≥ 17.43 / 17.46 / 17.79 dB (the gain needed) |
| 04-2 | OP1dB at 915 MHz, 3.3 V, into 50 Ω (driver coupon) | ≥ 14.53 dBm at 24.1 mA; ≥ 16.21 dBm at 40 mA |
| 04-3 | +3.3 V RF current of U8 | 24.1 mA (80 mW) at the design point; 40 mA hot (`DRV_TRIM`, range 20–56 mA) |
| 04-4 | Stability with the SAW and the stage-05 input network, 10 MHz–10 GHz, 15–70 mA | \|Γ_in\| < 1 for any passive source (`input_stage.py`: largest 0.943); loop of the driver's output and the final's input below 1 |
| 04-5 | SAW rejection after layout, 1830 / 2745 MHz | within 5 dB of datasheet |
| 04-6 | Parts | Active and in stock at two distributors on the release date (00 §4.3) |

## 6. Deliverables

`src/params/stage04.yaml`; `src/geometry/stage04.py` (SAW footprint and the driver coupon; the U8 lands are drawn with stage 05 by `src/geometry/final_stage.py`); `src/em/stage04/…`; `src/circuit/stage04_cascade.py` (S-parameter cascade); `src/tests/test_stage04.py`; KiCad sub-sheet; `docs/stage04/REPORT.md`.

## 7. Open questions

1. Saturated power and current under compression of the GRF2013 at 915 MHz on 3.3 V (04-MEAS-1). The design's OP1dB between 20 and 56 mA is an interpolation between two tune notes at 941 and 1000 MHz.
2. With one block there is no pad between the SAW and the amplifier. If the SAW's out-of-band impedance upsets stability, a 1–2 dB pad at the driver input is the fix, paid for with LO level.
