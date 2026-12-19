# PRD 02 — Colpitts VCO, cascode buffer and LO output stage

**Read first:** `00_system/PRD.md` (§5 adjoint method).
**Prototype program:** `src/prototypes/vco_tank.py` (tank values and tuning range; output in `src/prototypes/results/vco_tank.txt`).
**Transistor:** Mini-Circuits SAV-541+ (E-pHEMT, SOT-343) for Q1 and all three buffer transistors (§2.1).
**LO:** 888–905 MHz and 936–942 MHz, 15 MHz below or above the carrier (PRD 01). **Level:** +6.3 dBm at `RP_02_LO`, +6 dBm at the mixer's LO port after 0.3 dB of line and PLL tap. In the mixer of PRD 03 the IF current switches the diodes and the output follows the LO level up to about +3 dBm and saturates above it; +6 dBm gives the level the driver needs (`digital_if_chain.py`). The LO stage runs saturated, which is fine for a constant-envelope carrier.
**Key risk:** injection pulling by the +28 dBm PA output. The VCO runs 15 MHz away from the transmitted frequency, which lowers the pulling (not yet calculated, 02-EM-4). Shielding and isolation are acceptance items, not nice-to-haves.

## 1. Function and interfaces

| Port | Description | Level / impedance |
|---|---|---|
| `VTUNE` | From the stage-01 loop filter | 0.4–3.8 V (charge pump runs from +5.0 V VP, an LDO from V_PA) |
| `LO_OUT` (`RP_02_LO`) | To the stage-03 mixer's LO port (`RP_03_LO`), 50 Ω microstrip | +6.3 dBm, 888–905 and 936–942 MHz |
| `RF_FB` | Series tap → stage 01 (value from task 01-EM-1) | −7 dBm into 50 Ω |
| Rails | +2.8 V VCO (VCO + cascode), +3.0 V RF (LO stage) | — |

## 2. Circuit (start values)

| Ref | Part | Value | Purpose |
|---|---|---|---|
| Q1 | Mini-Circuits SAV-541+ E-pHEMT (45 MHz–6 GHz; rated 5 V; §2.1) | I_D 6 mA at 2.8 V, V_GS set by a gate divider (enhancement mode, about +0.3 to +0.5 V; value from the datasheet curves, 02-DAT-1) | Common-drain Colpitts (Clapp form), tank gate-to-ground |
| L1 | Printed open loop on layer 1 over solid ground: 3.97 mm square (centre line), 0.30 mm trace; Q 161 smooth, 134 with the roughness factor 1.2 (field solution, `vco_tank.py`). Side and width are continuous variables in 02-EM-1 | 7.5 nH | Tank |
| C1 / C2 | C0G | 2.7 pF / 3.0 pF | Feedback divider (gate–source / source–ground); re-check against the SAV-541+ input capacitance (02-DAT-1) |
| C3 | C0G | 2.2 pF | Couples the varactor; sets the tuning range (`vco_tank.py`) |
| C4 | C0G across the tank, with a trim pad | 0.2 pF nominal, 0–0.5 pF select on test | Centres the band |
| D1 | MACOM MAVR-001350-12790T, silicon hyperabrupt, SC-79 | Typical C_T 11.4 pF at 0.5 V, 5.9 pF at 2 V, 3.4 pF at 3 V, 2.5 pF at 4 V (datasheet MAVR-0013xx Rev V11); used as 11.8 pF at 0.4 V and 2.66 pF at 3.8 V; R_S 0.78 Ω typical, 1.00 Ω maximum; package 0.6 nH, 0.10 pF | Tuning |
| R1 | Varactor feed | 10 kΩ | Isolates the loop filter |
| Tap | Source → 1 pF → cascode input | — | Light coupling to keep the tank Q |
| Q2a/Q2b | SAV-541+ cascode (common-source + common-gate) on +2.8 V VCO | ≈ 4 mA | Reverse isolation ≥ 40 dB; delivers about 0 to +2 dBm to Q2c |
| Q2c | SAV-541+ common-source LO stage on +3.0 V RF | Saturated; 9.7 mW from 3.0 V (3.2 mA) at 44 % efficiency (start value, `efficiency_budget.py`); bias and load from 02-SIM-1 | +6.3 dBm into 50 Ω |
| R_tap | Series resistor to the PLL line | Value from 01-EM-1 (PRD 01 §3.3) | −7 dBm to RFIN |

### 2.1 Transistor and supply risk

**Mini-Circuits SAV-541+**: active, 7,569 in stock at DigiKey (product page opened in the browser on 12 December 2026, screenshot `03_SAV-541+_digikey_ACTIVE_7569.png`); lead time 16 weeks; four per unit. Discrete RF bipolar transistors are end-of-life or in last-buy across vendors (00 §4.3), so this E-pHEMT is the one discrete RF transistor type in the design, and it is covered by a lifetime buy. A GRF2013 gain block is not used as the LO stage: it draws at least 15 mA (45 mW on 3.0 V, PRD 04 §2), against the 9.7 mW of a saturated discrete stage at +6.3 dBm in the budget (PRD 06 §4).

SAV-541+, from the DigiKey page and the Mini-Circuits datasheet front page: enhancement-mode pHEMT, SOT-343, 45 MHz to 6 GHz, characterised at 3 V / 60 mA, rated 5 V. Everything else needed here is **not yet read from the datasheet** and is task 02-DAT-1: V_GS for 4 and 6 mA and for the LO stage's bias (about 3 mA) at 2 to 3 V; S-parameters at those biases; input capacitance (it loads C1); maximum gate current and gate voltage; noise data. No value in this stage may be taken from memory.

Design consequences of an E-pHEMT oscillator and buffer, all to be closed by 02-DAT-1 and 02-SIM-1:
- **Bias:** an enhancement-mode FET needs a positive gate voltage from a divider on the regulated +2.8 V rail, with a source resistor for DC feedback. The gate takes no DC current, so the dividers can be 100 kΩ class.
- **Flicker noise:** GaAs pHEMTs have a higher 1/f corner than silicon bipolar transistors, so close-in phase noise is poor open-loop. Inside the PLL bandwidth (PRD 01) the synthesizer sets the noise; outside it the tank Q does. The requirement is on integrated phase error and adjacent-channel noise at the system level (PRD 00), so 02-SIM-1 must show the phase-noise profile with a noise model that includes flicker, or 02-MEAS-1 must measure it. This is the main technical risk of the replacement.
- **Models:** Mini-Circuits publishes S-parameters; a non-linear model in an open format has not been confirmed. If none exists, fit an open Angelov or Curtice model to the datasheet I–V and S-parameter data and say so (same rule as the final, PRD 05).
- **Voltage:** rated 5 V; the rails here are 2.8 V and 3.0 V, and the LO stage's drain swing must stay under the rating (about 2 × 3.0 V peak in a saturated stage: check against the absolute maximum, 02-DAT-1; if it does not pass, run Q2c at lower swing with a lower load line and more current, and re-run `efficiency_budget.py`).

Supply note: four per unit at about $2.55 each. Alternates are not evaluated; any alternate needs its own live check (00 §4.3).

**Varactor:** MACOM MAVR-001350-12790T, 9,719 in stock at Mouser under the In Stock and Active filters (`16_MAVR-001350-12790T_mouser_ACTIVE_INSTOCK_9719.png`). The C–V values in §2 are the datasheet's typical table; the tolerance on C_T at 0.5 V is 9.5 to 13.5 pF, so 02-SIM-1 must run the tank at both ends, and the 0.6 nH package inductance must be in the EM and circuit models (it raises the effective capacitance at 915 MHz by about 4 % at 11.8 pF).

Targets, from `vco_tank.py` (MAVR-001350 C–V table, its 0.6 nH package inductance and its capacitance limits): **L1 7.5 nH, C3 2.2 pF, C4 0.2 pF**; C3 is the E24 value of the C3 solved for a window 10 MHz outside the LO band (878–952 MHz). Tuning window 881.3–961.5 MHz over 0.4–3.8 V typical, 887.5–975.6 MHz and 876.3–949.1 MHz at the varactor's low and high capacitance limits. The LO band, 888–942 MHz, is inside it: 6.7 MHz from the lower edge and 19.5 MHz from the upper edge for a typical part, **0.5 MHz from the lower edge at the low capacitance limit** (888 MHz at 0.43 V) and 7.1 MHz from the upper edge at the high limit. The LO frequencies sit at 0.43–3.46 V over the tolerance. **Kvco is not constant: 15–37 MHz/V across the LO frequencies for a typical part, 14.9–38.2 MHz/V over the tolerance**, lowest at 888 MHz and highest at 936–942 MHz; the loop filter is designed for that range (PRD 01). L ± 2 % and ± 0.1 pF of parasitic each move the window by about 10 MHz; with L −2 % or −0.1 pF the lower edge moves to 890–892 MHz and with both to 901 MHz, and with L +2 % and +0.1 pF together the upper edge falls to 939 MHz; the C4 trim (0–0.5 pF) corrects each. The tank is re-centred in task 02-SIM-2. The tank parasitic (0.8 pF) is an estimate that task 02-EM-1 replaces: the printed loop L1 accounts for 0.19 pF of it (a third of its 0.56 pF stray capacitance, field solution), which leaves 0.61 pF for the transistor input and the pads; the tolerance cases scale the typical C–V curve, which is an assumption about how real parts spread.

## 3. Sub-layouts

### 3.1 Tank (EM + adjoint task)
- The resonator is the printed loop L1 (outline 4.27 × 4.27 mm), the C1/C2/C3 pads, the varactor pads and the via to ground. A printed tank inductor is repeatable and tunable by geometry.
  - Shape: single-turn rectangular loop, trace width `lt_w` [0.4, 1.2] mm, outer length `lt_len` [4, 12] mm, gap `lt_gap` [0.3, 1.0] mm.
  - Return via: 2 × 0.3 mm vias.
- Keep the ground plane under the tank solid. No other traces within 3 mm of the loop.
- **Task 02-EM-1:** 3D model of the tank + Q1 pads + C1/C2/C3/D1 as lumped ports. Extract the tank's 1-port impedance at the Q1 base pad vs frequency and varactor capacitance. The varactor is a lumped capacitor swept over its C-V range.
- **Task 02-OPT (adjoint):** controls `lt_len, lt_w, lt_gap` (+ C3 as a circuit variable). Objective:
  ```
  J = |f_res(Cv=Cv(0.4 V)) − 878 MHz|²/(1 MHz)² + |f_res(Cv=Cv(3.8 V)) − 952 MHz|²/(1 MHz)² − 0.01·Q_unloaded(915 MHz)
  ```
  f_res is found from the zero crossing of Im(Y_tank) including the transistor's input capacitance (from its S-parameters at 4 mA, task 02-DAT-1); use the adjoint gradient of Im(Y) at fixed frequency and the implicit-function rule for df_res/dp. Bounds as above.
- Expect manufacturing spread of ±2 % in L. Confirm that the LO frequencies stay inside 0.6–3.6 V of tuning range for the tolerance set in the acceptance table; re-run `vco_tank.py` with the extracted parasitics.

### 3.0 Data and sourcing (first)
- **Task 02-DAT-1:** read the SAV-541+ datasheet in full (bias curves, S-parameters at 4 and 6 mA and at the LO stage's bias, capacitances, absolute maximum ratings, noise) and the MAVR-001350 datasheet (C–V tolerance, Q), and record the values with page references; re-confirm both parts' status and stock by a live page with a screenshot (00 §4.3). Obtain S-parameter files and, if published, an open non-linear model. With the S-parameters at 6 mA and the §2 tank, compute the small-signal loop gain of the Colpitts at 888, 915 and 942 MHz: it must be ≥ 3. If it is not, raise the current or the C1/C2 ratio and re-run `vco_tank.py`; if that fails, raise it before layout.
- **Task 02-SIM-1:** large-signal simulation of the oscillator, cascode and LO stage in an open simulator (ngspice or Xyce harmonic balance) with the SAV-541+ model from 02-DAT-1, or one fitted to its datasheet curves if no open model exists (state which). Report: start-up; tuning curve and Kvco at the LO frequencies 888, 905, 936 and 942 MHz for the varactor at both capacitance limits; LO power, drain voltage swing against the 5 V rating and DC current of Q2c; phase noise at 10 kHz, 100 kHz and 1 MHz with a noise model that includes the flicker corner. Q2c is biased and matched for +6.3 dBm here: hand estimate of its load, (3.0 − 0.3)² / (2 × 4.3 mW) ≈ 850 Ω for a full swing on the 3.0 V rail, so the drain choke (47 nH, about 270 Ω at 915 MHz) becomes part of the match or is replaced, and the bias is set for the 3.2 mA of the budget. Pass: +6.3 dBm ± 1 dB from ≤ 3.5 mA, peak drain voltage inside the absolute maximum, phase noise inside the PRD 00 budget once the loop of PRD 01 is applied.
- **Task 02-SIM-2:** re-centre the tank on the LO band. At the varactor's low capacitance limit the lower edge of the window is 0.5 MHz below 888 MHz and the tuning voltage there is 0.43 V, outside the 0.6–3.6 V of 02-1. Choose C3 and C4 (one capacitor at a time, E24 and the trim) and, if needed, L1, so that 888–942 MHz stays inside 0.6–3.6 V at both capacitance limits with the trim covering L ± 2 % and ± 0.1 pF; a narrower Kvco range also helps the loop (PRD 01 task 01-SIM-3). Re-run `vco_tank.py` and `pll_loop_filter.py`.
- **Task 02-MEAS-1 (first board):** free-running phase noise and tuning curve of the VCO; LO power and current. This replaces the flicker-noise model of 02-SIM-1, which is the least certain input.

### 3.2 Buffer and LO stage
- Cascode Q2a/Q2b directly adjacent to the tap; LO stage Q2c next. Drain chokes 47 nH on Q2a/Q2b, 100 pF + 10 nF decoupling; Q2c's choke and load from 02-SIM-1.
- Output match Q2c → 50 Ω (`RP_02_LO`) for +6.3 dBm, from 02-SIM-1. Hand calculation for an L-match from the 850 Ω estimate: Q = 4.0, about 35 nH series and 0.8 pF shunt at the drain, less the transistor's output capacitance; it covers 888–942 MHz.
- **Task 02-EM-2:** EM of the output match + LO line to the stage-03 boundary. Tune the output match with adjoint optimisation of its printed-line length if a printed series element is used. Otherwise tune C/L values in scikit-rf against the EM S-parameters.

### 3.3 Shielding and isolation (EM task)
- Shield can over Q1, tank, cascode and the loop filter (stage 01 loop-filter side); fence of vias at ≤ 2 mm pitch around the can footprint.
- **Task 02-EM-3:** with the can lid in the model, compute the cavity's first resonant mode (Palace eigenmode). It must be > 3 GHz, or above 1.2 GHz with absorber; report which.
- **Task 02-EM-4:** coupling from the stage-05 output network (port at `RP_05_OUT` driven at +28 dBm equivalent) to the Q1 base node. The final's output is 15 MHz from the oscillator frequency, so the injected signal is off-frequency for the tank. This needs a combined board-level model or a reduced model with both stages. Target ≤ −110 dB coupling (power at tank / power out). Report the expected pulling frequency shift with the Adler estimate using the tank's loaded Q.

## 4. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 02-1 | Tuning range (EM + device model) | covers the LO frequencies 888–942 MHz within 0.6–3.6 V, with ±2 % L spread or ±0.1 pF; both together with the C4 trim |
| 02-2 | Kvco at 888, 905, 936 and 942 MHz | inside the range for which the loop meets 01-1 (PRD 01 task 01-SIM-3) |
| 02-3 | Tank unloaded Q at 915 MHz | ≥ 60 (printed) / ≥ 45 (chip) |
| 02-4 | LO output at `RP_02_LO` | +6.3 ± 1 dBm into 50 Ω, 888–905 and 936–942 MHz, from ≤ 3.5 mA at 3.0 V |
| 02-5 | Reverse isolation, `RP_02_LO` → tank | ≥ 40 dB |
| 02-6 | Coupling PA output → tank (02-EM-4) | ≤ −110 dB; pulling estimate with the 15 MHz offset (Adler) ≤ 1 kHz |
| 02-7 | Shield-can first mode | > 3 GHz (or documented absorber solution) |
| 02-8 | Taylor test for 02-OPT | passes (00 §5.5) |
| 02-9 | Small-signal loop gain of the oscillator, 888–942 MHz, with the SAV-541+ S-parameters at 6 mA | ≥ 3 |
| 02-10 | Transistor sourcing | Active at the maker and in stock at two distributors on the release date (00 §4.3) |

## 5. Deliverables

`src/params/stage02.yaml`; `src/geometry/stage02.py` (tank, output match, can footprint); `src/em/stage02/…`; `src/tests/test_stage02.py`; KiCad footprints; `docs/stage02/REPORT.md` including the measured-Kvco handoff to stage 01.
