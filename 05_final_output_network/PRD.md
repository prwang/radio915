# PRD 05 — Final stage: one EPC2038 (eGaN FET die), class F, on the regulated rail V_PA

**Priority:** highest. The judged figure is the battery-to-RF efficiency, ≥ 50 % on each channel with every converter included (SYS-3). The design of this stage minimises the power drawn from the cell for +28.0 dBm and holds SYS-3 on each channel together with the driver's conditions. **Open (PRD 04, task 04-SIM-2):** with −5.60 dBm at the driver's input from the two SAWs, `output_network_printed.py` finds no point that meets every condition: the GRF2013's compressed gain and SYS-3 cannot both hold. The network of §4.3 (`results/output_network_printed.json`) meets every other condition, with drain efficiency 80.81 / 78.63 / 81.63 % at 915 / 902 / 928 MHz (typical part, V_PA 8.64 V, board 25 °C).
**Gain:** 15.0 dB at the design point and 13.9–15.7 dB over −20 to +60 °C and the V_PA window, computed from the datasheet's typical curves (§2.1, §4.1). The datasheet gives no minimum or maximum transfer curve, so the part-to-part spread of the gain is not known until samples are measured (05-MEAS-1).
**Read first:** `00_system/PRD.md` (stackup, toolchain, adjoint method §5, provenance rule §4.1) and `src/CLAUDE.md` (binding rules for programs and documents).
**Prototype programs** (in `src/prototypes/`, stored outputs in `src/prototypes/results/`): `epc2038_sizing.py` (operating point, parasitic bounds), `epc2038_iv.py` (device curves from `data/epc2038_datasheet_curves.json`), `drain_hb.py` (harmonic balance of the drain), `output_network_printed.py` (output network, driver current, layout and picture), `meander_inductor.py` (field solver for the printed loops), `output_network_tuning.py` (tuning ranges against the device bounds), `input_stage.py` (input network from the driver to the gate; `src/prototypes/INPUT_STAGE.md`), `final_stage_drive.py` (drive, gain, drain efficiency into an idealised network), `efficiency_budget.py`, `vrm_spec.py`. Every start value below comes from one of them unless marked otherwise.

**Design rules for this stage (owner's requirements).**
- **No closed models.** The passives follow from the load line, from the datasheet's output-charge figures and from the die footprint. No vendor nonlinear model, no vendor S-parameters and no commercial simulator licence is needed to fix any part value. A harmonic-balance run with an open model built from datasheet curves (task 05-HB-1) only confirms waveforms; it must not move a passive by more than the tuning ranges of §4.6. If it does, the design is at fault and is raised, not patched.
- **Every inductor is printed.** No wound or chip inductor anywhere in the stage. Each inductor is one trace on layer 1; the ground on layer 2 stays solid under the whole stage.
- **The output network fits in 12 × 12 mm.** The input network, the output network and J1 together are information: on the system board the PA block sits rotated −90° with FL1 and FL2 above it, and the board placement governs (owner, 20 December 2026).
- **The harmonic mask is met by the network's own sections,** never by the self-resonance of an inductor: it must hold with the loops' stray capacitance 20 % off either way.
- **The mask is a design goal at nominal values.** Tolerance corners and unit spread are computed and reported; they are not design constraints until samples have been measured (`src/CLAUDE.md` rule 4).

**Goals of the design** (`output_network_printed.py`, `input_stage.py`, and the field step `src/em/stage05/ngsolve/lengths.py` with `analyse.py`).
- **Objective:** the least power from the cell for +28.0 dBm at the antenna, typical part at the design point, mean of the 902, 915 and 928 MHz channels.
- **Conditions:** the harmonic mask (2f −40 dBc, 3f–6f −70 dBc, 7f −55 dBc) at nominal values, with the loops' stray capacitance ×0.8 / 1.0 / 1.2 and with the harmonic currents of the balance itself; the 6 V gate rating (the RDS(on)-maximum part at the lowest V_PA and a 60 °C board reaches +28.0 dBm with its peak gate voltage within 6 V); battery-to-RF ≥ 50 % (SYS-3) on each channel; the driver's conditions (drive ≤ OP1dB at its current, compressed gain ≥ the gain needed, on each channel); |Γ| ≤ 0.10 at the GRF2013's RF_OUT on each channel, because its data are into 50 Ω only and there is no load-pull data; drive margin against OP1dB ≥ 0 at the design point and hot; stability (the loop of the GRF2013's output and the final's input below 1, the GRF2013's |Γ_in| < 1); the 12 × 12 mm outline of the output network, an opening in each loop (at least 3 trace widths + 0.7 mm on a side) and the clearances.
- **Reported only (information, not pass or fail):** reflection at the die (05-4), \|Z(2f)\| and \|Z(3f)\| (05-5), the output network loss (05-6; the sizing uses 0.25 dB), the drain-efficiency break-even of the budget (75.41 %), the input match loss (`drain_hb.py`'s drive assumes 0.3 dB), and the drive against DRIVE_MAX_MW (25.31 / 24.90 / 26.34 mW at 915 / 902 / 928 MHz, a limit set by the owner and kept as an information row). These quantities are proxies; what they cost is counted directly in the power from the cell.

---

## 1. Function and interfaces

| Port / plane | Description | Impedance | Level |
|---|---|---|---|
| `RP_05_IN` | GRF2013 RF_OUT (stage 04) into the input network (§4.1) | \|Γ\| ≤ 0.10 against 50 Ω, 902–928 MHz | +13.96 / +13.93 / +14.29 dBm at 915 / 902 / 928 MHz at the design point (24.90 / 24.73 / 26.88 mW); 31.1–36.0 mW with the board at 60 °C and V_PA at 8.54 V |
| `RP_05_GATE` | Gate bump pad of Q5 | ≈ 7.9 Ω − j19.6 Ω (§4.1) | ±1.446 / ±1.463 / ±1.497 V swing about the bias at 915 / 902 / 928 MHz; peak V_GS 3.78 / 3.80 / 3.83 V |
| `RP_05_PAD` | Drain pad: junction of CH, the LF loop and T1 | — | — |
| `RP_05_INTR` | Intrinsic drain: behind the die, bump and board inductance, across the output capacitance. **The load R_L is defined here** | R_L = 56.5 Ω; the network gives 60.5 + j4.9 Ω at 915 MHz | — |
| `RP_05_OUT` | 50 Ω microstrip (2.08 mm) at the antenna connector launch | 50 Ω | +28.0 dBm, set by the drive |
| `V_PA` | Drain supply from the V_PA converter (stage 06) | — | 8.643 V set-point from the TPS63070 in power save (8.541–8.918 V with tolerance, typically 8.730 V; 50–55 mV p-p bursts at 9–104 kHz, PRD 06 §2.1.1), 98–107 mA |
| `VG_FINAL` | Gate bias from stage 06, set per unit by firmware (stage 07) | — | 2.33 V on the typical curve for 10 mA; 1.4–3.2 V over the threshold spread; ramped |

## 2. Device data (EPC2038, EPC datasheet revision of July 2023)

| Quantity | Value | Use here |
|---|---|---|
| Type, package | Enhancement-mode GaN FET, bumped die 0.9 × 0.9 mm, 4 bumps at 0.45 mm pitch: pad 1 gate, pad 3 drain, pads 2 and 4 source | Layout §4.2, §4.5 |
| V_DS, I_D | 100 V; 0.5 A continuous and 0.5 A pulsed | Peak V_DS 16.1–16.8 V, peak I_D 308–329 mA (66 % of the rating) on the load line |
| R_DS(on) | 2.1 Ω typ, 3.3 Ω max at V_GS 5 V, 0.05 A, 25 °C | Knee voltage 0.68–1.04 V |
| V_GS | 6 V max; integrated reverse gate clamp diode | Peak gate voltage 3.78–3.83 V at the design point; up to 5.29 V for the RDS(on)-maximum part at 8.54 V and a 60 °C board (928 MHz) |
| V_GS(th) | 0.8 / 1.7 / 2.5 V at 0.1 mA | Gate bias is trimmed per unit |
| C_ISS, C_OSS, C_RSS | 7–8.4 pF; 1.6 pF typ, 2.4 pF max; 0.02 pF (all at 50 V) | — |
| Q_OSS; C_OSS(ER); C_OSS(TR) | 134 pC; 2.2 pF; 2.7 pF (0–50 V) | Bound on the output capacitance, §3.2 |
| R_G; Q_G; Q_GS | 4.8 Ω; 44 pC; 20 pC | Drive power, §4.1 |
| Gate leakage | 0.1 µA typ, 0.5 mA max at V_GS 5 V, 25 °C; 1 mA max at 125 °C | Limits the value of the bias feed resistor |
| Thermal | R_θJC 27, R_θJB 91, R_θJA 100 K/W | 187–321 mW dissipated at 80–70 % drain efficiency: 19–32 K rise |

### 2.1 Curves read from the datasheet figures (11 December 2026)

Figures 1–8 of the datasheet (revised July 3, 2023) were rendered in a browser, digitized by colour and stored in `src/prototypes/data/epc2038_datasheet_curves.json` (reading accuracy about 1 % of each axis). **Every curve is a typical curve.**

| Figure | What it gives | Values |
|---|---|---|
| 2, transfer at V_DS = 3 V | I_D(V_GS) at 25 °C and 125 °C | 25 °C: 0.169 A at 3.0 V, 0.364 A at 3.5 V, 0.5 A at 3.86 V; slope 0.39 A/V; straight-line onset 2.57 V. 125 °C: 0.130 A at 3.0 V, 0.241 A at 3.5 V, 0.5 A at 4.8 V; slope 0.22 A/V |
| 1, output at 25 °C | I_D(V_DS) at V_GS = 3, 4, 5 V | V_GS 5 V: 0.43 A at 1.0 V. V_GS 4 V: 0.32 A at 1.0 V, 0.48 A at 2.0 V. V_GS 3 V: 0.12 A at 1.0 V, 0.16 A at 2.5 V |
| 3, 4, R_DS(on) against V_GS | The channel is not fully on below about 4.5 V | 25 °C: 5.2 Ω at 3.0 V, 3.0 Ω at 3.5 V, 2.5 Ω at 4.0 V, 2.1 Ω at 5 V. 125 °C: 4.9 Ω at 3.5 V, 3.5 Ω at 5 V |
| 8, R_DS(on) against temperature | Normalised to 25 °C | 0.86 at 0 °C, 1.15 at 50 °C, 1.30 at 75 °C, 1.65 at 125 °C |
| 5a, capacitance | C_OSS, C_ISS, C_RSS against V_DS | C_OSS 4.21 pF at 0.5 V, 3.75 pF at 10 V, 3.36 pF at 16 V, 1.57 pF at 50 V; charge average over the drain swing 3.81–3.86 pF. C_RSS 0.36 pF at 0.5 V, 0.07 pF at 16 V |
| 6, gate charge | Gate capacitance | 7.5 pF below the 2.6 V plateau, 8.4 pF above it |

`epc2038_iv.py` turns Figures 1, 2 and 4 into one current surface I_D(V_GS, V_DS, T_J). It fits the 47 points of Figure 1 to 2.4 mA rms (largest error 5 mA) and reproduces Figure 3, which was not used in the fit, to 0.05–0.12 Ω.

Three consequences:
- **The transconductance is 0.39 A/V at 25 °C and falls to 0.22 A/V at 125 °C.** This, and not a part-to-part spread, is what moves the gain.
- **The 2.1 Ω on-resistance needs 5 V at the gate.** At the gate voltages a sinusoidal drive reaches at the current peak (3.8–4.3 V) the channel is 2.4–2.7 Ω. The knee in `epc2038_sizing.py` (R_DS(on) × I_pk) is therefore reached only with about ±2.2 V of drive.
- **The output capacitance design value (3.84 pF) is confirmed** for the typical part: 3.81–3.86 pF. The datasheet's only production limit is C_OSS ≤ 2.4 pF at 50 V against 1.6 pF typical.

**What the datasheet does not give:** a minimum or maximum transfer curve, a limit on transconductance, or S-parameters. Production limits exist only for R_DS(on) (3.3 Ω), V_GS(th) (0.8–2.5 V), C_ISS (8.4 pF), C_OSS (2.4 pF at 50 V) and gate leakage.

**Sourcing:** the EPC2038 is active, with 79,367 in stock at DigiKey on a live page (`00_system/BOM_verified.md`). **Not verified (task 05-DAT-1, before any layout work):** the bump order on the footprint drawing (gate and drain taken as diagonal neighbours) and the bump height.

## 3. Operating point (`epc2038_sizing.py`)

### 3.1 Load line

Class F with third-harmonic peaking: V1 = (2/√3)(V_PA − Vk), half-sine drain current, I_pk = π·I_dc, Vk = R_DS(on)·I_pk. The load is sized for +28.0 dBm at the antenna at V_PA = 8.54 V (the V_PA window's low edge rounded down to 10 mV) **with the maximum R_DS(on)**: **R_L = 56.5 Ω at the intrinsic drain.** This table assumes the gate is driven to about 5 V at the current peak, where R_DS(on) is the datasheet value. §4.1 gives what the stage does at the drive actually used.

| V_PA | R_DS(on) | P at antenna | I_dc | I_pk | Knee | Peak V_DS | Ideal drain efficiency |
|---|---|---|---|---|---|---|---|
| 8.54 V (sizing, window minimum) | 3.3 Ω max | +28.00 dBm | 98 mA | 308 mA | 1.02 V | 16.1 V | 79.9 % |
| 8.54 V | 2.1 Ω typ | +28.39 dBm | 102 mA | 322 mA | 0.68 V | 16.4 V | 83.5 % |
| 8.64 V (nominal) | 3.3 Ω max | +28.10 dBm | 99 mA | 311 mA | 1.03 V | 16.3 V | 79.9 % |
| 8.64 V (nominal) | 2.1 Ω typ | +28.49 dBm | 104 mA | 325 mA | 0.68 V | 16.6 V | 83.5 % |
| 8.92 V (window maximum) | 3.3 Ω max | +28.38 dBm | 102 mA | 321 mA | 1.06 V | 16.8 V | 79.9 % |
| 8.92 V (window maximum) | 2.1 Ω typ | +28.76 dBm | 107 mA | 336 mA | 0.71 V | 17.1 V | 83.5 % |

"Ideal" means the class F waveform with the knee only; switching overlap, the finite 3f impedance and the network loss (0.25 dB in the sizing, 0.270 dB computed) come off it. The harmonic balance of the output network design gives 80.81 % at 915 MHz at the design point (§4.3).

If the 3f open is lost the stage falls toward class B on the same load, with less power and lower drain efficiency: the 3f termination must be tuned (§4.6).

### 3.2 The device unknowns, bounded without S-parameters

| Quantity | Bound | From |
|---|---|---|
| Output capacitance over the 0–16 V drain swing | 2.70–4.98 pF; design value 3.84 pF | C_OSS falls with voltage, so the charge-equivalent value over 0–16 V is at least the 0–50 V value (2.7 pF) and at most (Q_OSS − 1.6 pF × 34 V)/16 V = 5.0 pF. The lower end would need a flat C_OSS curve and is unlikely |
| Die metal and bumps (drain–source loop) | 0–0.3 nH; design value 0.15 nH | Bump pair as a two-wire line 0.11 nH (0.2 mm bump stack assumed) plus at most 0.14 nH of lateral path on the die |
| Board from the drain bump to the junction of CH, LF and T1 | 0.33 nH | 3D field solution (`epc2038_sizing.py`); the network program carries the series inductance L_PKG = 0.48 nH (die and board), range 0.33–0.63 nH |
| Bump pad capacitance to ground | 1.3 fF | Negligible |

Reactances for scale: 0.15 nH is j0.9 Ω at f0 and j2.6 Ω at 3f against R_L = 56.5 Ω; the output capacitance is −j45.3 Ω at f0 and −j15.1 Ω at 3f (R_L ω0 C_OUT = 1.25). What these bounds do to the network is in §4.6.

## 4. Sub-layouts

### 4.1 Input network and gate bias (`RP_05_IN` → `RP_05_GATE`)

The GRF2013 output is matched straight to the gate by a merged high-pass L-section (structure B of `input_stage.py`; design and comparison with a 50 Ω interface: `src/prototypes/INPUT_STAGE.md`). There is no 50 Ω plane between the driver and the final.

| Element | Value | Implementation | Source |
|---|---|---|---|
| Gate load | R_G 4.80 Ω + 1.99 Ω reflected from 0.163 nH of common source inductance (0.075 nH die, 0.088 nH board from the field solution of geometry 40d83d41) = 6.79 Ω, in series with 8.86 pF (−j19.6 Ω); the field's further drain-to-gate transfer adds −1.47 + j1.79 Ω (`input_stage.K_X`) | — | `input_stage.py` from `final_stage_drive.json` and `input_diagnosis.json` |
| L_D | 3.70 nH, shunt from node D (RF_OUT) to the +3.3 V RF island: the driver's bias feed and the shunt arm of the match | Printed C-shaped loop, 0.400 mm trace, 8.64 mm, Q 180, stray 0.352 pF | `input_stage.py`, field-solved |
| C_BYP, C_DEC | 68 pF C0G 0402 ∥ 100 nF X7R 0402 at the island | RF ground of the cold end of L_D | `input_stage.py` (E24) |
| C_BLK | 56 pF C0G 0402 in series from node D toward the gate | DC block and series trim | `input_stage.py` (E24) |
| Gate trace | 0.549 mm × 0.40 mm, C_BLK land to the gate bump | Printed | `input_stage.py` |
| Gate bias feed | 470 Ω 0402 from `VG_FINAL` to the gate node, 100 pF + 10 nF at the bus | Takes 2.1 mW of the drive at the design point. 2.2 kΩ would take less, but a part at the gate-leakage maximum would then shift its own bias by up to 0.2 V | open question 5 |
| Damping, if 05-STAB needs it | 100 Ω + 22 pF in series from the gate trace to ground | — | optional |

Result at nominal values: |Γ| at the GRF2013 0.046 / 0.070 / 0.100 at 902 / 915 / 928 MHz (condition ≤ 0.10); match loss 0.151 / 0.146 / 0.142 dB (information; `drain_hb.py`'s drive figures assume 0.3 dB); drive margin against OP1dB +0.77 dB at 24.1 mA and +1.38 dB at 40 mA with the board at 60 °C and V_PA at 8.54 V; the GRF2013 stable with this load at 15–70 mA, 10 MHz–10 GHz (largest |Γ_in| 0.943). Both stages together 14.65 × 10.73 mm. The field trim of this network (`src/prototypes/data/input_stage_field_trim.json`) is zero.

**Drive and gain (`final_stage_drive.py`).** The program runs the harmonic balance of `drain_hb.py` (the one used for the output network) on the current surface of §2.1 into an idealised network: a sinusoidal gate voltage, R_L = 56.5 Ω at f0 and |Z(3f)| (the output network's value, read from `results/output_network_printed.json`) at 3f, all other harmonics up to 7f shorted, and self-heating through R_θJB = 91 K/W. The power the driver must deliver is the loss in R_G, the power passed on through the source inductance, the loss in the bias feed, and 0.3 dB for the match.

Typical curves, V_PA = 8.64 V, board at 25 °C, quiescent current 10 mA:

| Gate swing | Peak V_GS | At the antenna | Drain efficiency | Drive at `RP_05_IN` | Gain |
|---|---|---|---|---|---|
| ±1.00 V | 3.33 V | +26.02 dBm | 63.1 % | 11.1 mW | 15.8 dB |
| ±1.20 V | 3.53 V | +27.29 dBm | 72.5 % | 15.8 mW | 15.5 dB |
| **±1.42 V** | **3.75 V** | **+28.00 dBm** | **77.9 %** | **21.3 mW (+13.29 dBm)** | **15.0 dB** |
| ±1.60 V | 3.93 V | +28.30 dBm | 79.9 % | 26.3 mW | 14.4 dB |
| ±1.80 V | 4.13 V | +28.50 dBm | 80.9 % | 32.1 mW | 13.7 dB |
| ±2.20 V | 4.53 V | +28.71 dBm | 81.2 % | 45.1 mW | 12.4 dB |
| ±2.80 V | 5.13 V | +28.88 dBm | 80.3 % | 68.3 mW | 10.8 dB |

The gain is not one number. It is 15.8 dB at small drive and falls as the stage saturates. The design point is the drive that gives +28.0 dBm: 21.3 mW = 12.5 mW in R_G + 5.2 mW through the source inductance (0.163 nH) + 2.1 mW in the bias feed, with the 0.3 dB match loss. There the drain draws 99.2 mA with a 309 mA peak.

What moves the gain at +28.0 dBm, and where each figure comes from:

| Cause | Gain | Drive | Basis |
|---|---|---|---|
| Design point | 15.0 dB | 21.3 mW | Datasheet typical curves; source inductance 0.163 nH from the field solution |
| Board at 60 °C | 14.1 dB | 26.0 mW | Datasheet 125 °C curves, interpolated |
| Board at 60 °C and V_PA at 8.54 V | 13.9 dB | 27.5 mW | Same, with the V_PA window |
| Board at −20 °C | 15.7 dB | 18.0 mW | Extrapolated below 25 °C |
| C_ISS at its maximum (×1.2) | 13.7 dB | 28.4 mW | Datasheet limit |
| Quiescent current 2 / 30 mA | 13.6 / 16.2 dB | 29.0 / 15.9 mW | Design choice: drain efficiency 79.9 / 74.9 % |
| +28.7 dBm instead of +28.0 dBm | 12.5 dB | 43.9 mW | Design choice: more saturation |
| **Limit case:** R_DS(on) maximum, same current (R only) / less current (R and I), 25 °C | 12.0 / 11.5 dB | 41.8 / 47.5 mW | Datasheet maxima, plus an assumption about the transfer curve of such a part. Not evidence that such parts exist |
| Limit case, board at 60 °C | 10.3 / 9.7 dB | 63.0 / 72.0 mW | Same |
| Limit case, board at 60 °C and V_PA at 8.54 V | 9.8 / 9.2 dB | 70.7 / 80.5 mW | Same |

For a part on the typical curves the gain is 13.3–15.1 dB over −20 to +60 °C and the V_PA window. The limit case stacks datasheet maxima and needs an assumption, because the datasheet says nothing about the transfer curve of a 3.3 Ω part; the two readings in the program (extra resistance only, or less current as well) differ by about 0.5 dB. Whether parts near those limits ship is not known. A compression sweep on a handful of samples settles it (05-MEAS-1).

What this model leaves out: the output capacitance varies over the swing and is treated as tuned out; the curves are static; the harmonic shorts are ideal apart from |Z(3f)|. Task 05-HB-1 repeats the run in Xyce with those included.

- Bias: 10 mA of quiescent drain current, set per unit (stage 07). 10 mA needs 25 % less drive than 2 mA (24.3 against 32.5 mW) and costs 1.9 points of drain efficiency; at 2 mA the driver at 24.1 mA would run 0.59 dB past its OP1dB (`efficiency_budget.txt`). On the typical curve 10 mA is at 2.33 V, 0.63 V above the 0.1 mA threshold, so over the threshold spread (0.8–2.5 V) the bias is 1.4–3.2 V. `VG_FINAL` must reach 3.3 V. Peak gate voltage with the output network as designed: 3.78–3.83 V at the design point, 4.03–4.14 V for the typical part at 8.54 V and a 60 °C board, and up to 5.29 V for the RDS(on)-maximum part there; the rating is 6 V.

### 4.2 Device placement

- Q5 at the origin, **rotated 45° counter-clockwise** (user instruction). The gate bump then lies on the −x axis at (−0.318, 0), the drain bump on the +x axis at (+0.318, 0), and the two source bumps on the ±y axes at (0, ±0.318). The RF path runs straight through the die, and each source bump drops into its own ground pad with two vias at y = ±1.05 mm.
- Source inductance sets gain and stability: keep the two source paths symmetric, vias as close to the bumps as the fabricator allows (via-in-pad if available), and include them in the EM model. The field solution of both stages gives 0.088 nH for the board's part (lands, tabs, vias, plane), 0.163 nH with the die's 0.075 nH (`input_diagnosis.py`).
- Drain: a 0.25 mm neck from the drain bump into the 1.0 × 1.0 mm drain pad centred on x = 1.1 mm (`RP_05_PAD`).
- Assembly: bumped die at 0.45 mm pitch on a 0.762 mm low-Dk laminate. Follow the EPC assembly guidance for pad definition and stencil; confirm with the assembler before layout release (open question 1).

### 4.3 Output network: class F load, harmonic terminations and low-pass, every inductor printed (`RP_05_PAD` → `RP_05_OUT`)

Program: `output_network_printed.py`, run as `timeout 45 python3 output_network_printed.py`. Results: `results/output_network_printed.txt` and `.json` (values, loop centre lines, harmonics, tolerance figures). The run ends with `RESULT: PASS` or `RESULT: FAIL`, and with a non-zero exit code if a condition, the clearance check or the outline fails. Besides the printed dimensions and the capacitors, its variables are the driver's quiescent current, the LO level at the mixer (+6 to +10 dBm; it sets the driver's input and the LO stage's DC power) and the final's gate swing on each channel; the harmonic balance runs at that swing and +28.0 dBm at the load is an equality condition, so the balance has a solution at every trial point. Each SLSQP call ends on its tolerance, so two runs give the same result. How the gain is closed is the owner's decision (BACKLOG item 4, which records the program's runs with the field's source inductance and with the V_PA converter in power save); the stored network stays until then. The network below is the one in `results/output_network_printed.json`, which the input stage and the field model use: it meets every condition of the goals except the driver's compressed gain (task 04-SIM-2).

Topology, from the drain pad to the 50 Ω line: CH to ground – LF to V_PA – T1 – C2 to ground – L2 – CB – C3 to ground – L3 – C4 to ground. LF, L2 and L3 are plain open loops; T1 is a trace folded into a hairpin on −y. No inductors are in parallel. Capacitors are Murata GJM1555 C0G 0402 in standard values.

| Ref | Value | Part or printed dimension | What it does |
|---|---|---|---|
| CH | 2.7 pF | Murata GJM1555 C0G 0402 (live stock check open); tuning trace `lH` = 2.45 mm × 0.4 mm to two vias | Branch series-resonant at 2.32 f0: the low impedance at 2f at the drain. Above resonance the branch is inductive and, with LF and T1, sets the 3f impedance at the die |
| LF | 4.59 nH | Loop 3.04 mm side, trace 0.726 mm; Q 227 smooth, 189 with the roughness factor 1.2; stray 0.76 pF | Drain feed from the bypassed V_PA island; shunt inductance of the match |
| T1 | — | Trace `l1` = 6.50 mm × 0.300 mm from the drain pad centre to node A, folded into a hairpin of depth `d1` = 1.98 mm | Series element of the match. The fold sets the position of node A: at constant length, a deeper fold moves node A and everything beyond it by −2·d1 |
| C2 | 1.5 pF | Murata GJM1555 C0G 0402 (live stock check open); tuning trace `l2` = 0.30 mm | Branch series-resonant at 4.75 f0, at node A |
| L2 | 6.00 nH | Loop 2.59 mm side, trace 0.200 mm; Q 117 / 97; stray 0.40 pF | Series element of the first low-pass section, node A to CB |
| CB | 47 pF | GJM1555C1H470FB01D (±1 %), in series | DC block |
| C3 | 2.7 pF | Murata GJM1555 C0G 0402 (live stock check open); tuning trace `l3` = 0.64 mm | Branch series-resonant at 3.22 f0: rejection at 3f, node B |
| L3 | 6.50 nH | Loop 2.84 mm side, trace 0.210 mm; Q 121 / 101; stray 0.44 pF | Series element of the second low-pass section, node B to node C |
| C4 | 2.2 pF | GJM1555C1H2R2WB01D (±0.05 pF); tuning trace `l4` = 3.53 mm | Branch series-resonant at 2.26 f0: second 2f trap, at node C before the 50 Ω line |

Nine elements: five capacitors, three printed loops, one printed trace. Loop traces and gaps are 0.20 mm or more; the 6 mil process limit is a reserve.

Result at nominal values, loops as drawn and field-solved, roughness factor 1.2 on the loops; typical part, V_PA 8.64 V, board 25 °C, +28.0 dBm at the load, driver at 24.1 mA:

| Channel | Drain efficiency | Drain DC | Gate swing | Peak V_GS | Drive | Loss | Reflection at the die | \|Z(2f)\| | \|Z(3f)\| |
|---|---|---|---|---|---|---|---|---|---|
| 915 MHz | 80.81 % | 830.8 mW | ±1.446 V | 3.78 V | 24.90 mW | 0.270 dB | 0.054 | 6.4 Ω | 204 Ω |
| 902 MHz | 78.63 % | 853.1 mW | ±1.463 V | 3.80 V | 24.73 mW | 0.266 dB | 0.083 | 7.2 Ω | 108 Ω |
| 928 MHz | 81.63 % | 823.3 mW | ±1.497 V | 3.83 V | 26.88 mW | 0.274 dB | 0.045 | 5.5 Ω | 715 Ω |

Mean drain efficiency 80.36 %. Battery-to-RF is the condition; its figure on each channel depends on the driver current that task 04-SIM-2 sets. Drain efficiency against the budget's break-even (75.41 %, LO stage at its 5 V swing, V_PA converter in power save) is information: +5.40 / +3.22 / +6.22 points at 915 / 902 / 928 MHz. Z at `RP_05_INTR` at 915 MHz: 60.5 + j4.9 Ω.

- Driver (GRF2013, stage 04) at 24.1 mA (80 mW from 3.3 V), OP1dB 14.53 dBm: drive 13.96 / 13.93 / 14.29 dBm at 915 / 902 / 928 MHz; compressed gain 17.86 / 17.87 / 17.79 dB for 19.56 / 19.53 / 19.89 dB needed from the −5.60 dBm driver input (not met: task 04-SIM-2). Information: drive against DRIVE_MAX_MW −0.071 / −0.031 / +0.089 dB; drive at 8.54 V and a 60 °C board 32.3 / 31.1 / 36.0 mW.
- Loss by element at 915 MHz: L3 0.076, LF 0.058, L2 0.050, CB 0.019, CH 0.018, T1 0.016, C4 0.014, C3 0.009, C2 0.003 dB; band average 0.270 dB (information; the load sizing assumes 0.25 dB).
- Harmonics at the load against the mask (2f −40 dBc, 3f–6f −70 dBc, 7f −55 dBc), with the assumed harmonic currents (half-sine even harmonics, odd harmonics 0.1 I1, 3f voltage at the die limited to V1/3):

| Stray capacitance of the loops | 2f | 3f | 4f | 5f | 6f | 7f |
|---|---|---|---|---|---|---|
| × 0.8 | −42.5 | −71.2 | −80.0 | −90.9 | −85.2 | −67.0 dBc |
| As computed | −42.4 | −70.8 | −78.7 | −88.1 | −80.3 | −59.6 dBc |
| × 1.2 | −42.4 | −70.4 | −77.3 | −85.1 | −75.0 | −55.0 dBc |

  With the balance's own harmonic currents, at the load: 915 MHz −45.3, −79.0, −76.9, −95.2, −74.0, −69.0 dBc; 902 MHz −43.6, −70.0, −71.5, −96.3, −79.2, −73.2 dBc; 928 MHz −47.5, −75.0, −83.9, −90.6, −70.0, −63.8 dBc (2f to 7f). Conditions at their limit in this network: 7f with the stray capacitance ×1.2; 3f from the balance at 902 MHz; 6f from the balance at 928 MHz. The driver's compressed gain is not met on any channel (task 04-SIM-2). 05-HB-1 replaces the assumed currents.
- 3f, 4f, 5f and part of 6f fall in FCC restricted bands (47 CFR 15.205); 2f (1804–1856 MHz) and 7f do not.
- **Gate rating, limit cases** (+28.0 dBm at the load, peak gate voltage against 6 V): every case is within the rating; the highest is 5.29 V (RDS(on) maximum, less current, 928 MHz, 8.54 V, 60 °C). The RDS(on)-maximum part at 8.54 V and 60 °C needs 68.6–105.7 mW of drive, above the GRF2013's measured range (62 mW at 56 mA, its highest measured OP1dB).
- **Unit spread, reported and not a constraint.** 2000 samples, nothing re-tuned, 2.5 % to 97.5 %: reflection 0.03–0.08; \|Z(2f)\| 5.8–6.9 Ω; \|Z(3f)\| 144–319 Ω; loss 0.26–0.27 dB; 2f −43.8 to −41.1 dBc; 3f −71.9 to −64.4 dBc; 4f −80.3 to −77.2; 5f −93.6 to −85.0; 6f −81.5 to −79.2; 7f −60.6 to −58.6 dBc. These are model estimates, to be compared with the first boards.
- **Capacitor inductance is the largest unknown.** The network program uses 0.45 nH from the pad edge to the far end of the body; this is our own estimate, not vendor data. With that figure 20 % low the untrimmed levels are 2f −40.2, 3f −65.1, 7f −62.7 dBc; 20 % high, 2f −44.8, 3f −60.8, 7f −56.9 dBc. The tuning traces are trimmed once on the first board for this (05-EM-1 measures the figure before that).

How the values are found: 23 variables. Thirteen are printed dimensions and all are continuous (the five tuning-trace and T1 lengths, the T1 width, the depth of the T1 fold, and the inductance and trace width of each loop). One is the driver's quiescent current (20–56 mA, continuous, start 30 mA) and one the LO level at the mixer (+6 to +10 dBm, continuous, start +6 dBm): their DC power is in the objective, and the LO level sets the driver's input. Three are the final's gate swing on each channel (continuous, start 1.45 V, peak inside the 6 V rating), with +28.0 dBm at the load as an equality condition. Five are capacitors, fixed one at a time at standard values with everything else re-optimised. Gradients come from automatic differentiation; the optimiser is local from the start point written in the program, and each SLSQP call ends on its tolerance. Each loop is then drawn and field-solved and the line model recalibrated on it, until the calibration moves by less than 2 %. The circuit model treats the T1 fold as electrically neutral: the coupling of its legs comes from the field calibration of the hairpin as drawn, and in the field step from the adjoint gradient. Objective and conditions: the goals at the top of this PRD; the objective is computed by the harmonic balance of `drain_hb.py` (the EPC2038 on its datasheet curves, harmonics 1 to 7, self-heating, at the gate swing of each channel) into the network's impedance at `RP_05_INTR` and its transfer to the load; the gradient is exact (implicit function theorem). The network loss, the 2f short and the 3f open count by what they cost in power from the cell, not through a proxy.

### 4.4 Model of the printed loops, and what the EM work replaces

- **Field solver (`meander_inductor.py`).** Partial-element solution at 915 MHz with the ground plane as an image, skin and proximity effect resolved in the trace cross-section, ground-plane loss added by perturbation. On a straight microstrip it reproduces the Hammerstad–Jensen inductance within 0.5 % and Pucel's resistance within 3 % for 0.152, 0.4 and 1.0 mm widths, and the exact DC resistance. A mesh change moves Q by 2 %.
- **Loop model in the network.** Each loop is a uniform lossy line: its length from the inductance per length of its trace width, its resistance with the roughness factor 1.2 and rising as √f, and its stray capacitance spread along it with the laminate's loss tangent. Three factors and the lead length are calibrated on the field solution of the loop as drawn, so the model equals the field solution at the design point. T1 is calibrated the same way on the field solution of the hairpin as drawn.
- **Capacitors, vendor data:** `src/prototypes/data/murata_gjm1555.json` (Murata GJM S-parameter library v79, series mode, 25 °C, 0 V) holds 1.2–5.1 pF and 47 pF. Murata calibrates by TRL with the reference plane at the end face of the land pattern, then removes the land pattern and the via holes, so the data is the part alone. The fixture has its ground 0.10 mm (microstrip) or 0.16 mm (coplanar) below the part, against 0.762 mm here, so the figure does not carry over to our board without a correction (05-EM-1).
- **Component placeholders in the network program (our estimates), to be replaced by task 05-EM-1:** 0402 C0G ESL 0.45 nH and ESR 0.12 Ω at 1 GHz rising as √f; via pair 0.28 nH; V_PA bypass path 0.40 nH; die and bumps 0.15 nH; board from the drain bump to the junction of CH, LF and T1 0.33 nH.
- **Not in the model, to be given by task 05-EM-2:** coupling between L2 and L3, between LF's lead and T1, and to the ground copper beside the leads; current crowding in the loop corners; the effect of a shield-can lid.
- The 3D model meshes the three loops, T1, the tuning traces and all pads and vias as copper. Capacitors are port sheets with a series R–L–C (§5, 05-EM-1).

### 4.5 Layout

Picture: `src/prototypes/results/stage05_layout.png`, drawn by `output_network_printed.py`; the loop centre lines are in `results/output_network_printed.json`. Origin at the die centre, +x toward the antenna, mm. Centre lines:

| Item | Position |
|---|---|
| Q5 | Origin, rotated 45° counter-clockwise: G (−0.318, 0), D (+0.318, 0), S (0, ±0.318) |
| Drain pad | 1.0 × 1.0, centred on x = 1.1 |
| CH | Capacitor on the pad edge; tuning trace to a via land at its end |
| LF | Rises on +y from the drain pad's top edge (x 0.85) to y 6.18, loop x −1.18 … 1.86; cold end on the V_PA island beside the die; the island ends flush with LF's cold lead, 0.30 mm clear of the hot lead. The V_PA feed rises beside LF to its top, leaving the −x side of the die to the input network |
| T1 | From x 1.6 on y = 0, down a hairpin to y −1.98 (legs at x 1.91 and 2.93, each 0.16 mm clear of the drain pad and of node A), back to node A on the axis |
| C2 | At node A; via land at the end of its tuning trace |
| L2 | Hangs on −y between node A and CB; loop x 3.49 … 6.09, down to y −3.59 |
| CB, node B, C3 | CB in line on y = 0 after L2; C3 at node B, centred 0.75 mm from its left end: its body 0.21 mm from CB's |
| L3 | Hangs on −y between node B and node C; loop x 6.69 … 9.53, down to y −3.84 |
| C4, 50 Ω line | C4 at node C; the 2.08 mm line to the board edge |
| Extent | 11.68 × 10.49 mm (inside 12 × 12 mm); field model of record (geometry 40d83d41): output network 11.91 mm, with the input network and J1 17.66 × 11.91 mm (information) |

Drawing conventions, which the KiCad layout must keep: every capacitor sits with 0.3 mm of each end on copper; a tuning length (`lH`, `l2`, `l3`, `l4`) runs from the capacitor's far end to the centre of its two ground vias; the trace ends in a ground land that carries both vias. `l1` runs from the centre of the drain pad to node A along the folded T1. Each loop has both terminals on one straight side.

Checks made by the program on every run (`output_network_printed.clearances`; `src/geometry/final_stage.check` repeats them over both stages with the bump lands and the continued feeds): clearance of 6 mil between every pair of shapes that is not joined and between non-adjacent segments of each loop; the rules that hold whatever the nets (`process_rules`): no copper slot or notch narrower than 6 mil, within one net or across nets (closing the copper by 0.0762 mm, dilation then erosion with mitred corners, adds no piece above 0.001 mm²), no neck or sliver narrower than 6 mil (the opening, erosion then dilation, removes no piece above 0.001 mm²; mitred offsets restore every corner of 90° or more exactly, and below 0.001 mm² remain only the wedges where a slanted edge meets a straight one, up to 0.0003 mm² in this drawing), and part bodies at least 0.20 mm apart whatever their nets (0402 bodies; the owner's figure, the assembler's minimum replaces it if larger); outline inside 12 × 12 mm. No violation. The 10 nF and 22 µF V_PA capacitors of stage 06 sit on the feed, outside the drawn outline. The field trim of this network (`src/prototypes/data/stage05_field_trim.json`) is zero.

### 4.6 Tuning ranges: what the missing device data costs (`output_network_tuning.py`)

The five trace lengths (`lH`, `l1`, `l2`, `l3`, `l4`) are the tunable elements. Tuning bounds [mm]: CH trace −2.15 … +2.00, T1 −2.66 … +2.00, C2 trace 0 … +2.00, C3 trace −0.34 … +2.00, C4 trace −3.23 … +2.00 (a tuning trace not shorter than 0.3 mm and at most 2.0 mm longer than designed; T1 at least as long as its least fold depth allows). The program's tuning conditions: reflection ≤ 0.10, \|Z(2f)\| ≤ 5.6 Ω, \|Z(3f)\| ≥ 169 Ω, every harmonic within 3 dB of its limit. Where the lengths alone cannot restore them, one capacitor changes to another value in the same footprint and the lengths are tuned again.

| Device data | As built: reflection at f0 | \|Z(2f)\| | \|Z(3f)\| | Harmonic furthest above its limit | Tuning that restores the conditions |
|---|---|---|---|---|---|
| Design values (3.84 pF, 0.15 nH) | 0.05 (0.01 dB) | 6.4 Ω | 204 Ω | 3f −70.8 dBc (−0.8 dB) | CH trace +0.14 mm, C2 trace +0.01 mm, C3 trace +0.01 mm |
| Die inductance 0 nH | 0.05 (0.01 dB) | 7.2 Ω | 48 Ω | 2f −42.7 dBc (−2.7 dB) | CH trace +0.50 mm, T1 +0.15 mm, C2 trace +0.30 mm, C3 trace +0.02 mm |
| Die inductance 0.3 nH | 0.07 (0.02 dB) | 5.4 Ω | 158 Ω | 3f −68.3 dBc (+1.7 dB) | CH trace −0.03 mm, T1 −0.01 mm |
| Output capacitance +10 % (4.22 pF) | 0.05 (0.01 dB) | 6.2 Ω | 432 Ω | 3f −67.0 dBc (+3.0 dB) | CH trace +0.11 mm, C2 trace +0.01 mm, C3 trace +0.01 mm |
| Output capacitance −10 % (3.46 pF) | 0.11 (0.05 dB) | 6.5 Ω | 88 Ω | 2f −41.9 dBc (−1.9 dB) | CH trace +0.29 mm, T1 −0.02 mm, C2 trace +0.13 mm, C3 trace −0.01 mm, C4 trace −0.05 mm |
| Output capacitance at the upper bound (4.98 pF) | 0.16 (0.11 dB) | 5.9 Ω | 67 Ω | 3f −73.1 dBc (−3.1 dB) | CH 2.7 → 2.2 pF, then CH trace +1.18 mm, T1 −1.67 mm, C3 trace +0.05 mm, C4 trace −0.28 mm |
| Output capacitance at the lower bound (2.70 pF) | 0.23 (0.23 dB) | 6.9 Ω | 41 Ω | 2f −40.6 dBc (−0.6 dB) | C2 1.5 → 2.7 pF, then CH trace +0.68 mm, T1 −0.01 mm, C2 trace +0.08 mm, C3 trace −0.14 mm, C4 trace +0.12 mm |
| 4.98 pF with 0.3 nH | 0.17 (0.13 dB) | 5.1 Ω | 39 Ω | 2f −42.7 dBc (−2.7 dB) | CH 2.7 → 2.2 pF, then CH trace +0.90 mm, T1 −2.42 mm, C3 trace +1.10 mm, C4 trace −1.96 mm |
| 2.70 pF with 0 nH | 0.23 (0.23 dB) | 7.9 Ω | 25 Ω | 4f −68.0 dBc (+2.0 dB) | C2 1.5 → 2.4 pF, then CH trace +1.30 mm, T1 +0.18 mm, C2 trace +0.33 mm, C3 trace −0.21 mm, C4 trace +0.09 mm |

Reading:

1. **The fundamental match does not need device data.** Over the whole range the mismatch at f0 is at most 0.23 dB.
2. **The 3f open is the sensitive item.** It is a resonance of the output capacitance with the network, so it moves with that capacitance and with the die inductance: untuned, \|Z(3f)\| falls from 204 Ω to 48 Ω at 0 nH and to 88 Ω for −10 % of capacitance.
3. **The lengths alone restore the conditions for an output capacitance of 2.95–4.75 pF (−23 % to +23.7 %) and a die inductance of 0–0.30 nH.**
4. **Beyond that range one capacitor changes in the same footprint:** CH from 2.7 pF to 2.2 pF (GJM1555C1H2R2WB01D, the C4 part) at the upper bound of the capacitance, also with 0.3 nH; C2 from 1.5 pF to 2.7 pF (the CH and C3 value) at the lower bound, or to 2.4 pF (GJM1555C1H2R4WB01D) at the lower bound with 0 nH.
5. What this needs from the device is a capacitance figure to about ±20 %, not an S-parameter set: the datasheet's typical C_OSS curve gives 3.81–3.86 pF over the swing (§2.1), and one cold measurement on our own board (05-CV-1) gives the value of the parts in hand. The confirmation board carries selectable via positions on the four tuning traces and a movable C2 footprint for T1.

These are device-bound corners. Under the nominal-mask rule they are reported, and they decide the tuning provisions of the first board; they are not constraints of the design.

## 5. Tasks

### Data and open model (do these first)

1. **05-DAT-1, footprint.** Confirm on the EPC footprint drawing: bump order (§4.2), pad size, bump height. Re-digitize the datasheet figures from the PDF's vector data if possible (`digitize_datasheet_figures.py` works on screenshots) and re-run `run_all.sh` if any value moves by more than 2 %.
2. **05-CV-1, cold measurement plan (our own linear data).** A coupon with Q5, the LF loop and the V_PA island only: one-port S-parameters at `RP_05_PAD` at V_DS = 1, 2, 4, 8, 12, 16 V with V_GS = 0, and at `RP_05_GATE` with V_DS = 8.6 V, 0.5–6 GHz. Fit C_OSS(V), the series inductance, C_ISS and R_G. The agent prepares the coupon and the fit script (`src/circuit/fit_cold_fet.py`, scikit-rf); the measurement is bench work.
3. **05-HB-1, open-model harmonic balance.** `drain_hb.py` is the first version: static device, seven harmonics. Build `src/circuit/models/epc2038_open.cir` for Xyce from the same data file: the table I_D(V_GS, V_DS, T) of `epc2038_iv.py`, C_OSS(V), C_GS, C_GD(V), R_G, bump and source inductances. Run HB (≥ 7 harmonics) into the §4.3 network. Report drain efficiency, output power, drive and gain against gate swing, harmonic currents I2…I7, waveforms, peak V_DS, V_GS and I_D, over V_PA 8.54–8.92 V and board temperatures −20, 25 and 60 °C. It must agree with `drain_hb.py` within 0.5 dB of gain and 2 points of drain efficiency; explain any larger difference. Put the harmonic currents into `LIMITS` of `output_network_printed.py` and re-run it. The passives must stay inside the §4.6 ranges; if not, raise it.
4. **05-STAB.** Small-signal K and μ from the same open model, 10 MHz–6 GHz, with the input network and the real output network; add the §4.1 damping branch only if needed.

### EM and adjoint tuning

5. **05-EM-1, component calibration.** (a) One printed loop of §4.3 on a 50 Ω line on this stackup: inductance, Q and stray capacitance against `meander_inductor.py`. (b) A mounted 0402 capacitor: model the body (terminations and electrodes) as a conductor on Murata's fixture (lands 0.45 × 0.60 mm, 0.50 mm apart, ground 0.10 or 0.16 mm below), adjust it until it gives Murata's measured inductance after the same land and via removal, then put the same body on our 0.762 mm board with its tuning trace and via pair. Extract the mounted inductance, the via inductance and the trace's nH/mm. **Fixture part** (`src/geometry/cap0402.py`, `src/em/cap0402_fit.py`, results and pictures in `src/em/cap0402/`): a through line with the part in shunt, one terminal on the line, the other on a ground land joined to the ground plane by a via. The part alone is the shunt inductance with the part minus that of the same lands and via joined directly. The body is two terminations and an electrode bar at mid height; its width is fitted by Newton with the exact shape gradient (checked against finite differences), to within 0.0002 nH of Murata's value at 1.83 GHz, for every value with Murata data (1.2–5.1 pF and 47 pF, `src/em/cap0402/fit.json`). Not stated by Murata, and assumed: size, number and position of the via (one, 0.20 mm, behind the land), copper thickness, laminate permittivity (4.4), how the lands are removed, and the termination length (0.25 mm). **Capacitor model for the stage (`src/em/cap0402_sheet.py`):** a flat port sheet across each gap with a series inductance, resistance and capacitance attached; no 3D body in the stage model. The series inductance is the difference between the fitted body and the bare sheet, both solved on our laminate across the gap of the site. Open: the site values for the capacitors of the design (CH 2.7 pF, C2 1.5 pF, C3 2.7 pF, C4 2.2 pF, C_BLK 56 pF, C_BYP 68 pF) in `src/em/cap0402/sheet.json`. (c) The board connection from the drain bump to the junction of CH, LF and T1 (0.33 nH in `epc2038_sizing.py`). Put the fitted values into `output_network_printed.py` and re-run it and `output_network_tuning.py`.
6. **05-EM-2, full-wave model of both stages.** One field model of both stages, the input network (§4.1, `src/prototypes/INPUT_STAGE.md`) and this network (`src/geometry/final_stage.py`, `src/params/stage05.yaml`, `src/em/stage05/ngsolve/field.py`, `network.py`), with 21 lumped ports taken from the port descriptors of the two layout programs (`output_network_printed.ports`, `input_stage.ports_b`): P1 from the drain land and G from the gate land to both source lands; P2 on the board edge, a vertical sheet as wide as the 50 Ω line (2.08 mm), from the line on layer 1 down to the ground on layer 2; RF_OUT from the GRF2013's pin 4 to its paddle; one port per capacitor and resistor site; and one vertical sheet at the edge of the board region for each DC feed (V_PA, +3.3 V RF, VG_FINAL, from SAW, DRV_TRIM), terminated in the feed's characteristic impedance (50 Ω for the SAW). The source lands, tabs, pads and vias are shared by the gate and drain loops, so the board's common source inductance is the field's mutual term Z(G, P1); only the die's share, L_DIE / 2, stays lumped. The antenna connector is not part of this model. Frequencies: f0 to 7f0 of the 902, 915 and 928 MHz channels; broadband check 0.5–10 GHz in Palace, which adds 8f to 10f to the harmonic list. Extract the mutual inductances L2–L3, LF–T1 and LF–L2. Pictures, to be reviewed before a solve: `src/em/stage05/ngsolve/results/final_stage_em_layout.png`, `final_stage_em_3d.png` and `final_stage_em_die.png` (`render.py`). **Layers.** The field solve is a passive, linear extraction, separate from the design, with fixed reference terminations of its own for the mesh (below): (1) the **field layer** (`field.py`) takes the copper geometry and gives the 21-port; (2) the **part models** of the capacitor sites (`src/em/cap0402_sheet.py`): their field solutions are checkpoints keyed by the site's sheet and the part's body, outside the stage's field key; `src/em/cap0402/sheet.json` holds each site's series inductance for its stored part, and a site whose value changed is solved again by `cap0402_sheet.py` (bodies solved before are read back); (3) the **post-processing** (`network.py`, `analyse.py`, `calibrate.py`, `lengths.py`) attaches the parts, the die model, `drain_hb.py`, the driver and the masks to the stored field result and runs in seconds. The field layer writes the geometry as integer nanometres (copper polygons, vias, port sheets, board region) with the stackup; its hash with the solver and field code is the key of every field checkpoint (`src/em/runs.py`), so a part value, the drive level or a parameter of `drain_hb.py` changes no field key, and a changed printed length does (`test_field_key.py`). Per geometry it stores the 21-port Z at the sweep frequencies, the adjoint dZ/dp of every port pair for the eleven geometric unknowns of the step at f0 to 7f0 of the three channels, the gradient check by moved meshes, the meshes and the adaption history (`test_field_store.py` on a toy geometry). **Mesh** (`src/em/fem.py`, `src/em/edgesplit.py`): first-kind Nédélec elements of order 3, refined for twelve port-level goals that do not depend on the design: the S-parameters of the 21-port in a fixed reference termination set by port type (`field.REF`), written as impedances: P1 driven at a drain node behind 0.15 nH with 3.8 pF across it and its transmission to P2 at 915, 1830 and 2745 MHz, and at 915 MHz G driven at a gate node behind 4.8 Ω and 0.075 nH with 8.9 pF across, RF_OUT, and the transmission from P1 to G. References: 50 Ω at P2, RF_OUT and SAW; 2.2 pF at the RF capacitor sites (CH, C2, C3, C4), 47 pF at the blocking and bypass sites, 100 nF at C_DEC, each with 0.1 Ω; 470 Ω at the resistor sites; the DC feeds their trace's characteristic impedance. Tolerances: 1 % at 915 MHz, 5 % at 2f and 3f, at 2f not below 0.5 Ω; 1 % for G and RF_OUT, 5 % (at least 0.05 Ω) for the transmission from P1 to G. Estimate of the mesh, from the error indicators on the start mesh and the goals evaluated on the 21-port of each pass of the field solution on record (`results/start_mesh.txt`): the adaption stops at the cap, 3.3 to 3.6 M unknowns after a pass above `MAX_UNKNOWNS` = 2.5 M. A tetrahedron counts with the product of the errors of the two fields of a goal; it is split at the one edge along which the fields change most, 0.2 of the edge from the steeper end, so elements become thin across a copper edge and stay long along it. Via walls are flat facets with the equivalent radius of the round wall. Solver: MUMPS as one process with threads (`src/em/mumps_ports.c`; speed: `src/em/profile/ANALYSIS.md`). **Acceptance of both stages from one solution:** `analyse.py` (`results/final_stage_acceptance.txt`): the conditions of the goals (the mask on the worst channel, battery-to-RF ≥ 50 % on each channel, |Γ| at RF_OUT and the drive margins, the stability of the final with the die's small-signal model at its bias point in its own terminations, the outlines and clearances), and the information rows (reflection at the die, \|Z(2f)\|, \|Z(3f)\|, loss, the drain efficiency against the break-even, the input match loss).
   **Field step** (`lengths.py`, post-processing on the stored field result: a readout and an optimiser inside 45 s): one step per run from the stored design (the layout programs, the field trims and the capacitor values of `src/prototypes/data/final_stage_field_parts.json`), on the field result of its geometry with the gradient check passed. Unknowns: the five tuning lengths, the heights of the three loops away from the axis, the depth of the T1 fold at constant T1 length (node A and all of stage 05 beyond it move to −x by twice the change; an exact two-component mesh velocity), the height of L_D and the length of the gate trace, and the capacitors CH, C2, C3, C4, CB, C_BLK, C_BYP inside the bounds of their design programs (terminations on top of the field Z, so their derivatives are exact and cost no field solution). The step minimises the power from the cell, computed by `drain_hb.py` from the field Z, with Z linear in the lengths (Z0 + dZ/dp·p, the stored Jacobian) and the parts and the circuit on top exact, subject to the conditions of the goals (the mask with 0.3 dB of margin with the assumed and with the balance's harmonic currents, the gate rating, battery-to-RF ≥ 50 % on each channel, |Γ| ≤ 0.10 at RF_OUT, the drive margins, the loop of the GRF2013's output and the final's input, the width of both stages); SLSQP with exact gradients, first with the capacitors continuous, then with standard values fixed one capacitor at a time. Ranges: the tuning bounds of §4.6, a loop opening of at least 0.7 mm, the least T1 depth, narrowed to the clearance check of both stages and the two outlines. The step is written as the stored design (both field trims, the capacitor values) with its start point and prediction in `results/lengths.json`; the field layer then solves the new geometry, and that one solution is both the check of the step and the start of the next. On its next run `lengths.py` compares the solved step with its start point: it stays if it has less violation, or if both have none and it needs less power from the cell; otherwise the start point's trims and capacitors are written back, and a later run from that start point stops (the same field result would give the same step). The step logic is tested without a field solution on a synthetic 21-port built from the circuit models of both stages (`test_step.py`, `test_snap.py`, `test_network.py`, `test_shortfall.py`).
   **Order of the runs** (`src/em/stage05/ngsolve/`): `field.py` (FEM), then `analyse.py` (acceptance) and `lengths.py` (step), then `field.py` on the stepped geometry, and so on.
   **Field result of record** (20 December 2026): geometry 40d83d41, both stages with J1 (the U.FL output connector, a same-plane port) as the load port, the field trims of `src/prototypes/data/` and C3 2.2, C4 1.8, CB / C_BLK / C_BYP 47 pF; 3.64 M unknowns (adaption at its unknowns cap, remaining error 1.35 tolerances, item 5 of the backlog), gradient check 1.8e-5. `analyse.py`: RESULT PASS, every judged row met in the field: 2f −40.6, 3f −70.9, 4f −84.9, 5f −85.6, 6f −83.1, 7f −61.0 dBc; battery-to-RF 52.6 / 52.0 / 52.5 % (915 / 902 / 928 MHz, V_PA converter in power save); |Γ| at RF_OUT 0.065 / 0.092 / 0.092; drive margin +2.20 / +2.67 dB; output network 11.91 mm; both stages with J1 17.66 × 11.91 mm (information). `stage05_end_to_end.py` gives its figures from that solution.
7. **05-OPT, adjoint optimisation.** The field step of 05-EM-2, repeated until the stored design stops moving. Continuous controls: the tuning lengths, the loop heights, the T1 fold depth, the height of L_D and the gate trace (shape derivatives); capacitor values discrete, one at a time.
   ```
   J = (1/3)·Σ_{0.902,0.915,0.928} P_cell(f)      (drain_hb.py: power from the cell for +28.0 dBm at the load, typical part, 8.64 V, 25 °C)
   subject to the conditions of the goals: the mask, the 6 V gate rating case, battery-to-RF ≥ 50 % on each channel, |Γ| ≤ 0.10 at RF_OUT,
   the drive margins, stability, the output network's outline and clearances
   ```
   Cost per gradient: one solution of the 21 ports at each frequency. The system is complex-symmetric and J depends on the port impedances only, so the port solutions are their own adjoints: no further solution, whatever the number of controls; each control adds sparse assemblies on the elements its motion changes (`fem.shape_gradient`).
8. **05-VER.** Palace re-solve on an independent mesh; openEMS on the KiCad Gerbers.
9. **05-COSIM.** Put the EM S-parameters (0.5–10 GHz) of both stages into the Xyce HB deck with the open model. Report battery-to-RF efficiency, drain efficiency, output power, harmonics and stability with the real networks, at C_OUT 2.7, 3.84 and 5.0 pF. This is the stage's release result.

## 6. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 05-1 | Battery-to-RF efficiency at +28.0 dBm in 05-COSIM, 902 / 915 / 928 MHz, typical part, V_PA 8.64 V, board 25 °C (SYS-3; the judged figure) | ≥ 50 % on each channel, with the driver at the current of task 04-SIM-2 (open); drain efficiency reported (78.63 / 80.81 / 81.63 %; break-even 76.59 %, information) |
| 05-2 | Output at `RP_05_OUT`, typical curves, V_PA = 8.54 V, board 60 °C, driver at 40 mA | ≥ +28.0 dBm (drive needed 31.1–36.0 mW; driver OP1dB 16.21 dBm at 40 mA) |
| 05-3 | Output and peak I_D at V_PA = 8.92 V, typical curves, board −20 °C, driver at 40 mA (its hot setting) | Peak I_D ≤ 0.5 A (rating); the output figure and its limit: task 06-SIM-4 (open) |
| 05-4 | Reflection at `RP_05_INTR` against R_L = 56.5 Ω, 902–928 MHz | Information, not pass or fail: a proxy for the power from the cell, which the objective counts directly (network design: 0.083 / 0.054 / 0.045) |
| 05-5 | \|Z\| at `RP_05_INTR`, 2f / 3f | Information, not pass or fail: proxies for the drain efficiency, which battery-to-RF counts directly (network design at 915 MHz: 6.4 Ω / 204 Ω) |
| 05-6 | Network loss (delivered/available), band average, roughness 1.2 | Information (0.270 dB computed; the load sizing assumes 0.25 dB) |
| 05-7 | Harmonics at `RP_05_OUT` in 05-COSIM, nominal values, with the loops' stray capacitance ×0.8 / 1.0 / 1.2 | 2f ≤ −40 dBc; 3f–6f ≤ −70 dBc; 7f ≤ −55 dBc (open question 6) |
| 05-8 | Peak I_D; peak V_DS; peak V_GS at the design point; peak V_GS of the RDS(on)-maximum part at 8.54 V and 60 °C; junction rise above the board | ≤ 450 mA; ≤ 20 V; ≤ 5 V; ≤ 6 V (computed 5.29 V); ≤ 40 K |
| 05-9 | Drive at `RP_05_IN` for +28.0 dBm, typical curves, against the driver's OP1dB | ≤ 14.53 dBm at 24.1 mA, board 25 °C, V_PA 8.64 V (computed 13.93–14.29 dBm); ≤ 16.21 dBm at 40 mA, board 60 °C, V_PA 8.54 V (computed 31.1–36.0 mW) |
| 05-10 | Stability with both networks, 10 MHz–6 GHz | Loop of the GRF2013's output and the final's input below 1; the GRF2013's \|Γ_in\| < 1; K and μ reported |
| 05-11 | \|Γ\| at the GRF2013's RF_OUT, 902–928 MHz | ≤ 0.10 on each channel |
| 05-12 | NGSolve vs Palace | Z at `RP_05_PAD` within 2 %; CH, C2, C3 and C4 branch resonances within 1 % |
| 05-13 | Taylor test | second-order convergence (00 §5.5) |
| 05-14 | Printed loops, 3D model vs `meander_inductor.py` | L within 2 %; Q within 15 %; stray capacitance within 20 % |
| 05-15 | Extent: output network, V_PA island to node C; both stages | ≤ 12 mm × 12 mm; ≤ 15 mm × 15 mm |
| 05-16 | Parts rules | No wound or chip inductor; every inductor one trace on layer 1 over solid ground; no inductors in parallel; every capacitor a value verified active and in stock |
| 05-17 | Couplings L2–L3, LF–T1, LF–L2 from the 3D model | Reported; final tuning lengths inside the §4.6 bounds |
| 05-18 | Tuning range | The §4.6 conditions are restored for C_OUT 2.95–4.75 pF and die inductance 0–0.30 nH with the five lengths alone, and over 2.70–4.98 pF with one capacitor change in the same footprint |
| 05-19 | No closed models | Every model file in `src/circuit/models/` is plain text built from datasheet or own measured data |
| 05-20 | Clearance | ≥ 6 mil everywhere, within one net as across nets: no copper gap, slot, notch, neck or sliver under 6 mil; loop traces and gaps ≥ 0.20 mm; part bodies ≥ 0.20 mm apart |

## 7. Bench follow-up (outside the agent's scope; the agent prepares it)

- The 05-CV-1 coupon and one confirmation board: the tuned layout with selectable via positions on the four tuning traces by solder bridge, covering the changes of the §4.6 table; a movable C2 footprint for T1; and the alternates of §4.6: 2.2 pF for CH, 2.7 pF and 2.4 pF for C2.
- **05-MEAS-1, compression sweep on at least five parts:** output power, drain current and drive power against input level at 25 °C and 60 °C, compared with the §4.1 table. This is the only way to learn the part-to-part spread of the gain.
- **05-MEAS-2, harmonics of the first boards against the mask:** 2f to 10f at `RP_05_OUT` on at least five boards before and after the one-time trimming of the tuning traces. This is the measurement the nominal-mask rule waits for; the unit-spread figures of §4.3 are compared with it.
- Bring-up order: gate bias trim (10 mA quiescent) → cold S-parameters at `RP_05_PAD` → pick the lengths (and CH or C2 if needed) from §4.6 → efficiency and output power versus V_PA → drain waveform (high-impedance probe) against 05-HB-1 → harmonics 2f–10f → 10:1 VSWR at all phases → V_PA overshoot at turn-off.

## 8. Deliverables

`src/params/stage05.yaml`, `src/geometry/final_stage.py` (both stages: die footprint, loops, traces, lands, ports), `src/circuit/models/epc2038_open.cir`, `src/circuit/fit_cold_fet.py`, `src/circuit/stage05_hb.cir`, `src/em/stage05/{ngsolve,palace}/…`, `src/tests/test_stage05.py`, KiCad footprint (rotated die) and zones, `docs/stage05/REPORT.md`, refreshed `src/prototypes/results/*`.

## 9. Open questions

1. Can the assembler place a 0.9 mm bumped die at 0.45 mm pitch on this laminate, and is underfill needed?
2. Which corner must the +28.0 dBm hold at? The load is sized for a 3.3 Ω part at 8.54 V, and the design holds that part inside the 6 V gate rating; with the datasheet curves it then needs 68.6–105.7 mW of drive at a 60 °C board, above the GRF2013's measured range (62 mW at 56 mA). Parts on the typical curves need 24.7–36.0 mW. Until samples are measured (05-MEAS-1) the requirement is stated for the typical curves, and a part at both datasheet limits is not covered.
3. The part-to-part spread of the transfer curve and of C_OSS is not in the datasheet. C_OSS has a production limit of 2.4 pF at 50 V against 1.6 pF typical; if the whole curve scaled by that ratio, C_OUT would be 5.8 pF, outside the 4.98 pF that §4.6 covers with a capacitor change.
4. Peak drain current is 62–66 % of the 0.5 A rating, which the datasheet gives as both the continuous and the pulsed limit. Is that margin acceptable?
5. Bias feed resistor: 470 Ω costs 2.1 mW of drive; 2.2 kΩ would need 19.5 mW of drive instead of 21.3 mW (`final_stage_drive.py`), but the gate leakage limit (0.5 mA at 5 V) could then shift the bias by 0.2 V. Decide after measuring the leakage of samples at the operating swing.
6. The mask is 2f −40 dBc, 3f–6f −70 dBc and 7f −55 dBc. 2f and 7f are outside the FCC restricted bands; 8f to 10f, partly inside them, are not yet in the program's harmonic list (05-EM-2 adds them). Confirm the limits for 8f to 10f.
7. Shield-can lid height over this stage (it lowers the inductance of the loops and affects 4f–7f). Antenna connector type.
