# PRD 01 — Frequency reference and PLL (TCXO, ADF4106, loop filter)

**Read first:** `00_system/PRD.md`. EM work in this stage is limited to the VCO-to-PLL RF input path; the rest is circuit and layout.
**Prototype program:** `src/prototypes/pll_loop_filter.py` (counters and loop filter; output in `src/prototypes/results/pll_loop_filter.txt`).

## 1. Function and interfaces

| Signal | From / to | Level / spec |
|---|---|---|
| `REF_26M` | TCXO → ADF4106 REFIN (AC-coupled) | 26 MHz CMOS square wave, slew-limited by 220 Ω + 10 pF, ≥ 0.8 V p-p at REFIN |
| `REF_EXT` | SMA (optional) → jumper → REFIN | 10 MHz square, slew rate > 50 V/µs (ADF4106 requirement below 20 MHz) |
| `RF_FB` | Stage 02 PLL tap → ADF4106 RFIN A/B | −7 dBm nominal (datasheet window −10 to 0 dBm) |
| `VTUNE` | Loop filter → stage 02 varactor | 0.4–3.8 V |
| `SPI` (CLK/DATA/LE), `MUXOUT` (lock detect) | ADF4106 ↔ MCU (stage 07) | 2.8 V logic |
| Rails | +2.8 V SYN (AVDD/DVDD; datasheet range 2.7–3.3 V); VP = +5.0 V VP (an LDO from V_PA, stage 06; V_PA itself is 8.64 V and above the 5.5 V limit of VP) through 100 Ω + 10 µF | from stage 06. The VRM must be on before the PLL is asked to lock |

## 2. Design values

| Parameter | Value |
|---|---|
| TCXO | **ABRACON FT1MHUPM26.0-T1**: 26 MHz, ±2.5 ppm (−40…+85 °C), CMOS output, 1.68–3.63 V, 2.0 × 1.6 mm (Mouser listing; 1,790 in stock, Active), on +2.8 V SYN. Stratum 4 needs ±32 ppm. Aging, supply current, output rise time and phase noise to be read from its datasheet (01-DAT-1). **The output is a CMOS square wave:** the 35th harmonic of 26 MHz is 910 MHz, inside the band, so put 220 Ω + 10 pF at the output pin, keep the trace under 10 mm inside the guard ring, and measure the 910 MHz spur (01-MEAS). In-stock alternate with a clipped-sine output: ABRACON ATXAIG-13-A-26.000MHz-E05 (±0.5 ppm, 742 at Mouser); its supply range against 2.8 V is unchecked |
| R counter | 26 → f_PFD = 1 MHz |
| Prescaler | P = 8; N = B·P + A = 903…927 (915: B = 114, A = 3) |
| Charge pump | 5 mA (RSET 5.1 kΩ); VP = 5.0 V, compliance to about VP − 0.5 V |
| Loop | 100 kHz bandwidth, 50° phase margin, designed for Kvco = 26 MHz/V. With the selected varactor (hyperabrupt) Kvco is 19–35 MHz/V across the band and the varactor tolerance (`vco_tank.py`); measure in stage 02 and re-run the program |
| Loop filter (3rd-order passive), from `pll_loop_filter.py` | C1 68 pF, R2 4.7 kΩ, C2 910 pF, R3 3.6 kΩ, C3 33 pF → crossover 98 kHz, margin 50.5° at N = 915; 76–126 kHz and 49–50° for Kvco 19–35 MHz/V. The ADF4106 charge-pump current setting can pull the ends back toward 100 kHz if wanted (firmware, per channel) |
| Lock detect | Digital lock detect on MUXOUT; MCU gates PA bias on lock |

## 3. Sub-layouts

### 3.1 Reference island
- TCXO within 10 mm of REFIN; series 100 Ω + 1 nF AC coupling; ground guard ring with via fence.
- External-reference SMA through a 0 Ω jumper selection (two pads). An unused stub must be ≤ 3 mm.

### 3.2 Synthesizer and loop filter
- Loop filter components on the top layer between CP and the VTUNE output. The CP-to-C1 trace should be ≤ 5 mm.
- The `VTUNE` trace to stage 02 is guarded by ground on both sides and runs inside the stage-02 shield can boundary. Keep it away from the RF output path and the two switching converters (≥ 20 mm).
- Decoupling: 100 nF + 10 pF on each supply pin, vias in pad.

### 3.3 RF feedback input path (EM task)
- The `RF_FB` line from the stage-02 680 Ω tap to RFIN A runs as 50 Ω microstrip (2.08 mm wide, tapered to the pin pitch). Use the datasheet's input network: 100 pF coupling, 51 Ω termination, RFIN B AC-grounded via 100 pF.
- **Task 01-EM-1:** EM-solve the tap resistor, line and RFIN pad network (Palace driven, 0.5–3 GHz). Confirm the level at RFIN is between −10 and −3 dBm across 902–928 MHz, and that the tap loads the LO path by ≤ 0.3 dB. No adjoint tuning is needed; adjust the tap resistor value in scikit-rf.

## 4. Simulation tasks (circuit level)

0. **01-DAT-1 (first):** read the FT1MHUPM26.0-T1 datasheet: supply current, aging, output levels and rise time on 2.8 V, phase noise at 1 kHz and 10 kHz offset, start-up time. Confirm against the ADF4106 REFIN requirements (level, slew rate). Record with page references; re-confirm the part by a live page with a screenshot (00 §4.3).
1. **01-SIM-1:** promote `src/prototypes/pll_loop_filter.py` to `src/circuit/pll_loop.py` and extend it.
   - Open-loop gain and phase margin; closed-loop phase-noise contributions (TCXO, PFD floor, VCO from stage 02 measurements, R-noise).
   - Lock time for a 24 MHz worst-case jump.
2. **01-SIM-2:** reference spur estimate at ±1 MHz from charge-pump leakage and mismatch. Target ≤ −60 dBc at the antenna; this also has to pass the stage-05 harmonic and spur check.
3. **01-MEAS (first board):** level of the 910 MHz spur (35th harmonic of the 26 MHz CMOS reference) at the antenna with the PLL locked at 903, 910 and 927 MHz; pass at the PRD 00 spurious limit. If it fails, raise the series resistor at the TCXO output or change to the clipped-sine alternate.

## 5. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 01-1 | Phase margin / bandwidth, simulated with the measured Kvco at 902, 915 and 928 MHz | 45–55° / 75–130 kHz |
| 01-2 | Lock time, 903 → 927 MHz | ≤ 100 µs to within ±1 kHz |
| 01-3 | Reference spurs at ±1 MHz | ≤ −60 dBc |
| 01-4 | RFIN level over band (EM) | −10…−3 dBm |
| 01-5 | Integrated phase noise 10 kHz–1 MHz | ≤ 1° rms (adds ≤ 2 % EVM) |
| 01-6 | Carrier accuracy at 25 °C | ≤ ±3 ppm |

## 6. Deliverables

`src/params/stage01.yaml`; `src/circuit/pll_loop.py` (filter synthesis + phase-noise model); `src/em/stage01/palace/…` for the RFIN path; register map defaults in JSON for stage 07; KiCad sub-sheet and placement; `docs/stage01/REPORT.md`.
