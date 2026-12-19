# PRD 02 — Colpitts VCO, cascode buffer and LO output stage

**Read first:** `00_system/PRD.md` (§5 adjoint method).
**Prototype program:** `src/prototypes/vco_tank.py` (tank values and tuning range; output in `src/prototypes/results/vco_tank.txt`).
**Transistor:** Mini-Circuits SAV-541+ (E-pHEMT, SOT-343) for Q1 and all three buffer transistors (§2.1).
**LO:** 888–905 MHz and 936–942 MHz, 15 MHz below or above the carrier (PRD 01). **Level:** +6.3 dBm at `RP_02_LO`, +6 dBm at the mixer's LO port after 0.3 dB of line and PLL tap. In the mixer of PRD 03 the IF current switches the diodes and the output follows the LO level up to about +3 dBm and compresses above it (+0.75 dB of output for +1 dB of LO at +6 dBm, +2.1 dB for +4 dB up to +10 dBm; `diode_ring.py`). The LO level at the mixer is a design variable of `output_network_printed.py` between +6 dBm and the mixer's own level of +10 dBm, chosen with the driver's current; +6 dBm is the level of the stored design, and the driver's gain is still open at it (PRD 04, task 04-SIM-2). The LO stage runs saturated, which is fine for a constant-envelope carrier.
**Key risk:** injection pulling by the +28 dBm PA output. The VCO runs 15 MHz away from the transmitted frequency, which lowers the pulling (not yet calculated, 02-EM-4). Shielding and isolation are acceptance items, not nice-to-haves.

## 1. Function and interfaces

| Port | Description | Level / impedance |
|---|---|---|
| `VTUNE` | From the stage-01 loop filter | 0.6–3.6 V (criterion 02-1); the LO frequencies sit at 1.12–3.26 V over the varactor tolerance (`vco_tank.py`). The charge pump runs from +5.0 V VP (an LDO from V_PA) and holds its current from 0.5 V to VP − 0.5 V |
| `LO_OUT` (`RP_02_LO`) | To the stage-03 mixer's LO port (`RP_03_LO`), 50 Ω microstrip | +6.3 dBm, 888–905 and 936–942 MHz |
| `RF_FB` | Series tap → stage 01 (value from task 01-EM-1) | −7 dBm into 50 Ω |
| Rails | +2.8 V VCO (VCO + cascode), +3.3 V RF (LO stage) | — |

## 2. Circuit (start values)

| Ref | Part | Value | Purpose |
|---|---|---|---|
| Q1 | Mini-Circuits SAV-541+ E-pHEMT (45 MHz–6 GHz; rated 5 V; §2.1) | I_D 6 mA at 2.8 V, V_GS set by a gate divider (enhancement mode, about +0.3 to +0.5 V; value from the datasheet curves, 02-DAT-1) | Common-drain Colpitts (Clapp form), tank gate-to-ground |
| L1 | Printed open loop on layer 1 over solid ground: 3.34 mm square (centre line), 0.20 mm trace, outline 3.54 × 3.54 mm; Q 131 smooth, 109 with the roughness factor 1.2; stray capacitance 0.41 pF (field solution, `vco_tank.py`, where inductance and width are continuous variables) | 6.99 nH | Tank |
| C1 / C2 | C0G | 2.7 pF / 3.0 pF | Feedback divider (gate–source / source–ground); re-check against the SAV-541+ input capacitance (02-DAT-1) |
| C3 | Murata GJM1555C1H3R0WB01D, C0G 0402, ±0.05 pF | 3.0 pF | Couples the varactor; sets the tuning range (`vco_tank.py`) |
| C4 | Murata GJM1555C1HR20WB01D, C0G 0402, ±0.05 pF, across the tank on a trim pad | 0.2 pF nominal, 0–0.5 pF select on test | Centres the band |
| D1 | MACOM MAVR-001350-12790T, silicon hyperabrupt, SC-79 | Typical C_T 11.4 pF at 0.5 V, 5.9 pF at 2 V, 3.4 pF at 3 V, 2.5 pF at 4 V (datasheet MAVR-0013xx Rev V11); the LO frequencies use it between 1.12 and 3.26 V; R_S 0.78 Ω typical, 1.00 Ω maximum; package 0.6 nH, 0.10 pF | Tuning |
| R1 | Varactor feed | 10 kΩ | Isolates the loop filter |
| Tap | Source → 1 pF → cascode input | — | Light coupling to keep the tank Q |
| Q2a/Q2b | SAV-541+ cascode (common-source + common-gate) on +2.8 V VCO | ≈ 4 mA | Reverse isolation ≥ 40 dB; delivers about 0 to +2 dBm to Q2c |
| Q2c | SAV-541+ common-source LO stage on +3.3 V RF | Saturated, drain swing held to the 5 V rating: 1.67 V amplitude about the 3.328 V rail, 328 Ω load at the drain, 24.3 % efficiency, 5.3 mA (17.6 mW from 3.3 V) (`efficiency_budget.lo_stage`; bias and efficiency from 02-SIM-1) | +6.3 dBm into 50 Ω |
| R_tap | Series resistor to the PLL line | Value from 01-EM-1 (PRD 01 §3.3) | −7 dBm to RFIN |

### 2.1 Transistor and supply risk

**Mini-Circuits SAV-541+**: active, 7,569 in stock at DigiKey (product page opened in the browser on 12 December 2026, screenshot `03_SAV-541+_digikey_ACTIVE_7569.png`); lead time 16 weeks; four per unit. Discrete RF bipolar transistors are end-of-life or in last-buy across vendors (00 §4.3), so this E-pHEMT is the one discrete RF transistor type in the design, and it is covered by a lifetime buy. A GRF2013 gain block is not used as the LO stage: it draws at least 15 mA (50 mW on 3.3 V, PRD 04 §2), against the 17.6 mW of a saturated discrete stage at +6.3 dBm in the budget (PRD 06 §4).

SAV-541+, from the DigiKey page and the Mini-Circuits datasheet front page: enhancement-mode pHEMT, SOT-343, 45 MHz to 6 GHz, characterised at 3 V / 60 mA, rated 5 V. Everything else needed here is **not yet read from the datasheet** and is task 02-DAT-1: V_GS for 4 and 6 mA and for the LO stage's bias (about 5 mA at +6.3 dBm, PRD 02 §2.1) at 2.8 to 3.3 V; S-parameters at those biases; input capacitance (it loads C1); maximum gate current and gate voltage; noise data. No value in this stage may be taken from memory.

Design consequences of an E-pHEMT oscillator and buffer, all to be closed by 02-DAT-1 and 02-SIM-1:
- **Bias:** an enhancement-mode FET needs a positive gate voltage from a divider on the regulated +2.8 V rail, with a source resistor for DC feedback. The gate takes no DC current, so the dividers can be 100 kΩ class.
- **Flicker noise:** GaAs pHEMTs have a higher 1/f corner than silicon bipolar transistors, so close-in phase noise is poor open-loop. Inside the PLL bandwidth (PRD 01) the synthesizer sets the noise; outside it the tank Q does. The requirement is on integrated phase error and adjacent-channel noise at the system level (PRD 00), so 02-SIM-1 must show the phase-noise profile with a noise model that includes flicker, or 02-MEAS-1 must measure it. This is the main technical risk of the replacement.
- **Models:** Mini-Circuits publishes S-parameters; a non-linear model in an open format has not been confirmed. If none exists, fit an open Angelov or Curtice model to the datasheet I–V and S-parameter data and say so (same rule as the final, PRD 05).
- **Voltage:** rated 5 V; the rails here are 2.8 V and 3.3 V. Q2c's drain is fed from the 3.328 V rail through a choke and swings about it, so its peak is the rail plus the amplitude. `efficiency_budget.lo_stage` holds the peak at the 5 V rating: amplitude 1.67 V, load R_D = V1² / (2 P_out) = 328 Ω at +6.3 dBm (130 Ω at +10.3 dBm). The efficiency is the 44 % start value for a full swing on the rail (3.0 V, the hand estimate of 02-SIM-1) scaled with the amplitude for the same current waveform: 24.3 %, so 5.3 mA at +6.3 dBm. With the load sized for each level the rating bounds the swing, not the power; the LO's ceiling is the mixer's level, +10 dBm at the mixer (13.4 mA). The absolute maximum is read in 02-DAT-1 and the efficiency simulated in 02-SIM-1. **Criterion 02-4 (≤ 3.5 mA) is not met at this efficiency:** 3.5 mA gives +4.2 dBm at the mixer (owner's decision, BACKLOG item 8).

Supply note: four per unit at about $2.55 each. Alternates are not evaluated; any alternate needs its own live check (00 §4.3).

**Varactor:** MACOM MAVR-001350-12790T, 9,719 in stock at Mouser under the In Stock and Active filters (`16_MAVR-001350-12790T_mouser_ACTIVE_INSTOCK_9719.png`). The C–V values in §2 are the datasheet's typical table; the tolerance on C_T at 0.5 V is 9.5 to 13.5 pF, so 02-SIM-1 must run the tank at both ends, and the 0.6 nH package inductance must be in the EM and circuit models (it raises the effective capacitance at 915 MHz by 29 % at 11.4 pF and by 13 % at 5.9 pF, 7 % at 3.4 pF; `vco_tank.py` includes it).

Targets, from `vco_tank.py` (MAVR-001350 C–V table, its 0.6 nH package inductance and its capacitance limits; criterion 02-1): **L1 6.99 nH printed, C3 3.0 pF, C4 0.2 pF**, with C1/C2 2.7/3.0 pF and 0.61 pF for the transistor input and the pads (estimate, 02-EM-1) plus a third of the loop's stray capacitance, 0.75 pF of parasitic in all. C3 is the next E24 value above the smallest C3 (2.75 pF) that keeps the LO band 5 MHz inside the window over 0.6–3.6 V in every single case below and inside it with L and parasitic off together; with C3 fixed, the loop's inductance and width are optimised for the largest smallest margin plus 0.01·Q, with exact gradients (JAX) on a line model calibrated on the loop's field solution. The 5 MHz margin and the combined cases without the trim are the program's rule, stricter than 02-1, so that the trim stays free for the parasitic of 02-EM-1. The trace width ends at its lower bound, 0.20 mm (a third above the board's 0.1524 mm minimum trace): a narrower trace has less stray capacitance and so more margin, which outweighs Q at that weight; Q is 109 with roughness against the 60 of 02-3. Window over 0.6–3.6 V, with the margin of the LO band 888–942 MHz below and above:

| Case | Window over 0.6–3.6 V | Margin below / above | Tuning voltage at 888 / 905 / 936 / 942 MHz | Kvco there (MHz/V) |
|---|---|---|---|---|
| Varactor at its low capacitance limit (9.5 pF at 0.5 V) | 875.0–986.8 MHz | 13.0 / 44.8 MHz | 1.12 / 1.68 / 2.40 / 2.52 V | 26.2 / 37.9 / 48.3 / 50.8 |
| Typical | 865.3–968.3 MHz | 22.7 / 26.3 MHz | 1.56 / 2.04 / 2.73 / 2.85 V | 32.9 / 40.2 / 50.0 / 51.3 |
| Varactor at its high capacitance limit (13.5 pF) | 857.4–951.9 MHz | 30.6 / 9.9 MHz | 1.89 / 2.35 / 3.05 / 3.26 V | 32.9 / 40.5 / 28.4 / 29.1 |
| L1 +2 % | 856.8–958.8 MHz | 31.2 / 16.8 MHz | 1.82 / 2.25 / 2.91 / 3.04 V | 35.2 / 42.6 / 51.4 / 31.0 |
| L1 −2 % | 874.1–978.2 MHz | 13.9 / 36.2 MHz | 1.22 / 1.79 / 2.54 / 2.66 V | 24.2 / 35.7 / 48.1 / 49.7 |
| Parasitic +0.1 pF | 856.5–956.0 MHz | 31.5 / 14.0 MHz | 1.85 / 2.29 / 2.95 / 3.12 V | 34.7 / 41.9 / 49.9 / 29.3 |
| Parasitic −0.1 pF | 874.4–981.1 MHz | 13.6 / 39.1 MHz | 1.20 / 1.77 / 2.50 / 2.62 V | 24.6 / 36.2 / 48.3 / 50.6 |
| L1 +2 % and +0.1 pF, C4 0.2 pF | 848.1–946.6 MHz | 39.9 / 4.6 MHz | 2.09 / 2.50 / 3.24 / 3.44 V | 39.3 / 44.5 / 29.3 / 29.8 |
| L1 −2 % and −0.1 pF, C4 0.2 pF | 883.3–991.1 MHz | 4.7 / 49.1 MHz | 0.82 / 1.50 / 2.30 / 2.43 V | 22.5 / 30.7 / 45.5 / 47.1 |

Both combined cases are covered without the trim; the trim centres them at C4 0.03 pF and 0.40 pF (margins 25.2 and 23.2 MHz each side), inside its 0–0.5 pF. Over the varactor tolerance (swept in 41 steps) the LO frequencies sit at 1.12–3.26 V and **Kvco is 26.2–51.3 MHz/V**, lowest at 888 MHz and highest at 936–942 MHz; at one LO frequency it spreads by up to 1.76 : 1 (936–942 MHz, where the high-capacitance part tunes above 3.0 V and the C–V table's slope falls). That spread is the slope change at the 3.0 V point of a table interpolated log-linearly; the measured C–V curve of 02-SIM-1 / 02-MEAS-1 replaces it. The loop filter and the charge-pump current per channel are designed for this Kvco and for that of the L1 and parasitic cases (PRD 01 §2, which also gives the Kvco range per LO frequency that meets 01-1, criterion 02-2). Information, not a condition (`src/CLAUDE.md` rule 4): with a varactor limit stacked on L1 or the parasitic, the smallest margin is −1.8 MHz (high-capacitance limit and +0.1 pF, 940.2 MHz at 3.6 V) and +3.6 MHz at the lower edge (low-capacitance limit and −0.1 pF). The tank parasitic (0.61 pF for the transistor input and pads) is an estimate that task 02-EM-1 replaces; the tolerance cases scale the typical C–V curve, which is an assumption about how real parts spread.

## 3. Sub-layouts

### 3.1 Tank (EM + adjoint task)
- The resonator is the printed loop L1 (outline 3.54 × 3.54 mm), the C1/C2/C3 pads, the varactor pads and the via to ground. A printed tank inductor is repeatable and tunable by geometry.
  - Shape: single-turn square loop, trace width `lt_w` [0.20, 0.60] mm and side `lt_len` (from the inductance, 6.0–8.0 nH) as in `vco_tank.py`, terminal gap `lt_gap` [0.3, 1.0] mm.
  - Return via: 2 × 0.3 mm vias.
- Keep the ground plane under the tank solid. No other traces within 3 mm of the loop.
- **Task 02-EM-1:** 3D model of the tank + Q1 pads + C1/C2/C3/D1 as lumped ports. Extract the tank's 1-port impedance at the Q1 base pad vs frequency and varactor capacitance. The varactor is a lumped capacitor swept over its C-V range.
- **Task 02-OPT (adjoint):** controls `lt_len, lt_w, lt_gap` (+ C3 as a circuit variable). Objective:
  ```
  J = −t − 0.01·Q_unloaded(915 MHz),  t = smallest over the cases of vco_tank.py of (margin − required margin) [MHz],
  margin = 888 MHz − f_res(Cv(0.6 V)) and f_res(Cv(3.6 V)) − 942 MHz
  ```
  f_res is found from the zero crossing of Im(Y_tank) including the transistor's input capacitance (from its S-parameters at 4 mA, task 02-DAT-1); use the adjoint gradient of Im(Y) at fixed frequency and the implicit-function rule for df_res/dp. Bounds as above.
- Expect manufacturing spread of ±2 % in L. Confirm that the LO frequencies stay inside 0.6–3.6 V of tuning range for the tolerance set in the acceptance table; re-run `vco_tank.py` with the extracted parasitics.

### 3.0 Data and sourcing (first)
- **Task 02-DAT-1:** read the SAV-541+ datasheet in full (bias curves, S-parameters at 4 and 6 mA and at the LO stage's bias, capacitances, absolute maximum ratings, noise) and the MAVR-001350 datasheet (C–V tolerance, Q), and record the values with page references; re-confirm both parts' status and stock by a live page with a screenshot (00 §4.3). Obtain S-parameter files and, if published, an open non-linear model. With the S-parameters at 6 mA and the §2 tank, compute the small-signal loop gain of the Colpitts at 888, 915 and 942 MHz: it must be ≥ 3. If it is not, raise the current or the C1/C2 ratio and re-run `vco_tank.py`; if that fails, raise it before layout.
- **Task 02-SIM-1:** large-signal simulation of the oscillator, cascode and LO stage in an open simulator (ngspice or Xyce harmonic balance) with the SAV-541+ model from 02-DAT-1, or one fitted to its datasheet curves if no open model exists (state which). Report: start-up; tuning curve and Kvco at the LO frequencies 888, 905, 936 and 942 MHz for the varactor at both capacitance limits; LO power, drain voltage swing against the 5 V rating and DC current of Q2c; phase noise at 10 kHz, 100 kHz and 1 MHz with a noise model that includes the flicker corner. Q2c is biased and matched for +6.3 dBm here, with the load the 5 V rating allows: 1.67² / (2 × 4.27 mW) = 328 Ω at the drain (`efficiency_budget.lo_stage`), so the drain choke (47 nH, about 270 Ω at 915 MHz) becomes part of the match or is replaced; simulate its efficiency against the 24.3 % of the budget (5.3 mA). Pass: +6.3 dBm ± 1 dB from ≤ 3.5 mA, peak drain voltage inside the absolute maximum, phase noise inside the PRD 00 budget once the loop of PRD 01 is applied.
- **Task 02-SIM-2:** centring of the tank on the LO band, `vco_tank.py` (result in §2): C3 is the smallest E24 value that keeps 888–942 MHz 5 MHz inside the window over 0.6–3.6 V at both capacitance limits of the varactor and with L ± 2 % or ± 0.1 pF of parasitic, and inside it with both together without the trim; the printed loop is optimised with C3 fixed. Re-run it with the tank parasitics of 02-EM-1 and the measured C–V curve, then `pll_loop_filter.py`.
- **Task 02-MEAS-1 (first board):** free-running phase noise and tuning curve of the VCO; LO power and current. This replaces the flicker-noise model of 02-SIM-1, which is the least certain input.

### 3.2 Buffer and LO stage
- Cascode Q2a/Q2b directly adjacent to the tap; LO stage Q2c next. Drain chokes 47 nH on Q2a/Q2b, 100 pF + 10 nF decoupling; Q2c's choke and load from 02-SIM-1.
- Output match Q2c → 50 Ω (`RP_02_LO`) for +6.3 dBm, from 02-SIM-1. Hand calculation for an L-match from the 328 Ω load: Q = 2.4, about 20.5 nH series and 1.25 pF shunt at the drain, less the transistor's output capacitance; it covers 888–942 MHz.
- **Task 02-EM-2:** EM of the output match + LO line to the stage-03 boundary. Tune the output match with adjoint optimisation of its printed-line length if a printed series element is used. Otherwise tune C/L values in scikit-rf against the EM S-parameters.

### 3.3 Shielding and isolation (EM task)
- Shield can over Q1, tank, cascode and the loop filter (stage 01 loop-filter side); fence of vias at ≤ 2 mm pitch around the can footprint.
- **Task 02-EM-3:** with the can lid in the model, compute the cavity's first resonant mode (Palace eigenmode). It must be > 3 GHz, or above 1.2 GHz with absorber; report which.
- **Task 02-EM-4:** coupling from the stage-05 output network (port at `RP_05_OUT` driven at +28 dBm equivalent) to the Q1 base node. The final's output is 15 MHz from the oscillator frequency, so the injected signal is off-frequency for the tank. This needs a combined board-level model or a reduced model with both stages. Target ≤ −110 dB coupling (power at tank / power out). Report the expected pulling frequency shift with the Adler estimate using the tank's loaded Q.

## 4. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 02-1 | Tuning range (EM + device model) | covers the LO frequencies 888–942 MHz within 0.6–3.6 V at both capacitance limits of the varactor, with ±2 % L spread or ±0.1 pF; both together with the C4 trim |
| 02-2 | Kvco at 888, 905, 936 and 942 MHz | inside the range for which the loop meets 01-1 (PRD 01 task 01-SIM-3) |
| 02-3 | Tank unloaded Q at 915 MHz | ≥ 60 (printed) / ≥ 45 (chip) |
| 02-4 | LO output at `RP_02_LO` | +6.3 ± 1 dBm into 50 Ω, 888–905 and 936–942 MHz, from ≤ 3.5 mA at 3.3 V |
| 02-5 | Reverse isolation, `RP_02_LO` → tank | ≥ 40 dB |
| 02-6 | Coupling PA output → tank (02-EM-4) | ≤ −110 dB; pulling estimate with the 15 MHz offset (Adler) ≤ 1 kHz |
| 02-7 | Shield-can first mode | > 3 GHz (or documented absorber solution) |
| 02-8 | Taylor test for 02-OPT | passes (00 §5.5) |
| 02-9 | Small-signal loop gain of the oscillator, 888–942 MHz, with the SAV-541+ S-parameters at 6 mA | ≥ 3 |
| 02-10 | Transistor sourcing | Active at the maker and in stock at two distributors on the release date (00 §4.3) |

## 5. Deliverables

`src/params/stage02.yaml`; `src/geometry/stage02.py` (tank, output match, can footprint); `src/em/stage02/…`; `src/tests/test_stage02.py`; KiCad footprints; `docs/stage02/REPORT.md` including the measured-Kvco handoff to stage 01.
