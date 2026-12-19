# PRD 04 — Two SAW filters and the driver (one Guerrilla RF GRF2013 gain block, no pre-driver)

**Read first:** `00_system/PRD.md` (§4.3 parts rule). All signals here are constant-envelope; the driver runs compressed. It runs from +3.0 V RF (buck), never from the VRM.
**Prototype programs:** `src/prototypes/final_stage_drive.py` (drive the final needs, from the EPC2038 datasheet curves), `src/prototypes/digital_if_chain.py` (level from stage 03 and the gain this stage needs; masks with one and two SAWs), `src/prototypes/efficiency_budget.py` (what this stage costs).

**Architecture (owner's decision).** No transistor and no pre-driver after the SAW: the driver is one MMIC gain block of about 20 dB, because discrete RF bipolar transistors are being discontinued across vendors (00 §4.3). The level it needs at its input comes from stage 03: the IF current switches the diode mixer, whose output follows the +6 dBm LO, −1.9 dBm at `RP_03_RF`. Two SAWs in series remove the image and the stream's noise that the saturated final would otherwise mix above 960 MHz; with one, channels 920–927 MHz miss that limit (PRD 03 §2.4).

## 1. Function and interfaces

| Port | Description | Level |
|---|---|---|
| `RP_04_IN` | From stage 03 `RP_03_RF`, 50 Ω, to FL1 | −1.9 dBm typical; −2.8 dBm with the IF buffer at its data-sheet limits (PRD 03 §2.3) |
| `RP_04_SAW_OUT` | FL2 output pad = driver input | −5.9 dBm typical (two SAWs at 2.0 dB); −7.9 dBm with both at their 3.0 dB maximum |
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

**Not read yet (the curves and tune notes are PDFs and images): gain, compression point, saturated power and supply current at 915 MHz on 3.0 V.** The 18.5 dB figure is at 1.9 GHz; about 20 dB is expected at 915 MHz, and §3 assumes it. Its lifecycle status is not stated on the maker's page. Task 04-DAT-1 settles all of this before layout.

## 3. Circuit (start values)

| Ref | Part | Start values | Level |
|---|---|---|---|
| FL1, FL2 | **RFMi SF2098H** SAW, two in series, 902–928 MHz, 2 dB, 50 Ω, 2.0 × 1.6 mm (Mouser listing; 52,747 in stock, Active). Datasheet (RFM edition of 9/20/11): loss 2.0 dB typical, 3.0 dB maximum; ripple 0.8 dB typical, 1.5 dB maximum; input +15 dBm maximum in the passband; attenuation minimum / typical 40 / 55 dB at 10–857.5 MHz, 35 / 48 dB at 857.5–882.5 and 970–1005 MHz, 45 / 52 dB at 1005–1110 MHz, 30 / 35 dB at 1110–3000 MHz (covers 1830 and 2745 MHz). Nothing is guaranteed at 882.5–902 and 928–970 MHz. Confirm against the current RFMi edition (04-DAT-1) | 50 Ω line between them, as short as the layout allows (04-EM-1) | −1.9 → −3.9 → −5.9 dBm |
| U8 | GRF2013 driver on +3.0 V RF, 15–40 mA set by `DRV_TRIM` | 100 pF DC blocks, bias choke and decoupling per the 700–900 MHz tune note, series resistor at VENABLE per the datasheet curves | −5.9 → +14.1 dBm (up to +15.4 dBm hot); about 20 dB expected, 20.0–21.3 dB needed compressed (table below) |
| M2 | π footprint at the output, fitted as a through (0 Ω, no shunts) | — | For an output match only if 04-MEAS-1 shows one is needed |

Gain budget (`digital_if_chain.py`): compressed gain the driver needs, and in brackets the margin against the 20 dB expected.

| Drive of the final | Stage 03 output | SAWs at 2.0 dB each (typical) | SAWs at 3.0 dB each (maximum) |
|---|---|---|---|
| +14.10 dBm, design point | −1.9 dBm, buffer typical | **20.0 dB (+0.0)** | 22.0 dB (−2.0) |
| +14.10 dBm, design point | −2.8 dBm, buffer at its data-sheet limits | 20.9 dB (−0.9) | 22.9 dB (−2.9) |
| +15.40 dBm, board 60 °C and V_PA 8.05 V | −1.9 dBm | 21.3 dB (−1.3) | 23.3 dB (−3.3) |
| +15.40 dBm, board 60 °C and V_PA 8.05 V | −2.8 dBm | 22.2 dB (−2.2) | 24.2 dB (−4.2) |

**The design point has no margin, and the other rows are short.** The GRF2013's gain and compression at 915 MHz on 3.0 V are still unread (04-DAT-1), so this stage is not closed; that reading decides it. The lever is the LO: the mixer's output follows it, and +10 dBm at the mixer gives −0.1 dBm, 1.8 dB more (PRD 03 §2.3), for about 15 mW more of LO stage at the same 44 %. The mixer cannot simply be driven harder by the IF: the ring saturates above about +3 dBm of LO for the IF current the buffer gives.

Assumption in `efficiency_budget.py`: on 3.0 V and into compression U8 delivers +15.5 dBm at 35 mA (35.5 mW from 105 mW, 34 %), scaled from the datasheet's 39.5 % at its 5 V compression point, with output proportional to the quiescent current. That gives 76 mW (25 mA) at the design point and 101 mW (34 mA) with the board at 60 °C and V_PA at its minimum. The ceiling of the part on 3.0 V is taken as 60 mW of output and has not been read from data.

What the chain costs the system (`results/efficiency_budget.txt`; the LO stage and the IF buffer are included):

| Operating point of the final (+28.0 dBm) | Drive | Driver, DC | Overhead from the cell | Battery-to-RF at a 3.0 / 3.7 / 4.2 V cell |
|---|---|---|---|---|
| Design point: typical curves, 8.28 V, board 25 °C | 25.7 mW | 76 mW, 25 mA | 231 mW | 50.3 / 51.1 / 51.6 % |
| Board 60 °C | 31.1 mW | 92 mW, 31 mA | 248 mW | 49.2 / 50.0 / 50.5 % |
| Board 60 °C, V_PA 8.05 V | 34.7 mW | 103 mW, 34 mA | 260 mW | 49.7 / 50.5 / 50.9 % |

Every 5 mW of drive is 15 mW of driver supply and about 0.6 points of battery-to-RF efficiency. The driver's efficiency (34 %, assumed) is therefore worth reading from data before anything else in this stage: at 40 % the design point would gain 0.5 points.

## 4. Tasks

1. **04-DAT-1, data and sourcing.** Download `GRF2013_SPARS.zip` and the three tune notes of §2. At 915 MHz and 3.0 V read gain, return losses, S12 and the stability factor for 15, 20, 30 and 40 mA; from the curves read OP1dB, saturated power and supply current under compression. Set the VENABLE resistor and the choke; put the measured efficiency into `efficiency_budget.py` (`ETA_DRIVER`) and re-run it. Record the lifecycle status from Guerrilla RF and stock at two distributors, with the date. If the compressed gain at 915 MHz is below the 20.0 dB of the design point, state the LO level that stage 02 must then deliver (PRD 03 §2.3) and re-run `digital_if_chain.py` and `efficiency_budget.py`. Read the SF2098H's current RFMi edition: attenuation, passband ripple and group delay over 902–928 MHz (for PRD 03 task 03-SIM-1).
2. **04-EM-1, SAW footprints.** Vendor land pattern for FL1 and FL2; ground pads to L2 with ≥ 2 vias each; input and output of each on opposite sides, ≥ 5 mm apart; the line between them short. EM of the two footprints and that line with each SAW as a 2-port from vendor S-parameters (scikit-rf cascade): outside its band each SAW reflects, so the pair is checked as a cascade. Rejection at 1830 and 2745 MHz and from 928 to 1240 MHz must not degrade by more than 5 dB against the product of the two datasheet responses.
3. **04-EM-2, driver.** EM of the U8 lands, choke and supply feed with the device as an S-parameter block. Gain and stability 10 MHz–6 GHz with the SAW's out-of-band impedance at its input and the stage-05 input match at its output.
4. **04-MEAS-1 (bench, prepared by the agent).** U8 output power and supply current versus quiescent current at 915 MHz and 3.0 V, into 50 Ω and into the stage-05 input match; harmonics at `RP_04_OUT`.

No harmonic-balance task: there is no nonlinear model for this part, and the stage does not need one.

## 5. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 04-1 | Output at `RP_04_OUT` into 50 Ω, 915 MHz, −1.9 dBm at `RP_04_IN` | Adjustable +12 to +15.5 dBm through `DRV_TRIM` |
| 04-2 | Driver DC power | ≤ 80 mW at +14.1 dBm; ≤ 110 mW at +15.5 dBm |
| 04-3 | +3.0 V RF current of U8 | ≤ 40 mA |
| 04-4 | Stability with FL2 and the stage-05 input match, 10 MHz–6 GHz | K > 1 / μ > 1 |
| 04-5 | Rejection of the two SAWs after layout, 1830 / 2745 MHz and 928–1240 MHz | within 5 dB of the product of the datasheet responses |
| 04-6 | Parts | Active and in stock at two distributors on the release date (00 §4.3) |

## 6. Deliverables

`src/params/stage04.yaml`; `src/geometry/stage04.py`; `src/em/stage04/…`; `src/circuit/stage04_cascade.py` (S-parameter cascade); `src/tests/test_stage04.py`; KiCad sub-sheet; `docs/stage04/REPORT.md`.

## 7. Open questions

1. Gain, compression and current of the GRF2013 at 915 MHz and 3.0 V (04-DAT-1). They decide the LO level (+6 to +10 dBm at the mixer) and the real cost in the budget.
2. The driver could be fed from the cell directly (3.0–4.2 V is inside its range) to skip the buck's 10 % loss; its output would then follow the cell voltage.
3. With one block there is no pad between FL2 and the amplifier. If the SAW's out-of-band impedance upsets stability, a 1–2 dB pad at the driver input is the fix, paid for with LO level (PRD 03 §2.3).
