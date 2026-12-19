# PRD 01 — Frequency reference and PLL (TCXO, ADF4106, loop filter)

**Read first:** `00_system/PRD.md`. EM work in this stage is limited to the VCO-to-PLL RF input path; the rest is circuit and layout.
**Prototype program:** `src/prototypes/pll_loop_filter.py` (counters and loop filter for the LO plan, Kvco range read from `results/vco_tank.json`; output in `src/prototypes/results/pll_loop_filter.txt`).
**What the PLL makes:** the LO of the digital IF modulator (PRD 03), 15 MHz from the carrier: 888–905 MHz (LO below the carrier) for channels 903–920 MHz, 936–942 MHz (LO above it) for 921–927 MHz. The same TCXO clocks the MCU, whose PLL makes the 78 MHz bit clock of the IF stream, so the IF and the LO come from one reference.

## 1. Function and interfaces

| Signal | From / to | Level / spec |
|---|---|---|
| `REF_26M` | TCXO → ADF4106 REFIN (AC-coupled) | 26 MHz CMOS square wave, slew-limited by 220 Ω + 10 pF, ≥ 0.8 V p-p at REFIN |
| `REF_MCU` | TCXO → STM32U545 HSE input (OSC_IN, external clock in bypass mode), stage 07 | 26 MHz; the MCU's PLL makes 156 MHz system clock and 78 MHz SPI clock from it. Level and duty-cycle requirements of the HSE bypass input, and whether one TCXO output drives both loads through the 220 Ω + 10 pF, are task 01-DAT-1 |
| `REF_EXT` | SMA (optional) → jumper → REFIN | 10 MHz square, slew rate > 50 V/µs (ADF4106 requirement below 20 MHz) |
| `RF_FB` | Stage 02 PLL tap on the +6.3 dBm LO line → ADF4106 RFIN A/B | −7 dBm nominal (datasheet window −10 to 0 dBm), 888–942 MHz |
| `VTUNE` | Loop filter → stage 02 varactor | 0.6–3.6 V (criterion 02-1); the LO frequencies sit at 1.12–3.26 V over the varactor tolerance (`vco_tank.py`), inside the charge pump's 0.5 V to VP − 0.5 V |
| `SPI` (CLK/DATA/LE), `MUXOUT` (lock detect) | ADF4106 ↔ MCU (stage 07) | 2.8 V logic |
| Rails | +2.8 V SYN (AVDD/DVDD; datasheet range 2.7–3.3 V); VP = +5.0 V VP (an LDO from V_PA, stage 06; V_PA itself is 8.64 V and above the 5.5 V limit of VP) through 100 Ω + 10 µF | from stage 06. The VRM must be on before the PLL is asked to lock |

## 2. Design values

| Parameter | Value |
|---|---|
| TCXO | **ABRACON FT1MHUPM26.0-T1**: 26 MHz, ±2.5 ppm (−40…+85 °C), CMOS output, 1.68–3.63 V, 2.0 × 1.6 mm (Mouser listing; 1,790 in stock, Active), on +2.8 V SYN. Stratum 4 needs ±32 ppm. Aging, supply current, output rise time and phase noise to be read from its datasheet (01-DAT-1). **The output is a CMOS square wave:** the 35th harmonic of 26 MHz is 910 MHz, inside the band, so put 220 Ω + 10 pF at the output pin, keep the trace under 10 mm inside the guard ring, and measure the 910 MHz spur (01-MEAS). In-stock alternate with a clipped-sine output: ABRACON ATXAIG-13-A-26.000MHz-E05 (±0.5 ppm, 742 at Mouser); its supply range against 2.8 V is unchecked |
| R counter | 26 → f_PFD = 1 MHz |
| Prescaler, N counter | P = 8; N = B·P + A = LO in MHz: 888…905 and 936…942 (channel 903: N 888, B 111, A 0; channel 915: N 900, B 112, A 4; channel 920: N 905, B 113, A 1; channel 921: N 936, B 117, A 0; channel 927: N 942, B 117, A 6). Prescaler output 111–118 MHz (300 MHz maximum) |
| Charge pump | R_SET 5.1 kΩ: I_CP max = 25.5 V / R_SET = 5 mA (ADF4106 data sheet Rev. F, page 7). Current Setting 1, CPI3–CPI1 in the function latch (DB17–DB15; Table 9, page 15: 0.625 mA × (code + 1)), **set per channel by the firmware** (PRD 07 §3): channel 903 (LO 888 MHz) 111 = 5 mA; channels 904–912 (LO 889–897 MHz) 110 = 4.375 mA; channels 913–927 (LO 898–905 and 936–942 MHz) 101 = 3.75 mA (`results/pll_loop_filter.json`). Fastlock off (F4 = 0, CP gain 0), so Current Setting 1 is always in use (Table 8, page 14). Typical accuracy 2.5 % absolute, 1.5 % over VCP (0.5 V to VP − 0.5 V), 2 % over temperature (page 3). VP = 5.0 V |
| Loop | Designed for the Kvco of `vco_tank.py` per LO frequency over the cases of criterion 02-1 (varactor over its capacitance tolerance; typical varactor with L1 ± 2 % or ± 0.1 pF of tank parasitic): 24.2–51.8 MHz/V in all, 24.2–35.2 MHz/V at 888 MHz, 28.4–51.8 MHz/V at 936–942 MHz, up to 1.81 : 1 at one LO frequency. Exact solution for 100 kHz crossover and 50° phase margin at N = 900 for a loop-gain product I_CP·Kvco = 140.5 mA·MHz/V, the value that gives the largest smallest margin to 75–130 kHz with the current chosen per LO frequency; C1, C2, R2 then fixed at E24 values one at a time. The Kvco range with which each LO frequency meets 01-1 at its current (criterion 02-2): 19.6–38.5 MHz/V at 888 MHz, 26.6–52.3 MHz/V at 905 MHz, 27.5–54.1 MHz/V at 936 MHz, 27.7–54.4 MHz/V at 942 MHz; every LO frequency in `results/pll_loop_filter.json` |
| Loop filter (3rd-order passive), from `pll_loop_filter.py` | C1 75 pF, R2 4.3 kΩ, C2 910 pF, R3 3.6 kΩ, C3 33 pF → over all 25 LO frequencies and the Kvco of every 02-1 case: crossover 76.8–125.2 kHz, phase margin 47.6–49.3° (01-1: 75–130 kHz, 45–55°), 2.4 % above 75 kHz and 3.7 % below 130 kHz at the closest. Open-loop gain at the 1 MHz reference −28.4 dB at the highest I_CP·Kvco/N. Information, not in 01-1 as computed: the charge-pump current 6 % off (the typical accuracies added) gives 73.2–131.4 kHz |
| Lock detect | Digital lock detect on MUXOUT; MCU gates PA bias on lock |

## 3. Sub-layouts

### 3.1 Reference island
- TCXO within 10 mm of REFIN; series 100 Ω + 1 nF AC coupling; ground guard ring with via fence.
- External-reference SMA through a 0 Ω jumper selection (two pads). An unused stub must be ≤ 3 mm.

### 3.2 Synthesizer and loop filter
- Loop filter components on the top layer between CP and the VTUNE output. The CP-to-C1 trace should be ≤ 5 mm.
- The `VTUNE` trace to stage 02 is guarded by ground on both sides and runs inside the stage-02 shield can boundary. Keep it away from the RF output path and from the switching side of the two converters (their inductors and SW nodes face away from the PLL and VCO, PRD 06 §5).
- Decoupling: 100 nF + 10 pF on each supply pin, vias in pad.

### 3.3 RF feedback input path (EM task)
- The `RF_FB` line from the stage-02 tap (series resistor, value from 01-EM-1) to RFIN A runs as 50 Ω microstrip (2.08 mm wide, tapered to the pin pitch). Use the datasheet's input network: 100 pF coupling, 51 Ω termination, RFIN B AC-grounded via 100 pF.
- **Task 01-EM-1:** EM-solve the tap resistor, line and RFIN pad network (Palace driven, 0.5–3 GHz). Size the tap for −7 dBm at RFIN from the +6.3 dBm LO line, confirm the level at RFIN is between −10 and −3 dBm across 888–942 MHz, and that the tap and the line load the LO path by ≤ 0.3 dB (the allowance `LINE_DB` of `digital_if_chain.py`). No adjoint tuning is needed; adjust the tap resistor value in scikit-rf. Hand estimate for a plain series resistor into the 51 Ω termination: about 180 Ω gives −7 dBm but loads the line by about 0.9 dB, and about 280 Ω gives −10 dBm at about 0.6 dB; both exceed 0.3 dB. If no tap meets both, raise the LO stage's output by the difference (`LINE_DB`, then `digital_if_chain.py` and `efficiency_budget.py` are re-run) or take the tap from another point of the stage-02 chain, and record the choice.

## 4. Simulation tasks (circuit level)

0. **01-DAT-1 (first):** read the FT1MHUPM26.0-T1 datasheet: supply current, aging, output levels and rise time on 2.8 V, phase noise at 1 kHz and 10 kHz offset, start-up time. Confirm against the ADF4106 REFIN requirements (level, slew rate) and against the STM32U545's HSE bypass input (ST DS14216: input levels, duty cycle, frequency range), with both loads on the one output. Record with page references; re-confirm the part by a live page with a screenshot (00 §4.3).
1. **01-SIM-1:** promote `src/prototypes/pll_loop_filter.py` to `src/circuit/pll_loop.py` and extend it.
   - Open-loop gain and phase margin; closed-loop phase-noise contributions (TCXO, PFD floor, VCO from stage 02 measurements, R-noise).
   - Lock time for the worst-case jump of the LO plan, 888 → 942 MHz (54 MHz; channel 903 to 927).
2. **01-SIM-2:** reference spur estimate at ±1 MHz from charge-pump leakage and mismatch. Target ≤ −60 dBc at the antenna; this also has to pass the stage-05 harmonic and spur check.
3. **01-SIM-3:** loop response over the Kvco range, `pll_loop_filter.py` (result in §2): Kvco per LO frequency from `vco_tank.py` over the cases of 02-1, the charge-pump setting chosen per LO frequency from Table 9 of the data sheet and stored by the firmware (PRD 07 §3). The margin to 01-1 is small (2.4 % and 3.7 % of the crossover), and most of the Kvco spread at 936–942 MHz comes from the log-linear C–V table (PRD 02 §2). Re-run `vco_tank.py` and this program with the measured C–V curve and Kvco (02-SIM-1, 02-MEAS-1) and update the settings.
4. **01-MEAS (first board):** level of the 910 MHz spur (35th harmonic of the 26 MHz CMOS reference) at the antenna with the transmitter on channels 903, 910 and 927 MHz; pass at the PRD 00 spurious limit. If it fails, raise the series resistor at the TCXO output or change to the clipped-sine alternate.

## 5. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 01-1 | Phase margin / bandwidth, simulated with the measured Kvco at the LO frequencies 888, 905, 936 and 942 MHz | 45–55° / 75–130 kHz |
| 01-2 | Lock time, channel 903 → 927 MHz (LO 888 → 942 MHz) | ≤ 100 µs to within ±1 kHz |
| 01-3 | Reference spurs at ±1 MHz | ≤ −60 dBc |
| 01-4 | RFIN level over band (EM) | −10…−3 dBm |
| 01-5 | Integrated phase noise 10 kHz–1 MHz | ≤ 1° rms (adds ≤ 2 % EVM) |
| 01-6 | Carrier accuracy at 25 °C | ≤ ±3 ppm |

## 6. Deliverables

`src/params/stage01.yaml`; `src/circuit/pll_loop.py` (filter synthesis + phase-noise model); `src/em/stage01/palace/…` for the RFIN path; register map defaults in JSON for stage 07 (N, A, B and the charge-pump current per channel); KiCad sub-sheet and placement; `docs/stage01/REPORT.md`.
