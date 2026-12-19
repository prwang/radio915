# PRD 04 — SAW filter and driver (one Guerrilla RF GRF2013 gain block, no pre-driver)

**Read first:** `00_system/PRD.md` (§4.3 parts rule). All signals here are constant-envelope; the driver runs compressed. It runs from +3.0 V RF (buck), never from the VRM.
**Prototype programs:** `src/prototypes/final_stage_drive.py` (drive the final needs, from the EPC2038 datasheet curves), `src/prototypes/efficiency_budget.py` (what this stage costs).

**Architecture (owner's decision).** No transistor and no pre-driver after the SAW: the driver is one MMIC gain block of about 20 dB, because discrete RF bipolar transistors are being discontinued across vendors (00 §4.3). The level it needs at its input comes from the LO: stage 02 delivers +13 dBm and stage 03 passes that on as −1.5 dBm.

## 1. Function and interfaces

| Port | Description | Level |
|---|---|---|
| `RP_04_IN` | From stage 03 `RP_03_RF`, 50 Ω | −1.5 dBm typical (PRD 03 §2.1) |
| `RP_04_SAW_OUT` | SAW output pad = driver input | −3.5 dBm typical (−5.1 dBm at the mixer's maximum loss) |
| `RP_04_OUT` | To stage 05 `RP_05_IN`, 50 Ω | +14.1 dBm (25.7 mW) at the design point; +13.4 to +15.4 dBm over −20 to +60 °C and the VRM tolerance; set per unit, with a temperature term |
| Rails | +3.0 V RF through the driver's choke | 25 mA at the design point; 15–40 mA |
| `PA_EN` | Enables U8 through its VENABLE pin (stage 06/07) | logic; below 0.2 V is off |
| `DRV_TRIM` | MCU DAC (stage 07) → series resistor → U8 VENABLE: sets the quiescent current, and with it the output power of the transmitter | 15–40 mA |

The drive level comes from `final_stage_drive.py`, a harmonic balance on the EPC2038 datasheet curves (PRD 05 §4.1). For +28.0 dBm at the antenna the final needs 25.7 mW at `RP_05_IN` at the design point (gain 14.1 dB), 31.1 mW with the board at 60 °C and 34.7 mW with the board at 60 °C and V_PA at its minimum. These figures include 0.3 dB for the final's input match.

## 2. Device data (Guerrilla RF GRF2013, datasheet "Released")

| Quantity | Value |
|---|---|
| Type | Broadband linear gain block, GaAs pHEMT, 0.05–8 GHz, internally matched to 50 Ω; one match covers 0.7–3.8 GHz. External parts: DC blocks, an output bias choke, a series resistor at VENABLE |
| Supply | 2.7–8.0 V |
| Quiescent current | 15–100 mA, set by VENABLE and its series resistor |
| At 5 V, 90 mA, 1.9 GHz | Gain 18.5 dB; OP1dB 22.5 dBm (21.0 min); OIP3 38.5 dBm; NF 1.3 dB |
| Limits | RF input 22 dBm (load VSWR < 2:1) |
| Enable | Off below 0.2 V at VENABLE (on-die pull-down); rise time 500 ns |
| Package | DFN-6, 1.5 × 1.5 mm: 1 VENABLE, 3 RF_IN, RF_OUT and VDD through the choke, base = ground |
| Open data | `GRF2013_SPARS.zip` on the product page, and tune notes that cover this band: "3.3V 20mA 100-1000 MHz", "700-900 MHz S11 S22 optimized", "400-1000 MHz". No nonlinear model, and none is needed |
| Stock, 11 December 2026 | Richardson RFPD 94,650 on reels, about $1.24; also listed at Mouser and RFMW. An AEC-Q100 version exists (GRF2013W) |

**Read on 19 December 2026** (data sheet Release A, 18 December 2025; the tune notes' data tables; `data/grf2013_spars_3v3.json`):

| Source | Bias | Frequency | Gain | OP1dB |
|---|---|---|---|---|
| S-parameters, −25 dBm in | 3.3 V, 15 / 30 / 50 / 70 mA | 915 MHz | 18.0 / 19.2 / 19.9 / 20.2 dB (S11 −12 to −21 dB, S22 −11 to −16 dB) | — |
| Tune note "3.3V 20mA 100-1000 MHz" | 3.3 V, 20 mA | 941 MHz | 18.3 dB | 14.1 dBm |
| Tune note "3.3V 56mA 100-6000 MHz" | 3.3 V, 56 mA | 1000 MHz | 19.4 dB | 17.9 dBm |
| Tune note "700-900 MHz S11 S22 optimized" | 4.8 V, 85 mA | 900 MHz | 20.4 dB | 22.3 dBm |

Guerrilla RF publishes nothing at 3.0 V and no saturated power or current under compression at any supply: on 3.0 V the compression point is the estimate of `input_stage.op1` (14.5 dBm at 25 mA, 15.6 dBm at 40 mA, 16.8 dBm at 56 mA, the 3.3 V points scaled by the voltage swing). Small-signal gain at 915 MHz is 19–20 dB at 30–70 mA on 3.3 V, against the 17.6–18.9 dB the chain needs compressed. Its lifecycle status is not stated on the maker's page. Task 04-DAT-1 remains open for the 3.0 V compression, saturation and current, which only a bench measurement (04-MEAS-1) gives.

## 3. Circuit (start values)

| Ref | Part | Start values | Level |
|---|---|---|---|
| FL1 | **RFMi SF2098H** SAW, 902–928 MHz, 2 dB, 50 Ω, 2.0 × 1.6 mm (Mouser listing; 52,747 in stock, Active). Input power rating, passband ripple and rejection at 1830 / 2745 MHz to be read from its datasheet (04-DAT-1) | — | −1.5 → −3.5 dBm |
| U8 | GRF2013 driver on +3.0 V RF, 15–40 mA set by `DRV_TRIM` | 100 pF DC blocks, bias choke and decoupling per the 700–900 MHz tune note, series resistor at VENABLE per the datasheet curves | −3.5 → +14.1 dBm (up to +15.4 dBm hot); about 20 dB small-signal expected, 17.6–18.9 dB needed compressed (19.2–20.5 dB with a maximum-loss mixer) |
| M2 | π footprint at the output, fitted as a through (0 Ω, no shunts) | — | For an output match only if 04-MEAS-1 shows one is needed |

Gain budget (`modulator_level.py`, with the selected mixer and ±9 mA of baseband drive): +14.1 dBm out from −3.5 dBm in needs 17.6 dB of compressed gain, and +15.4 dBm needs 18.9 dB; with a mixer at its maximum loss, 19.2 and 20.5 dB. **This leaves about 2.4 dB between the expected small-signal gain and the typical requirement, and none at the worst corner.** The GRF2013's gain and compression at 915 MHz on 3.0 V are still unread (04-DAT-1), so this stage is not closed. If the part gives less at 915 MHz, the LO level (stage 02) carries the difference: each dB missing here is one dB more LO.

Assumption in `efficiency_budget.py`: on 3.0 V and into compression U8 delivers +15.5 dBm at 35 mA (35.5 mW from 105 mW, 34 %), scaled from the datasheet's 39.5 % at its 5 V compression point, with output proportional to the quiescent current. That gives 76 mW (25 mA) at the design point and 101 mW (34 mA) with the board at 60 °C and V_PA at its minimum. The ceiling of the part on 3.0 V is taken as 60 mW of output and has not been read from data.

What the chain costs the system (`results/efficiency_budget.txt`; the LO chain's extra current is included):

| Operating point of the final (+28.0 dBm) | Drive | Driver, DC | Overhead from the cell | Battery-to-RF at a 3.0 / 3.7 / 4.2 V cell |
|---|---|---|---|---|
| Design point: typical curves, 8.28 V, board 25 °C | 25.7 mW | 76 mW, 25 mA | 236 mW | 50.1 / 50.9 / 51.3 % |
| Board 60 °C | 31.1 mW | 92 mW, 31 mA | 254 mW | 49.0 / 49.8 / 50.3 % |
| Board 60 °C, V_PA 8.05 V | 34.7 mW | 103 mW, 34 mA | 265 mW | 49.5 / 50.2 / 50.7 % |

Every 5 mW of drive is 15 mW of driver supply and about 0.6 points of battery-to-RF efficiency. The driver's efficiency (34 %, assumed) is therefore worth reading from data before anything else in this stage: at 40 % the design point would gain 0.5 points.

## 4. Tasks

1. **04-DAT-1, data and sourcing.** Download `GRF2013_SPARS.zip` and the three tune notes of §2. At 915 MHz and 3.0 V read gain, return losses, S12 and the stability factor for 15, 20, 30 and 40 mA; from the curves read OP1dB, saturated power and supply current under compression. Set the VENABLE resistor and the choke; put the measured efficiency into `efficiency_budget.py` (`ETA_DRIVER`) and re-run it. Record the lifecycle status from Guerrilla RF and stock at two distributors, with the date. If the compressed gain at 915 MHz is below 18 dB, state the LO level that stage 02 must then deliver.
2. **04-EM-1, SAW footprint.** Vendor land pattern; ground pads to L2 with ≥ 2 vias each; input and output on opposite sides, ≥ 5 mm apart. EM of the footprint with the SAW as a 2-port from vendor S-parameters (scikit-rf cascade). Rejection at 1830 and 2745 MHz must not degrade by more than 5 dB.
3. **04-EM-2, driver.** EM of the U8 lands, choke and supply feed with the device as an S-parameter block. Gain and stability 10 MHz–6 GHz with the SAW's out-of-band impedance at its input and the stage-05 input match at its output.
4. **04-MEAS-1 (bench, prepared by the agent).** U8 output power and supply current versus quiescent current at 915 MHz and 3.0 V, into 50 Ω and into the stage-05 input match; harmonics at `RP_04_OUT`.

No harmonic-balance task: there is no nonlinear model for this part, and the stage does not need one.

## 5. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 04-1 | Output at `RP_04_OUT` into 50 Ω, 915 MHz, −1.5 dBm in | Adjustable +12 to +15.5 dBm through `DRV_TRIM` |
| 04-2 | Driver DC power | ≤ 80 mW at +14.1 dBm; ≤ 110 mW at +15.5 dBm |
| 04-3 | +3.0 V RF current of U8 | ≤ 40 mA |
| 04-4 | Stability with the SAW and the stage-05 input match, 10 MHz–6 GHz | K > 1 / μ > 1 |
| 04-5 | SAW rejection after layout, 1830 / 2745 MHz | within 5 dB of datasheet |
| 04-6 | Parts | Active and in stock at two distributors on the release date (00 §4.3) |

## 6. Deliverables

`src/params/stage04.yaml`; `src/geometry/stage04.py`; `src/em/stage04/…`; `src/circuit/stage04_cascade.py` (S-parameter cascade); `src/tests/test_stage04.py`; KiCad sub-sheet; `docs/stage04/REPORT.md`.

## 7. Open questions

1. Gain, compression and current of the GRF2013 at 915 MHz and 3.0 V (04-DAT-1). They decide the LO level and the real cost in the budget.
2. The driver could be fed from the cell directly (3.0–4.2 V is inside its range) to skip the buck's 10 % loss; its output would then follow the cell voltage.
3. With one block there is no pad between the SAW and the amplifier. If the SAW's out-of-band impedance upsets stability, a 1–2 dB pad at the driver input is the fix, paid for with LO level.
