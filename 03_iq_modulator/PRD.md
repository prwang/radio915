# PRD 03 — I/Q modulator: 90° hybrid, two level-10 diode mixers, Wilkinson combiner, baseband drive

**Read first:** `00_system/PRD.md`.
**Prototype program:** `src/prototypes/iq_combiner.py` (Wilkinson values, length per degree, EVM from I/Q errors; output in `src/prototypes/results/iq_combiner.txt`).
Modulation: O-QPSK with half-sine chips (constant envelope), 1 Mchip/s default (2 Mchip/s option). The synthesizer only generates CW; all modulation happens here.

## 1. Function and interfaces

| Port | Description | Level |
|---|---|---|
| `RP_03_LO` | From stage 02 `LO_OUT`, 50 Ω | +13 dBm (raised from +7.5 dBm on 11 December 2026; PRD 04 explains why) |
| `I_BB`, `Q_BB` | From the stage 07 DAC (8 Msps per channel) via reconstruction filter and V-to-I | ±9 mA half-sine into each mixer IF port (start value, §2.1; rated maximum 40 mA) |
| `RP_03_RF` | To stage 04 SAW input, 50 Ω | −1.5 dBm typical (−3.1 dBm at the mixer's maximum loss), §2.1 |

## 2. Circuit

| Ref | Part | Notes |
|---|---|---|
| HY1 | **TTM (Anaren) XC0900A-03S**, 3 dB 90° hybrid, 811–1000 MHz, insertion loss 0.12 dB (Mouser listing; 6,882 in stock, Active) | Isolated port: 50 Ω, 0402, via-in-pad |
| MX1, MX2 | **Mini-Circuits MCA1-24LH+** (level 10, 300–2400 MHz, IF DC–700 MHz; conversion loss 7.26 dB at 901 MHz in the typical-performance table, 6.5 dB typical and 8.9 dB maximum over the band; L–R isolation 42 dB at 901 MHz; IF current 40 mA maximum; 1 dB compression at +5 dBm input). Mouser: 255 in stock, Active: thin. The datasheet names MAC-24LH+ as its recommended replacement, same footprint (126 in stock at Mouser, $37.80): layout must take either | LO port from HY1 at about +9.0 dBm each (the hybrid and lines take 3.8 dB; the mixer is specified at +10 dBm, so read the loss at +7 and +10 dBm from the datasheet curves, 03-DAT-1); IF port = baseband current; RF port → combiner. Output level: `modulator_level.py`, §2.1 |
| CB1 | Lumped Wilkinson: 2 × 12.3 nH (0402 HQ) series arms, 2 × 2.46 pF shunts to ground, 100 Ω isolation | At 915 MHz Z = 70.7 Ω arms |
| BB filter | 3rd-order 3.0 MHz Bessel low-pass per channel (one filter for both chip rates, `dac_sample_rate.py`), then an op-amp V-to-I (±9 mA, DC-coupled with offset trim; op-amp not selected yet, 00 §4.3) | Offset trim nulls LO leakage |


### 2.1 Output level with the selected mixer
`modulator_level.py` computes the level from the MCA1-24LH+ datasheet (half-sine pulses of peak current I_pk on each IF port, both sidebands, quadrature sum in the Wilkinson, 0.3 dB combiner loss):

| IF drive (peak) | Below the mixer's 1 dB compression (11.2 mA) | `RP_03_RF`, loss 7.26 dB (typical at 901 MHz) | `RP_03_RF`, loss 8.9 dB (maximum) |
|---|---|---|---|
| ±7.5 mA | 3.5 dB | −3.1 dBm | −4.7 dBm |
| **±9 mA (new start value)** | 1.9 dB | **−1.5 dBm** | −3.1 dBm |
| ±10 mA | 1.0 dB | −0.6 dBm | −2.2 dBm |

Start value ±9 mA, giving −1.5 dBm typical (PRD 04 §3 sizes the driver for it). Compression of the pulse peaks in each mixer puts ripple on the envelope and changes the phase path slightly; everything after the SAW is saturated, so the ripple is removed, but the spectrum and the error vector must be checked: **task 03-SIM-2**, behavioural model of the mixer compression from the datasheet P1dB, O-QPSK spectrum and EVM at ±7.5, ±9 and ±10 mA, pass if 00 SYS spectrum limits hold and EVM ≤ the stage budget. If ±9 mA fails, fall back to ±7.5 mA and take the 1.6 dB from the driver or the LO.

**Task 03-DAT-1 (first):** read the MCA1-24LH+ and XC0900A-03S datasheets in full and record, with page references: conversion loss against LO power (+7 and +10 dBm) at 900 MHz, the IF port's impedance and DC resistance (it sets the V-to-I compliance), isolation, the hybrid's amplitude and phase balance, and both land patterns. Re-run `modulator_level.py` with those values. Re-confirm both parts and the MAC-24LH+ alternate by a live page with a screenshot (00 §4.3), because the mixer stock is thin.

## 3. Sub-layouts

### 3.1 LO split (HY1)
- Symmetric layout: equal-length 50 Ω lines from HY1 outputs to MX1/MX2 LO pins (length match ≤ 0.2 mm; 1° ≈ 0.61 mm at 915 MHz on 50 Ω).
- **Task 03-EM-1:** EM of HY1 footprint + both LO branches up to the mixer pins, with vendor S-parameters for HY1 cascaded in scikit-rf. Report amplitude and phase balance across 902–928 MHz.

### 3.2 Mixers and RF combine (EM + adjoint task)
- MX1/MX2 RF ports feed CB1 by equal-length lines; mirror-symmetric placement about the combiner axis.
- Option: realise the Wilkinson arms as printed 70.7 Ω λ/4 lines (1.17 mm wide, ≈ 56.4 mm, meandered) for better repeatability. Default is lumped. Decide on board area at layout start and record it in the YAML (`wilk_style`).
- **Task 03-OPT (adjoint, applies when `wilk_style = printed` or when the trace lengths between parts are tunable):**
  - Controls: `lo_branch_dl` (length difference between LO branches, [−3, 3] mm), `rf_branch_dl` ([−3, 3] mm), and for printed Wilkinson `wilk_arm_len` [54, 66] mm.
  - Objective at 902, 915, 928 MHz: `J = Σ_f [ (∠S_I − ∠S_Q − 90°)² /(1°)² + (|S_I|/|S_Q| − 1)²/(0.03)² ] + 10·Σ_f |S_iso|²`, where S_I and S_Q are the transmission from `RP_03_LO` through each mixer path (mixer modelled as a linear 2-port with its conversion-loss S-parameters at a fixed IF bias) to `RP_03_RF`.

### 3.3 Baseband
- I/Q traces from the DAC filter to the mixer IF pins: differential-pair routing not needed (single-ended), but equal length to ±1 mm and guarded. Keep them away from the LO and RF lines (≥ 5 mm), crossing only at 90°.

## 4. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 03-1 | Quadrature phase error (EM + vendor S-parameters), 902–928 MHz | ≤ 2° |
| 03-2 | Amplitude imbalance | ≤ 0.3 dB |
| 03-3 | Output level at `RP_03_RF` | −1.5 ± 1.5 dBm |
| 03-4 | LO leakage after offset trim | ≤ −30 dBc |
| 03-5 | Simulated EVM contribution (phase/amplitude error + leakage); `iq_combiner.py` gives 4.0 % for 2°, 0.3 dB and −30 dBc | ≤ 5 % |
| 03-6 | Wilkinson isolation at 915 MHz | ≥ 20 dB |
| 03-7 | Half-sine linearity at the higher level: third-harmonic content of the baseband envelope at `RP_03_RF` | ≤ −30 dBc; raise the IF current or go one mixer level up if not |

## 4.1 Open question

The higher carrier level needs mixers one class up and nearly twice the baseband current. The op-amps that drive it are on +2.8 V DIG, which the efficiency budget does not count (it excludes the MCU side). Report the added current.

## 5. Deliverables

`src/params/stage03.yaml`; `src/geometry/stage03.py`; `src/em/stage03/…`; `src/circuit/stage03_balance.py` (EVM estimate); `src/tests/test_stage03.py`; KiCad sub-sheet; `docs/stage03/REPORT.md`.
