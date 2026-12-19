# PRD 05 — Final stage: one EPC2038 (eGaN FET die), class F, on the regulated rail V_PA

**Priority:** highest. With the single GRF2013 driver of stage 04, the system target needs drain efficiency × VRM efficiency ≥ 65.1 % (`efficiency_budget.py`). The TPS63070 gives 88.2 % at a 3.7 V cell (read from TI's curve), so this stage must reach ≥ 73.8 % drain efficiency; the harmonic balance on the datasheet curves gives 75.5 % (`final_stage_drive.py`). The margin is under two points.
**Gain:** 14.1 dB at the design point and 12.9–14.9 dB over temperature and the VRM tolerance, computed from the datasheet's typical curves (§2.1, §4.1). The datasheet gives no minimum or maximum transfer curve, so the part-to-part spread of the gain is not known until samples are measured (05-MEAS-1).
**Read first:** `00_system/PRD.md` (stackup, toolchain, adjoint method §5, provenance rule §4.1) and `src/CLAUDE.md` (binding rules for programs and documents).
**Prototype programs** (in `src/prototypes/`, stored outputs in `src/prototypes/results/`): `epc2038_sizing.py` (operating point, parasitic bounds), `epc2038_iv.py` (device curves from `data/epc2038_datasheet_curves.json`), `output_network_printed.py` (output network, layout and picture), `meander_inductor.py` (field solver for the printed loops), `output_network_tuning.py` (tuning ranges against the device bounds), `final_stage_drive.py` (drive, gain, drain efficiency), `efficiency_budget.py`, `vrm_spec.py`. Every start value below comes from one of them unless marked otherwise.

**Design rules for this stage (owner's requirements).**
- **No closed models.** The passives follow from the load line, from the datasheet's output-charge figures and from the die footprint. No vendor nonlinear model, no vendor S-parameters and no commercial simulator licence is needed to fix any part value. A harmonic-balance run with an open model built from datasheet curves (task 05-HB-1) only confirms waveforms; it must not move a passive by more than the tuning ranges of §4.6. If it does, the design is at fault and is raised, not patched.
- **Every inductor is printed.** No wound or chip inductor anywhere in the stage. Each inductor is one trace on layer 1; the ground on layer 2 stays solid under the whole stage.
- **The output network fits in 12 × 12 mm.**
- **The harmonic mask is met by the network's own sections,** never by the self-resonance of an inductor: it must hold with the loops' stray capacitance 20 % off either way.
- **The mask is a design goal at nominal values.** Tolerance corners and unit spread are computed and reported; they are not design constraints until samples have been measured (`src/CLAUDE.md` rule 4).

---

## 1. Function and interfaces

| Port / plane | Description | Impedance | Level |
|---|---|---|---|
| `RP_05_IN` | Input from stage 04 (driver output), 50 Ω microstrip | 50 Ω | +14.1 dBm (25.7 mW) at the design point; +13.4 to +15.4 dBm over −20 to +60 °C and the VRM tolerance |
| `RP_05_GATE` | Gate bump pad of Q5 | ≈ 8 Ω − j20 Ω (§4.1) | ±1.45 V swing about the bias at the design point (±1.3 to ±1.75 V) |
| `RP_05_PAD` | Drain pad: junction of CH, the LF loop and T1 | 23.2 + j20.7 Ω at 915 MHz | — |
| `RP_05_INTR` | Intrinsic drain: behind the die, bump and neck inductance, across the output capacitance. **Network targets are defined here** | 48.0 Ω at 915 MHz | — |
| `RP_05_OUT` | 50 Ω microstrip (2.08 mm) at the antenna connector launch | 50 Ω | +28.0 to +29.1 dBm |
| `V_PA` | Drain supply from the VRM (stage 06) | — | 8.28 V from the TPS63070 (8.05–8.68 V with tolerance), 106–121 mA |
| `VG_FINAL` | Gate bias from stage 06, set per unit by firmware (stage 07) | — | 2.33 V on the typical curve for 10 mA; 1.4–3.2 V over the threshold spread; ramped |

## 2. Device data (EPC2038, EPC datasheet revision of July 2023)

| Quantity | Value | Use here |
|---|---|---|
| Type, package | Enhancement-mode GaN FET, bumped die 0.9 × 0.9 mm, 4 bumps at 0.45 mm pitch: pad 1 gate, pad 3 drain, pads 2 and 4 source | Layout §4.2, §4.5 |
| V_DS, I_D | 100 V; 0.5 A continuous and 0.5 A pulsed | Peak V_DS 16.6 V, peak I_D 334–379 mA (76 % of the rating) |
| R_DS(on) | 2.1 Ω typ, 3.3 Ω max at V_GS 5 V, 0.05 A, 25 °C | Knee voltage 0.74–1.19 V |
| V_GS | 6 V max; integrated reverse gate clamp diode | Peak gate voltage 3.8 V at the design point; up to 4.9 V for a part at the threshold maximum, hot |
| V_GS(th) | 0.8 / 1.7 / 2.5 V at 0.1 mA | Gate bias is trimmed per unit |
| C_ISS, C_OSS, C_RSS | 7–8.4 pF; 1.6 pF typ, 2.4 pF max; 0.02 pF (all at 50 V) | — |
| Q_OSS; C_OSS(ER); C_OSS(TR) | 134 pC; 2.2 pF; 2.7 pF (0–50 V) | Bound on the output capacitance, §3.2 |
| R_G; Q_G; Q_GS | 4.8 Ω; 44 pC; 20 pC | Drive power, §4.1 |
| Gate leakage | 0.1 µA typ, 0.5 mA max at V_GS 5 V, 25 °C; 1 mA max at 125 °C | Limits the value of the bias feed resistor |
| Thermal | R_θJC 27, R_θJB 91, R_θJA 100 K/W | 196–336 mW dissipated: 20–34 K rise |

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

Class F with third-harmonic peaking: V1 = (2/√3)(V_PA − Vk), half-sine drain current, I_pk = π·I_dc, Vk = R_DS(on)·I_pk. The load is sized for +28.0 dBm at the antenna at V_PA = 8.04 V (just below the VRM minimum) **with the maximum R_DS(on)**: **R_L = 48.0 Ω at the intrinsic drain.** This table assumes the gate is driven to about 5 V at the current peak, where R_DS(on) is the datasheet value. §4.1 gives what the stage does at the drive actually used, and the drive each row of this table would need.

| V_PA | R_DS(on) | P at antenna | I_dc | I_pk | Knee | Peak V_DS | Ideal drain efficiency |
|---|---|---|---|---|---|---|---|
| 8.04 V (sizing) | 3.3 Ω max | +28.00 dBm | 106 mA | 334 mA | 1.10 V | 15.0 V | 78.3 % |
| 8.28 V (nominal) | 3.3 Ω max | +28.26 dBm | 109 mA | 344 mA | 1.13 V | 15.4 V | 78.3 % |
| 8.28 V (nominal) | 2.1 Ω typ | +28.70 dBm | 115 mA | 362 mA | 0.76 V | 15.8 V | 82.4 % |
| 8.68 V (max, power save) | 2.1 Ω typ | +29.11 dBm | 121 mA | 379 mA | 0.80 V | 16.6 V | 82.4 % |

"Ideal" means the class F waveform with the knee only; switching overlap, the finite 3f impedance and the network loss (0.21 dB, counted separately) come off it. The harmonic balance of §4.1 gives 75.5 % at the design point, where the drive is ±1.45 V and the stage delivers +28.0 dBm; the 82.4 % row is approached only above ±2.2 V of drive.

If the 3f open is lost completely the stage falls back to class B on the same load: 1.25 dB less power (+27.4 dBm for a typical part at 8.28 V) and about 68 % drain efficiency. Both requirements therefore depend on the 3f termination being tuned (§4.6).

### 3.2 The device unknowns, bounded without S-parameters

| Quantity | Bound | From |
|---|---|---|
| Output capacitance over the 0.7–16 V drain swing | 2.7–5.0 pF; design value 3.84 pF | C_OSS falls with voltage, so the charge-equivalent value over 0–16 V is at least the 0–50 V value (2.7 pF) and at most (Q_OSS − 1.6 pF × 34 V)/16 V = 5.0 pF. The lower end would need a flat C_OSS curve and is unlikely |
| Die metal and bumps (drain–source loop) | 0–0.3 nH; design value 0.15 nH | Bump pair as a two-wire line 0.11 nH (0.2 mm bump stack assumed) plus at most 0.14 nH of lateral path on the die |
| Board neck from the drain bump to `RP_05_PAD` | 0.20 nH in the network program; 0.54 nH in the field solution | The network program's value is a layout estimate that the field solution does not confirm: the network is to be re-designed with the field value (task 05-EM-2, open item a). Not a device unknown |
| Bump pad capacitance to ground | 1.3 fF | Negligible |

Reactances for scale: 0.15 nH is j0.9 Ω at f0 and j2.6 Ω at 3f against R_L = 48 Ω; the output capacitance is −j45 Ω at f0 and −j15 Ω at 3f. What these bounds do to the network is in §4.6.

## 4. Sub-layouts

### 4.1 Input match and gate bias (`RP_05_IN` → `RP_05_GATE`)

All values here are start values (engineering estimates from datasheet numbers).

| Element | Start value | Implementation | Parameter |
|---|---|---|---|
| Gate load | R_G 4.8 Ω in series with 8.8 pF (gate charge curve plus the charge pulled through C_GD), plus 3.3 Ω reflected from 0.25 nH of source inductance: ≈ 8 Ω − j20 Ω | — | `final_stage_drive.py`; confirmed by 05-CV-1 |
| DC block at `RP_05_IN` | 100 pF 0402 C0G | — | fixed |
| Match, 50 Ω → gate | Low-pass L-section: shunt 8.2 pF at the 50 Ω end, then a printed series inductor of about 6.7 nH (0.3 mm trace, 0.604 nH/mm, about 11 mm, on the axis toward −x) | Printed on layer 1, like every inductor of this stage | `tl_g_len` [6, 14] mm, `cg_in_pF` (standard value) |
| Gate bias feed | 470 Ω 0402 from `VG_FINAL` to the gate trace, 100 pF + 10 nF at the bus | Takes 2.2 mW of the drive. 2.2 kΩ would take 0.5 mW, but a part at the gate-leakage maximum would then shift its own bias by up to 0.2 V | fixed; open question 6 |
| Damping, if 05-STAB needs it | 100 Ω + 22 pF in series from the gate trace to ground | — | optional |

**Drive and gain (`final_stage_drive.py`).** The program runs the harmonic balance of `drain_hb.py` (the one used for the output network and the end-to-end run) on the current surface of §2.1 into an idealised network: a sinusoidal gate voltage, R_L = 48.0 Ω at f0 and |Z(3f)| (the output network's value, read from `results/output_network_printed.json`) at 3f, all other harmonics up to 7f shorted, and self-heating through R_θJB = 91 K/W. The power the driver must deliver is the loss in R_G, the power passed on through the source inductance, the loss in the bias feed, and 0.3 dB for the match.

Typical curves, V_PA = 8.28 V, board at 25 °C, quiescent current 10 mA:

| Gate swing | Peak V_GS | At the antenna | Drain efficiency | Drive at `RP_05_IN` | Gain |
|---|---|---|---|---|---|
| ±1.00 V | 3.33 V | +25.5 dBm | 57.4 % | 12.6 mW | 14.7 dB |
| ±1.20 V | 3.53 V | +27.0 dBm | 67.6 % | 18.1 mW | 14.6 dB |
| **±1.45 V** | **3.79 V** | **+28.0 dBm** | **75.5 %** | **25.7 mW (+14.1 dBm)** | **14.1 dB** |
| ±1.80 V | 4.13 V | +28.6 dBm | 79.4 % | 36.8 mW | 13.2 dB |
| ±2.20 V | 4.53 V | +28.9 dBm | 80.5 % | 51.1 mW | 12.0 dB |
| ±2.80 V | 5.13 V | +29.1 dBm | 80.3 % | 76.2 mW | 10.5 dB |

The gain is not one number. It is 14.7 dB at small drive and falls as the stage saturates, because each extra tenth of a decibel of output costs more gate swing. The design point is the drive that gives +28.0 dBm: 25.7 mW = 13.0 mW in R_G + 8.8 mW through the source inductance + 2.3 mW in the bias feed, times 1.07 for the match. There the drain draws 107 mA with a 332 mA peak.

What moves the gain at +28.0 dBm, and where each figure comes from:

| Cause | Gain | Drive | Basis |
|---|---|---|---|
| Design point | 14.1 dB | 25.7 mW | Datasheet typical curves |
| Board at 60 °C (junction 80 °C) | 13.3 dB | 31.1 mW | Datasheet 125 °C curves, interpolated |
| Board at 60 °C and V_PA at 8.05 V | 12.9 dB | 34.7 mW | Same, with the VRM tolerance |
| Board at −20 °C | 14.9 dB | 21.7 mW | Extrapolated below 25 °C |
| Source inductance 0.15 / 0.35 nH | 14.8 / 13.6 dB | 22.0 / 29.5 mW | Layout estimate 0.25 nH ±0.1 nH; not device data |
| C_ISS at its maximum (8.4 pF) | 13.0 dB | 33.7 mW | Datasheet limit |
| Quiescent current 2 / 30 mA | 12.9 / 15.3 dB | 34.1 / 19.8 mW | Design choice: drain efficiency 77.2 / 72.8 % |
| +28.7 dBm instead of +28.0 dBm | 12.8 dB | 41.5 mW | Design choice: more saturation |
| **Limit case:** R_DS(on) 3.3 Ω and C_ISS 8.4 pF together | 10.9–11.5 dB | 47–54 mW | Datasheet maxima, plus an assumption about the transfer curve of such a part. Not evidence that such parts exist |
| Limit case, board at 60 °C | 9.5–10.2 dB | 64–74 mW | Same |

For a part on the typical curves the gain is 12.9–14.9 dB over −20 to +60 °C and the VRM tolerance. The limit case stacks two datasheet maxima and needs an assumption, because the datasheet says nothing about the transfer curve of a 3.3 Ω part; the two readings in the program (extra resistance only, or less current as well) differ by 0.5 dB. Whether parts near those limits ship is not known. A compression sweep on a handful of samples settles it (05-MEAS-1).

What this model leaves out: the output capacitance varies from 4.2 to 3.4 pF over the swing and is treated as tuned out; the curves are static; the harmonic shorts are ideal apart from |Z(3f)|. Task 05-HB-1 repeats the run in Xyce with those included.

- Bias: 10 mA of quiescent drain current, set per unit (stage 07). The sweep in `efficiency_budget.py` puts the best battery-to-RF efficiency at 5–10 mA; 10 mA needs 25 % less drive than 2 mA and costs 1.7 points of drain efficiency. On the typical curve 10 mA is at 2.33 V, 0.63 V above the 0.1 mA threshold, so over the threshold spread (0.8–2.5 V) the bias is 1.4–3.2 V. `VG_FINAL` must reach 3.3 V. Peak gate voltage: 3.79 V at the design point, 4.1 V hot at the lowest V_PA, and up to 4.9 V for a part at the threshold maximum; the rating is 6 V.
- **Objective (05-IN):** J_in = |Γ_in(915)|² + 0.5 (|Γ_in(902)|² + |Γ_in(928)|²) with the gate terminated in the impedance from 05-CV-1.

### 4.2 Device placement

- Q5 at the origin, **rotated 45° counter-clockwise** (user instruction). The gate bump then lies on the −x axis at (−0.318, 0), the drain bump on the +x axis at (+0.318, 0), and the two source bumps on the ±y axes at (0, ±0.318). The RF path runs straight through the die, and each source bump drops into its own ground pad with two vias at y = ±1.05 mm.
- Source inductance sets gain and stability: keep the two source paths symmetric, vias as close to the bumps as the fabricator allows (via-in-pad if available), and include them in the EM model. 0.2 nH is assumed.
- Drain: a 0.25 mm neck from the drain bump into the 1.0 × 1.0 mm drain pad centred on x = 1.1 mm (`RP_05_PAD`).
- Assembly: bumped die at 0.45 mm pitch on a 0.762 mm low-Dk laminate. Follow the EPC assembly guidance for pad definition and stencil; confirm with the assembler before layout release (open question 2).

### 4.3 Output network: class F load, harmonic terminations and low-pass, every inductor printed (`RP_05_PAD` → `RP_05_OUT`)

Program: `output_network_printed.py`, run as `timeout 45 python3 output_network_printed.py`. Results: `results/output_network_printed.txt` and `.json` (values, loop centre lines, harmonics, tolerance figures). The run ends with `RESULT: PASS` or `RESULT: FAIL`, and with a non-zero exit code if a condition, the clearance check or the outline fails.

Topology, from the drain pad to the 50 Ω line: CH to ground – LF to V_PA – T1 – C2 to ground – L2 – CB – C3 to ground – L3 – C4 to ground. LF, L2 and L3 are plain open loops; T1 is a straight trace. No inductors are in parallel. Capacitors are Murata GJM1555 C0G 0402 in standard values whose part has been seen active and in stock on a live distributor page (`00_system/BOM_verified.md`).

| Ref | Value | Part or printed dimension | What it does |
|---|---|---|---|
| CH | 3.9 pF | GJM1555C1H3R9BB01D (±0.1 pF); tuning trace `ch_len` = 1.88 mm × 0.4 mm to two vias | Branch series-resonant at 2.10 f0: the 2f short at the drain. Above resonance the branch is inductive and, with LF and T1, resonates the output capacitance at 3f (the 3f open) |
| LF | 3.61 nH | Loop 1.75 mm square, trace 0.350 mm; Q 156 smooth, 130 with the roughness factor 1.2; stray 0.36 pF | Drain feed from the bypassed V_PA island; shunt inductance of the match |
| T1 | — | Trace `t1_len` = 3.90 mm × 0.300 mm, drain pad to node A | Series element of the match |
| C2 | 2.4 pF | GJM1555C1H2R4WB01D (±0.05 pF); tuning trace `c2_len` = 1.23 mm | Branch series-resonant at 2.99 f0: keeps 3f out of the load |
| L2 | 3.41 nH | Loop 1.72 mm square, trace 0.303 mm; Q 131 / 109; stray 0.34 pF | Series element of the first low-pass section, node A to CB |
| CB | 47 pF | GJM1555C1H470FB01D (±1 %), in series | DC block |
| C3 | 1.2 pF | GJM1555C1H1R2WB01D (±0.05 pF); tuning trace `c3_len` = 1.20 mm | Branch series-resonant at 4.25 f0: rejection at 4f and 5f, node B |
| L3 | 5.31 nH | Loop 2.60 mm square, trace 0.292 mm; Q 139 / 116; stray 0.46 pF | Series element of the second low-pass section, node B to node C |
| C4 | 2.4 pF | GJM1555C1H2R4WB01D (±0.05 pF); tuning trace `c4_len` = 4.31 mm | Branch series-resonant at 2.01 f0: second 2f trap, at node C before the 50 Ω line |

Nine elements: five capacitors, three printed loops, one printed trace. Loop traces and gaps are 0.20 mm or more; the 6 mil process limit is a reserve.

Result at nominal values, loops as drawn and field-solved, roughness factor 1.2 on the loops:

| Frequency | Z at `RP_05_PAD` | Z at `RP_05_INTR` | Loss, pad to load |
|---|---|---|---|
| 902 MHz | 22.0 + j20.2 Ω | 44.2 + j2.0 Ω | 0.204 dB |
| 915 MHz | 23.2 + j20.7 Ω | 45.4 − j1.1 Ω (reflection 0.030 against 48.0 Ω) | 0.210 dB |
| 928 MHz | 24.7 + j21.3 Ω | 46.3 − j4.6 Ω | 0.216 dB |
| 1830 MHz (2f) | 0.43 − j2.60 Ω | \|Z\| = 1.6 Ω = 0.03 R_L | — |
| 2745 MHz (3f) | 0.15 + j10.1 Ω | \|Z\| = 240 Ω = 5.0 R_L | — |

- Loss by element at 915 MHz: LF 0.054, L3 0.043, L2 0.029, CH 0.024, CB 0.018, C4 0.016, T1 0.015, C2 0.006, C3 0.001 dB. Band average 0.210 dB against the 0.25 dB allowance of the efficiency budget.
- Harmonics at the load against the mask (−70 dBc for 2f to 6f, −55 dBc for 7f):

| Stray capacitance of the loops | 2f | 3f | 4f | 5f | 6f | 7f |
|---|---|---|---|---|---|---|
| As computed | −70.3 | −70.0 | −80.2 | −72.2 | −74.2 | −59.5 dBc |
| × 0.8 | −70.0 | −70.0 | −81.0 | −73.8 | −77.0 | −63.8 dBc |
| × 1.2 | −70.5 | −70.0 | −79.4 | −70.5 | −71.3 | −55.0 dBc |

  Assumptions: half-sine drain current (I2 = 0.424 I1, I4 = 0.085 I1, I6 = 0.036 I1), odd harmonics 0.1 I1, and the 3f voltage at the die limited to V1/3 (the square-wave content; a saturated stage cannot hold more). 05-HB-1 replaces these currents. 2f and 3f sit on the limit with no margin: that is what a design to the nominal mask gives, and it is the first thing to measure.
- 3f, 4f, 5f and part of 6f fall in FCC restricted bands (47 CFR 15.205); 2f (1804–1856 MHz) and 7f do not.
- **Unit spread, reported and not a constraint.** 2000 samples (shunt capacitors ±0.05 pF, CH ±0.1 pF, CB ±2 %, etched inductances ±2 %, trace lengths ±0.05 mm, nothing re-tuned), 2.5 % to 97.5 %: reflection 0.01–0.06; \|Z(2f)\| 0.6–2.8 Ω; \|Z(3f)\| 192–326 Ω; loss 0.20–0.22 dB; 2f −72.8 to −59.5 dBc; 3f −72.5 to −60.3 dBc; 4f to 7f stay within 1 dB of their nominal margin (−77.0, −71.0, −73.6, −58.8 dBc at 97.5 %). These are model estimates, to be compared with the first boards.
- **Capacitor inductance is the largest unknown.** The network program uses 0.45 nH from the pad edge to the far end of the body; this is our own estimate, not vendor data. Murata's measured data gives 0.31–0.35 nH for the shunt parts alone (§4.4). With that figure 20 % low the untrimmed levels are 2f −53.8 and 3f −55.6 dBc; 20 % high, −68.0 and −56.8 dBc. The tuning traces are trimmed once on the first board for this (05-EM-1 measures the figure before that).

How the values are found: 17 variables. Twelve are printed dimensions and all are continuous (four tuning lengths, the T1 length and width, and the inductance and trace width of each loop). Five are capacitors, fixed one at a time at values whose part is verified in stock. Gradients come from automatic differentiation; the optimiser is local from a written start point. Each loop is then drawn and field-solved and the line model recalibrated on it, until the calibration moves by less than 2 %. Objective: the power drawn from the cell for +28.0 dBm at the load, typical part at the design point (8.28 V, board 25 °C, 10 mA quiescent current), averaged over the 902, 915 and 928 MHz channels: the drain's DC power over the VRM efficiency plus the driver for the drive needed and the rest of the transmitter (`efficiency_budget.py`). It comes from the harmonic balance of `drain_hb.py` (the EPC2038 on its datasheet curves, harmonics 1 to 7, self-heating, gate swing solved for the load power) into the network's impedance at `RP_05_INTR` and its transfer to the load; the gradient is exact (implicit function theorem). Network loss, the 2f short and the 3f open count by what they cost in power from the cell. Conditions: the mask on the three channels, with the assumed harmonic currents at the three stray-capacitance cases and with the balance's own currents; guard rails 05-4 (reflection ≤ 0.10 on each channel) and 05-5 (\|Z(2f)\| ≤ 0.1 R_L, \|Z(3f)\| ≥ 3 R_L); the RDS(on)-maximum part at 8.05 V and a 60 °C board reaches +28.0 dBm inside the 6 V gate rating on each channel (the sizing case of the load, which the typical part's optimum would otherwise spend); the drive at the design point at or below 25.31 / 24.90 / 26.34 mW at 915 / 902 / 928 MHz, the drive the stage needed when the owner set this limit (the driver's compression margin); the drain efficiency at or above the efficiency budget's break-even on each channel; outline ≤ 12 × 12 mm; each loop with an opening of at least 0.7 mm.

### 4.4 Model of the printed loops, and what the EM work replaces

- **Field solver (`meander_inductor.py`).** Partial-element solution at 915 MHz with the ground plane as an image, skin and proximity effect resolved in the trace cross-section, ground-plane loss added by perturbation. On a straight microstrip it reproduces the Hammerstad–Jensen inductance within 0.5 % and Pucel's resistance within 3 % for 0.152, 0.4 and 1.0 mm widths, and the exact DC resistance. A mesh change moves Q by 2 %.
- **Loop model in the network.** Each loop is a uniform lossy line: its length from the inductance per length of its trace width, its resistance with the roughness factor 1.2 and rising as √f, and its stray capacitance spread along it with the laminate's loss tangent. Three factors and the lead length are calibrated on the field solution of the loop as drawn, so the model equals the field solution at the design point.
- **Capacitors, vendor data** (`src/circuit/murata_caps.py`, Murata GJM S-parameter library v79, at 915 MHz): 1.2 pF 0.333 nH, 0.228 Ω; 2.4 pF 0.345 nH, 0.172 Ω; 3.9 pF 0.312 nH, 0.134 Ω; 47 pF 0.285 nH, 0.073 Ω. Murata calibrates by TRL in 2-port shunt mode with the reference plane at the end face of the land pattern, then removes the land pattern and the via holes, so the data is the part alone. The fixture has its ground 0.10 mm (microstrip, to 8.5 GHz) or 0.16 mm (coplanar, to 20 GHz) below the part, against 0.762 mm here. The inductance of a current loop depends on that distance, so the figure does not carry over to our board without a correction.
- **Component placeholders in the network program (our estimates), to be replaced by task 05-EM-1:** 0402 C0G ESL 0.45 nH and ESR 0.12 Ω at 1 GHz rising as √f; via pair 0.28 nH; V_PA bypass path 0.40 nH; die and bumps 0.15 nH; drain neck 0.20 nH (field solution: 0.54 nH, task 05-EM-2).
- **Not in the model, to be given by task 05-EM-2:** coupling between L2 and L3 (0.54 mm between their nearest edges), between LF's lead and T1, and to the ground copper beside the leads; current crowding in the loop corners; the effect of a shield-can lid.
- The 3D model meshes the three loops, T1, the tuning traces and all pads and vias as copper. Capacitors stay lumped (R–L–C elements on their pads, from the vendor's S-parameter or SPICE model).

### 4.5 Layout

Picture: `stage05_layout.png` in this folder, drawn by `output_network_printed.py`; the loop centre lines are in `results/output_network_printed.json`. Origin at the die centre, +x toward the antenna, mm.

| Item | Position |
|---|---|
| Q5 | Origin, rotated 45° counter-clockwise: G (−0.318, 0), D (+0.318, 0), S (0, ±0.318) |
| Drain pad | 1.0 × 1.0, centred on x = 1.1 |
| CH | Capacitor on the pad edge toward −y; tuning trace to a via land at its end |
| LF | Rises on +y from the drain pad's top edge; cold end on the V_PA island beside the die, whose bypass capacitor sits on the +y source ground pad |
| T1 | x = 1.1 … 5.00 on y = 0, to node A |
| C2 | At node A toward +y; via land at the end of its tuning trace |
| L2 | Hangs on −y between node A and CB; loop outline x = 5.5 … 7.3 |
| CB, node B, C3 | CB in line on y = 0 after L2; C3 at node B toward +y |
| L3 | Hangs on −y between node B and node C; 0.54 mm from L2 |
| C4, 50 Ω line | C4 at node C toward +y; the 2.08 mm line starts 0.20 mm clear of the L3 loop |
| Extent | 11.90 mm × 9.71 mm including the V_PA island |

Drawing conventions, which the KiCad layout must keep: every capacitor sits with 0.3 mm of each end on copper; a tuning length (`ch_len`, `c2_len`, `c3_len`, `c4_len`) runs from the capacitor's far end to the centre of its two ground vias; the trace ends in a ground land that carries both vias. `t1_len` runs from the centre of the drain pad to node A. Each loop has both terminals on one straight side, 0.30 mm apart edge to edge.

Checks made by the program on every run: clearance of 6 mil between every pair of shapes that is not joined and between non-adjacent segments of each loop (29 shapes: no violation); outline inside 12 × 12 mm. The 10 nF and 22 µF V_PA capacitors of stage 06 sit on the feed, outside the drawn outline.

### 4.6 Tuning ranges: what the missing device data costs (`output_network_tuning.py`)

The five trace lengths (`ch_len`, `t1_len`, `c2_len`, `c3_len`, `c4_len`) are the tunable elements. Tuning bounds: a tuning trace not shorter than 0.3 mm and at most 2.0 mm longer than designed; T1 not shorter than 2.0 mm and at most 0.1 mm longer (the 12 mm outline). "Tuned" below is the smallest change of the lengths that restores: reflection at f0 ≤ 0.10, \|Z(2f)\| ≤ 0.1 R_L, \|Z(3f)\| ≥ 3 R_L = 144 Ω, every harmonic within 3 dB of its limit. Where the lengths alone cannot, one capacitor changes to another verified value in the same footprint and the lengths are tuned again.

| Device data | As built: reflection at f0 | \|Z(2f)\| | \|Z(3f)\| | Harmonic furthest above its limit | Tuning that restores the conditions |
|---|---|---|---|---|---|
| Design values (3.84 pF, 0.15 nH) | 0.03 (0.00 dB) | 1.6 Ω | 240 Ω | 3f −70.0 dBc (−0.0 dB) | None needed |
| Die inductance 0 nH | 0.05 (0.01 dB) | 0.5 Ω | 128 Ω | 3f −69.8 dBc (+0.2 dB) | CH trace +0.04 mm, T1 +0.01 mm, C2 trace +0.01 mm |
| Die inductance 0.3 nH | 0.02 (0.00 dB) | 3.7 Ω | 79 Ω | 2f −69.7 dBc (+0.3 dB) | C3 1.2 → 2.2 pF, then CH trace −0.41 mm, T1 −0.04 mm, C2 trace −0.05 mm, C3 trace −0.01 mm |
| Output capacitance +10 % (4.22 pF) | 0.07 (0.02 dB) | 1.6 Ω | 93 Ω | 2f −70.1 dBc (−0.1 dB) | C3 1.2 → 2.2 pF, then CH trace −0.21 mm, T1 −0.01 mm, C2 trace −0.07 mm, C3 trace −0.06 mm |
| Output capacitance −10 % (3.46 pF) | 0.05 (0.01 dB) | 1.6 Ω | 390 Ω | 3f −70.0 dBc (−0.0 dB) | None needed |
| Output capacitance at the upper bound (4.98 pF) | 0.17 (0.12 dB) | 1.6 Ω | 42 Ω | 2f −69.7 dBc (+0.3 dB) | C3 1.2 → 2.2 pF, then CH trace −0.85 mm, T1 +0.10 mm, C2 trace −0.88 mm, C3 trace +0.47 mm |
| Output capacitance at the lower bound (2.70 pF) | 0.14 (0.09 dB) | 1.6 Ω | 64 Ω | 5f −67.5 dBc (+2.5 dB) | Not restored by the lengths or by one capacitor change |
| 4.98 pF with 0.3 nH | 0.17 (0.12 dB) | 3.9 Ω | 31 Ω | 2f −68.8 dBc (+1.2 dB) | C3 1.2 → 2.4 pF, then CH trace −1.14 mm, T1 +0.03 mm, C2 trace −0.39 mm, C3 trace +0.63 mm |
| 2.70 pF with 0 nH | 0.14 (0.09 dB) | 0.5 Ω | 37 Ω | 5f −65.7 dBc (+4.3 dB) | Not restored by the lengths or by one capacitor change |

Reading:

1. **The fundamental match and the 2f short do not need device data.** Over the whole range the mismatch at f0 is at most 0.12 dB and \|Z(2f)\| stays below 0.1 R_L untuned.
2. **The 3f open is the sensitive item.** It is a resonance of the output capacitance with the network, so it moves with that capacitance and with the die inductance: untuned, \|Z(3f)\| falls from 240 Ω to 93 Ω for +10 % of capacitance and to 79 Ω at 0.3 nH, and the stage then runs toward class B (§3.1).
3. **The lengths alone restore the conditions for an output capacitance of 2.86–4.17 pF (−26 % to +8.7 %) and a die inductance of 0–0.23 nH.** The upper side is narrow because 2f and 3f have no margin at the load: moving the lengths to restore the 3f open pushes 2f at the load past the 3 dB allowance.
4. **Beyond that range one capacitor changes in the same footprint:** C3 from 1.2 pF to 2.2 pF (GJM1555C1H2R2WB01D, verified in stock) or to 2.4 pF covers +10 %, the upper bound, 0.3 nH, and both together. The lower bound of the capacitance (2.70 pF, which would need a flat C_OSS curve) is not restored by the lengths and one capacitor change; if 05-CV-1 lands there, re-run both programs with the measured value.
5. What this needs from the device is a capacitance figure to about ±9 %, not an S-parameter set: the datasheet's typical C_OSS curve gives 3.81–3.86 pF over the swing (§2.1), and one cold measurement on our own board (05-CV-1) gives the value of the parts in hand. The confirmation board carries selectable via positions on all four tuning traces and a movable C2 footprint for T1.

These are device-bound corners. Under the nominal-mask rule they are reported, and they decide the tuning provisions of the first board; they are not constraints of the design.

## 5. Tasks

### Data and open model (do these first)

1. **05-DAT-1, footprint.** Confirm on the EPC footprint drawing: bump order (§4.2), pad size, bump height. Re-digitize the datasheet figures from the PDF's vector data if possible (`digitize_datasheet_figures.py` works on screenshots) and re-run `run_all.sh` if any value moves by more than 2 %.
2. **05-CV-1, cold measurement plan (our own linear data).** A coupon with Q5, the LF loop and the V_PA island only: one-port S-parameters at `RP_05_PAD` at V_DS = 1, 2, 4, 8, 12, 16 V with V_GS = 0, and at `RP_05_GATE` with V_DS = 8.3 V, 0.5–6 GHz. Fit C_OSS(V), the series inductance, C_ISS and R_G. The agent prepares the coupon and the fit script (`src/circuit/fit_cold_fet.py`, scikit-rf); the measurement is bench work.
3. **05-HB-1, open-model harmonic balance.** `final_stage_drive.py` is the first version: static device, two voltage harmonics, ideal shorts. Build `src/circuit/models/epc2038_open.cir` for Xyce from the same data file: the table I_D(V_GS, V_DS, T) of `epc2038_iv.py`, C_OSS(V), C_GS, C_GD(V), R_G, bump and source inductances. Run HB (≥ 7 harmonics) into the §4.3 network. Report drain efficiency, output power, drive and gain against gate swing, harmonic currents I2…I7, waveforms, peak V_DS, V_GS and I_D, over V_PA 8.05–8.68 V and board temperatures −20, 25 and 60 °C. It must agree with `final_stage_drive.py` within 0.5 dB of gain and 2 points of drain efficiency; explain any larger difference. Put the harmonic currents into `LIMITS` of `output_network_printed.py` and re-run it. The passives must stay inside the §4.6 ranges; if not, raise it.
4. **05-STAB.** Small-signal K and μ from the same open model, 10 MHz–6 GHz, with the input match and the real output network; add the §4.1 damping branch only if needed.

### EM and adjoint tuning

5. **05-EM-1, component calibration.** (a) One printed loop of §4.3 on a 50 Ω line on this stackup: inductance, Q and stray capacitance against `meander_inductor.py`. (b) A mounted 0402 capacitor: model the body (terminations and electrodes) as a conductor on Murata's fixture (lands 0.45 × 0.60 mm, 0.50 mm apart, ground 0.10 or 0.16 mm below), adjust it until it gives Murata's measured inductance after the same land and via removal, then put the same body on our 0.762 mm board with its tuning trace and via pair. Extract the mounted inductance, the via inductance and the trace's nH/mm. **Fixture part done** (`src/geometry/cap0402.py`, `src/em/cap0402_fit.py`, results and pictures in `src/em/cap0402/`): a through line with the part in shunt, one terminal on the line, the other on a ground land joined to the ground plane by a via. The part alone is the shunt inductance with the part minus that of the same lands and via joined directly. The body is two terminations and an electrode bar at mid height; its width is fitted by Newton with the exact shape gradient (checked against finite differences). At 1.83 GHz: 1.2 pF 0.089 mm, 2.2 pF 0.108 mm, 2.4 pF 0.071 mm, 3.9 pF 0.121 mm, 47 pF 0.154 mm, each within 0.0002 nH of Murata's value. Not stated by Murata, and assumed: size, number and position of the via (one, 0.20 mm, behind the land), copper thickness, laminate permittivity (4.4), how the lands are removed, and the termination length (0.25 mm). **Capacitor model for the stage (`src/em/cap0402_sheet.py`):** a flat port sheet across each gap with a series inductance, resistance and capacitance attached; no 3D body in the stage model. The series inductance is the difference between the fitted body and the bare sheet, both solved on our laminate across the gap of the site. With the sheet sizes of the stage model: CH 0.116 nH, C2 and C4 0.149 nH, C3 0.136 nH (sheets 0.40 × 0.40 mm), CB 0.105 nH (0.30 × 0.25 mm), V_PA bypass 0.144 nH (0.50 × 0.25 mm, the 47 pF part's body until a part is chosen). Setting the series value on Murata's fixture instead would give 0.076 nH more at the shunt sites (0.14 mm of tuning trace), because the current in the part runs about 0.3 mm above the lands and that height counts for less over a ground 0.762 mm away than over one 0.10 mm away. The values rest on the electrode being at mid height. (c) The drain neck and pad: the series inductance from the drain bump to `RP_05_PAD` (0.20 nH assumed). Put the fitted values into `output_network_printed.py` and re-run it and `output_network_tuning.py`.
6. **05-EM-2, full 3D model.** `RP_05_INTR`-side lumped port at the drain bump → `RP_05_OUT`, with the three loops, T1 and the tuning traces as copper, capacitors as lumped elements, the V_PA island with its bypass, the source pads and all ground vias. Objective frequencies: 0.902, 0.915, 0.928, 1.830, 2.745, 3.660, 4.575, 5.490, 6.405 GHz. Broadband check 0.5–10 GHz in Palace, which adds 8f to 10f to the harmonic list. Extract the mutual inductances L2–L3, LF–T1 and LF–L2. Model: one field model of both stages, the input stage of `src/prototypes/INPUT_STAGE.md` and this network (`src/geometry/final_stage.py`, `src/params/stage05.yaml`, `src/em/stage05/ngsolve/em.py`, `network.py`), with 21 lumped ports taken from the port descriptors of the two layout programs (`output_network_printed.ports`, `input_stage.ports_b`): P1 from the drain land and G from the gate land to both source lands; P2 on the board edge, a vertical sheet as wide as the 50 Ω line (2.08 mm), from the line on layer 1 down to the ground on layer 2; RF_OUT from the GRF2013's pin 4 to its paddle; one port per capacitor and resistor site; and one vertical sheet at the edge of the board region for each DC feed (V_PA, +3.0 V RF, VG_FINAL, from SAW, DRV_TRIM), terminated in the feed's characteristic impedance (50 Ω for the SAW). The source lands, tabs, pads and vias are shared by the gate and drain loops, so the board's common source inductance is the field's mutual term Z(G, P1); only the die's share, L_DIE / 2, stays lumped. The antenna connector is not part of this model. Pictures, to be reviewed before a solve: `src/em/stage05/ngsolve/results/final_stage_em_layout.png`, `final_stage_em_3d.png` and `final_stage_em_die.png` (`render.py`). **Mesh** (`src/em/fem.py`, `src/em/edgesplit.py`): first-kind Nédélec elements of order 3 on a start mesh of 18,263 tetrahedra (373,536 unknowns; estimate of the adapted mesh, memory and time: `results/start_mesh.txt`), refined for twelve goals: Z at `RP_05_INTR` and the transfer from there to the load at 915, 1830 and 2745 MHz, and at 915 MHz Z at the intrinsic gate, Z at RF_OUT and the transfer from the drain to the gate, with every part attached. Tolerances: 1 % at 915 MHz, 5 % at 2f and 3f, at 2f not below 0.48 Ω; 1 % for the gate and RF_OUT, 5 % (at least 0.05 Ω) for the drain-to-gate transfer. Acceptance of both stages from one solution: `analyse.py` (`results/final_stage_acceptance.txt`): the conditions of §4.3, the drain efficiency at the break-even of the budget, the input stage (|Γ| at RF_OUT, match loss, drive margin) and the stability of the final with the die's small-signal model at its bias point, 10 MHz to 6.7 GHz, in its own terminations (the loop of the GRF2013's output and the final's input below 1, the GRF2013 loaded by the final), with μ reported. A tetrahedron counts with the product of the errors of the two fields of a goal; it is split at the one edge along which the fields change most, 0.2 of the edge from the steeper end, so elements become thin across a copper edge and stay long along it. Via walls are flat facets with the equivalent radius of the round wall (within 0.3 % of curved walls). Check: the order-3 sequence of these meshes to 1.79 M unknowns and an independent one of bisected meshes with curved walls extrapolate to the same values within about one tolerance: Z(915 MHz) 43.4 + j3.0 Ω, Z(2f) 10.8 − j16.7 Ω, Z(3f) 1.8 − j58.9 Ω. Error of the worst goal, in tolerances: 4.7 at 0.56 M unknowns, 2.8 at 0.80 M, 1.6 at 1.19 M, 0.9 at 1.79 M. A port-by-port indicator with bisection and order 2 needs 2.42 M for 5.8, which is 4.9 times more than the 0.50 M of this method (3.2 times for Z at 915 MHz alone). Solver: MUMPS as one process with threads (`src/em/mumps_ports.c`; speed: `src/em/profile/ANALYSIS.md`). **Result** (`results/stage05_network.txt`, a mesh of 2.42 M unknowns and order 2, error of the worst goal 5.8 tolerances, 1.5 % at 915 MHz; to be computed again with the mesh above `BACKLOG.md` B1):

   | | Limit | Circuit model | Field solution |
   |---|---|---|---|
   | Z at `RP_05_INTR`, 915 MHz | 48.0 Ω | 45.4 − j1.1 Ω | 42.9 + j3.4 Ω |
   | Reflection against 48.0 Ω | 0.03 | 0.030 | 0.068 |
   | \|Z(2f)\| | ≤ 4.8 Ω | 1.6 Ω | 25 Ω |
   | \|Z(3f)\| | ≥ 240 Ω | 240 Ω | 60 Ω |
   | Loss | 0.25 dB | 0.210 dB | 0.268 dB |
   | 2f at the load | −70 dBc | −70.3 | **−25.4** |
   | 3f at the load | −70 dBc | −70.0 | −61.0 |
   | 4f, 5f, 6f; 7f | −70; −55 dBc | −80.2, −72.2, −74.2; −59.5 | −82.6, −71.3, −75.4; −60.9 |

   **The lengths of §4.3 are not final: in the field solution the branches resonate too high.** `lengths.py` (`results/lengths.txt`, `.json`, picture `results/lengths_step.png`) makes one Gauss–Newton step per run, from the point the last run reached (`point_mm` of `results/lengths.json`). Unknowns: the five tuning lengths, the heights of the three loops away from the axis (a loop keeps its side along the axis and becomes a rectangle), the height of the input stage's L_D and the length of its gate trace, and the capacitors CH, C2, C3, C4, CB and the input stage's C_BLK, C_BYP inside the bounds of their design programs (terminations on top of the field Z, so their derivatives are exact and cost no field solution; the Murata data interpolated between the fitted values, the 47 pF body for the large values; the values of the field model in `src/prototypes/data/final_stage_field_parts.json`). Each run adapts a mesh at its start point as `em.py` does and computes the 21-port Z and its adjoint shape gradient at f0 to 7f0: the port solutions are their own adjoints, so the gradient needs no further solution, 2.1 s an unknown against 102 s for the solution. The gradient is checked against meshes moved by ±0.005 mm (largest error 8e-4). The step minimises the power from the cell, the objective of §4.3, computed by `drain_hb.py` from the field Z at f0 to 7f0 of the three channels, with Z linear in the lengths, the parts and the circuit on top exact, subject to the conditions of §4.3 (guard rails 05-4 and 05-5, the network loss at 915 MHz at most 0.25 dB, the mask with 0.3 dB of margin with the assumed and with the balance's harmonic currents, the sizing case inside the gate rating, the drive limit, the efficiency floor); SLSQP with exact gradients through the parts, the circuit and the balance, first with the capacitors continuous, then with stocked values fixed one capacitor at a time (nearest to a stocked value first, everything else re-optimised; stage 05's small capacitors the values with Murata data, CB 47 pF, C_BLK and C_BYP the E24 list of `input_stage.py`). If no point meets every condition, the step is the one with the least shortfall. A step is adopted if it has less violation than the start point, or if both have none and it needs less power from the cell. The conditions include the input stage (|Γ| at RF_OUT and match loss on each channel, the drive margins, the loop of the GRF2013's output and the final's input). The step logic is tested without a field solution on a synthetic 21-port built from the circuit models of both stages (`test_step.py`, the standard values in `test_snap.py`; the network algebra in `test_network.py`); `dry_step.py` makes the step on a stored field run without a field solution. Ranges: the tuning bounds of §4.6, a loop opening of at least 0.7 mm, narrowed to the clearance check of both stages, the 12 × 12 mm outline of this network and the 15 × 15 mm outline of both stages, with all unknowns together inside them; an unknown that wants to go further stops at the end of its range. Every result is confirmed on a mesh built and adapted at the new point; the prediction and that solution agree within the mesh error.

   Point reached after two runs, against the stored design (mm): CH +0.277, T1 +0.100 (end of its range: the outline is 12.00 mm wide; T1 would grow by 1.0 mm), C2 +0.819, C3 −0.231, C4 +0.559; heights LF −0.159, L2 +0.424, L3 +0.781. Outline 12.00 × 11.05 mm, no clearance violation. Solved on a mesh of 1.54 M unknowns (the adaption stopped at its limit of unknowns with an estimated remaining error of 3.1 tolerances):

   | | Limit | Stored design | Point reached |
   |---|---|---|---|
   | Reflection against 48.0 Ω | 0.03 | 0.062 | 0.037 |
   | \|Z(2f)\| | ≤ 4.8 Ω | 21.2 Ω | 5.2 Ω |
   | \|Z(3f)\| | ≥ 240 Ω | 59 Ω | 50 Ω |
   | Loss | 0.25 dB | 0.258 dB | 0.307 dB |
   | 2f, 3f at the load | −70 dBc | −26.9, −61.3 | −69.2, −69.9 |
   | 4f, 5f, 6f; 7f | −70; −55 dBc | −82.7, −71.5, −75.6; −61.1 | −85.9, −70.1, −72.8; −56.2 |
   | Sum of squared violations | 0 | 230.6 | 5.25 |

   The stored-design column is from the first run's mesh (2.18 M unknowns, 0.83 tolerances; `results/lengths.txt` of commit c492264). The second run's gain (5.92 → 5.25 squared violations, \|Z(3f)\| 47 → 50 Ω) is inside the mesh error of its check (3.1 tolerances). \|Z(3f)\| carries 5.16 of the 5.25 left. The class-F open needs the network, loaded with 50 Ω, to present j12.5 Ω at `RP_05_PAD` at 3f, so that it resonates C_OUT (3.84 pF) through L_DIE (0.15 nH); ±6 % of that reactance keeps \|Z(3f)\| ≥ 240 Ω. The field solution gives 0.22 + j19.6 Ω. **Cause: the drain connection, not the topology.** The inductance from the die to the node shared by CH, LF and T1 (Z(P1,P1) less the mutual Z(P1,CH), ground return included) is 0.54 nH; the circuit model of §4.3 assumes 0.20 nH. It is in series with every branch, so it shifts 2f and 3f together. With 0.54 nH the circuit model gives \|Z(3f)\| 48 Ω for the stored design, near the field solution's 59 Ω. Shortening CH alone restores the 3f open but detunes the 2f short.

   **How 2f, 3f and f0 separate.** The CH branch shorts the drain at 2f, so at 2f the rest of the network is hidden behind it. Its L·C product sets 2f; its L/C ratio at fixed product sets the 3f reactance; LF and the match then restore f0. The knob costs loss, because a larger CH makes LF carry more circulating current. The shared inductance therefore has to come down first. Field solutions on the start mesh (order 3, 1.83 GHz; branch `drain-connection`, `src/em/research/drain_connection/`):

   | Drain connection | Shared inductance |
   |---|---|
   | As drawn | 0.525 nH |
   | Neck widened from the bump to the full drain pad (0.178 mm to the source copper) | 0.464 nH |
   | Eight source vias instead of four, four of them near the bumps | 0.486 nH |
   | CH, with its land, 0.3 mm nearer the die | 0.445 nH |
   | All three | 0.346 nH |

   Circuit model re-designed for a shared inductance (capacitors continuous): at 0.35 nH every condition is met with CH 4.7 pF, loss 0.245 dB; at 0.40 nH CH 4.8 pF, 0.256 dB; at 0.54 nH the search found no point. With today's capacitors it found none from 0.30 nH up. The loss of the point reached, 0.307 dB, is 0.057 dB over its limit, about 1.3 % of the output power: more than half of the margin between 75.5 % and the 73.8 % drain efficiency the stage needs. **Open, in this order:** (a) draw the three changes of the drain connection, put the field value of the shared inductance into the network program, and re-design with CH near 4.7 pF (and C2, C3, C4) at values whose part is verified in stock; (b) confirm by `em.py` and `lengths.py`, with the loss and the band edges of 05-OPT in the objective. The stored design keeps the values of §4.3 until then; the point reached above is not adopted, because it compensates the 0.54 nH with trace lengths and is over the loss limit.
7. **05-OPT, adjoint optimisation.** Continuous controls: `ch_len, t1_len, c2_len, c3_len, c4_len` and the side and trace width of each loop (shape derivatives), starting from §4.3. Capacitor values are discrete: after each adjoint convergence, check whether a neighbouring verified value lowers J.
   ```
   J = (1/3)·Σ_{0.902,0.915,0.928} P_cell(f)      (drain_hb.py: power from the cell for +28.0 dBm at the load, typical part, 8.28 V, 25 °C)
   subject to the conditions of §4.3: |Γ_i(f)| ≤ 0.10, |Z_i(2f0)| ≤ 0.1 R_L, |Z_i(3f0)| ≥ 3 R_L, the mask, the sizing case inside the 6 V gate rating,
   the drive limit and the drain-efficiency floor
   ```
   Cost per gradient: one solution of the 21 ports at each of the 9 frequencies. The system is complex-symmetric and J depends on the port impedances only, so the port solutions are their own adjoints: no further solution, whatever the number of controls; each control adds three sparse assemblies on the elements its motion changes (1.6 s for a tuning length, `fem.shape_gradient`).
8. **05-VER.** Palace re-solve on an independent mesh; openEMS on the KiCad Gerbers.
9. **05-COSIM.** Put the EM S-parameters (0.5–10 GHz) and the input-match EM block into the Xyce HB deck with the open model. Report efficiency, output power, harmonics and stability with the real network, at C_OUT 2.7, 3.84 and 5.0 pF. This is the stage's release result.

## 6. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 05-1 | Drain efficiency at +28.0 dBm in 05-COSIM, 915 MHz, V_PA 8.05–8.68 V, board 25 °C | ≥ 73.8 % (harmonic balance on the datasheet curves: 75.5 %) |
| 05-2 | Output at `RP_05_OUT`, typical curves, V_PA = 8.05 V, board 60 °C, with ≤ 36 mW at `RP_05_IN` | ≥ +28.0 dBm (computed +28.1 dBm) |
| 05-3 | Output and peak I_D at V_PA = 8.68 V, typical curves, board −20 °C, driver at its 40 mA limit (43 mW) | ≤ +29.4 dBm; ≤ 0.5 A (computed +29.3 dBm, 460 mA) |
| 05-4 | Reflection at `RP_05_INTR` against 48.0 Ω, 902–928 MHz, after tuning | ≤ 0.10 |
| 05-5 | \|Z\| at `RP_05_INTR`, 2f / 3f, after tuning | ≤ 0.1 R_L / ≥ 3 R_L |
| 05-6 | Network loss (delivered/available), 915 MHz, roughness 1.2 | ≤ 0.25 dB |
| 05-7 | Harmonics at `RP_05_OUT` in 05-COSIM, nominal values | 2f–6f ≤ −70 dBc; 7f ≤ −55 dBc (the mask of §4.3; open question 6) |
| 05-8 | Peak I_D; peak V_DS; peak V_GS; junction rise above the board | ≤ 450 mA; ≤ 20 V; ≤ 5 V; ≤ 40 K |
| 05-9 | Drive at `RP_05_IN` for +28.0 dBm, typical curves, V_PA 8.28 V | ≤ 28 mW at a 25 °C board (computed 25.7 mW, 14.1 dB); ≤ 34 mW at 60 °C (computed 31.1 mW, 13.3 dB) |
| 05-10 | Stability with the full network, 10 MHz–6 GHz | K > 1 or μ > 1 |
| 05-11 | Input \|S11\| at `RP_05_IN`, 902–928 MHz, at full drive | ≤ −15 dB |
| 05-12 | NGSolve vs Palace | Z at `RP_05_PAD` within 2 %; CH, C2, C3 and C4 branch resonances within 1 % |
| 05-13 | Taylor test | second-order convergence (00 §5.5) |
| 05-14 | Printed loops, 3D model vs `meander_inductor.py` | L within 2 %; Q within 15 %; stray capacitance within 20 % |
| 05-15 | Output network extent, V_PA island to node C | ≤ 12 mm × 12 mm |
| 05-16 | Parts rules | No wound or chip inductor; every inductor one trace on layer 1 over solid ground; no inductors in parallel; every capacitor a value verified active and in stock |
| 05-17 | Couplings L2–L3, LF–T1, LF–L2 from the 3D model | Reported; final tuning lengths inside the §4.6 bounds |
| 05-18 | Tuning range | The §4.6 conditions are restored for C_OUT 2.86–4.17 pF and die inductance 0–0.23 nH with the five lengths alone, and up to 4.98 pF and 0.3 nH with one capacitor change in the same footprint |
| 05-19 | No closed models | Every model file in `src/circuit/models/` is plain text built from datasheet or own measured data |
| 05-20 | Clearance | ≥ 6 mil everywhere; loop traces and gaps ≥ 0.20 mm |

## 7. Bench follow-up (outside the agent's scope; the agent prepares it)

- The 05-CV-1 coupon and one confirmation board: the tuned layout with selectable via positions on the four tuning traces by solder bridge (CH −1.2/+0.2 mm, C2 −0.9/+0.2 mm, C3 −0.2/+0.7 mm, C4 ±0.2 mm), a movable C2 footprint for T1 (−0.1/+0.1 mm), and the C3 alternates of §4.6 (2.2 pF and 2.4 pF). The ranges are the extremes of the §4.6 table with margin.
- **05-MEAS-1, compression sweep on at least five parts:** output power, drain current and drive power against input level at 25 °C and 60 °C, compared with the §4.1 table. This is the only way to learn the part-to-part spread of the gain.
- **05-MEAS-2, harmonics of the first boards against the mask:** 2f to 10f at `RP_05_OUT` on at least five boards before and after the one-time trimming of the tuning traces. This is the measurement the nominal-mask rule waits for; the unit-spread figures of §4.3 are compared with it.
- Bring-up order: gate bias trim (10 mA quiescent) → cold S-parameters at `RP_05_PAD` → pick the lengths (and C3 if needed) from §4.6 → efficiency and output power versus V_PA → drain waveform (high-impedance probe) against 05-HB-1 → harmonics 2f–10f → 10:1 VSWR at all phases → V_PA overshoot at turn-off.

## 8. Deliverables

`src/params/stage05.yaml`, `src/geometry/final_stage.py` (both stages: die footprint, loops, traces, lands, ports), `src/circuit/models/epc2038_open.cir`, `src/circuit/fit_cold_fet.py`, `src/circuit/stage05_hb.cir`, `src/em/stage05/{ngsolve,palace}/…`, `src/tests/test_stage05.py`, KiCad footprint (rotated die) and zones, `docs/stage05/REPORT.md`, refreshed `src/prototypes/results/*`.

## 9. Open questions

1. Can the assembler place a 0.9 mm bumped die at 0.45 mm pitch on this laminate, and is underfill needed?
2. Which corner must the +28.0 dBm hold at? The load was sized for a 3.3 Ω part at 8.05 V with the gate fully on. With the datasheet curves that corner needs ±2.5 to ±2.7 V of gate swing and 82–93 mW of drive at a 60 °C board, which the stage-04 driver cannot deliver on 3.0 V. Parts on the typical curves need 21.7–34.7 mW. Until samples are measured (05-MEAS-1) the requirement is stated for the typical curves, and a part at both datasheet limits is not covered.
3. The part-to-part spread of the transfer curve and of C_OSS is not in the datasheet. C_OSS has a production limit of 2.4 pF at 50 V against 1.6 pF typical; if the whole curve scaled by that ratio, C_OUT would be 5.8 pF, outside the 4.98 pF that §4.6 covers with a capacitor change.
4. Peak drain current is 66–76 % of the 0.5 A rating, which the datasheet gives as both the continuous and the pulsed limit. Is that margin acceptable, or should the EPC2037 be sized as an alternative?
5. Bias feed resistor: 470 Ω costs 2.3 mW of drive; 2.2 kΩ would cost 0.5 mW and raise the battery-to-RF efficiency by 0.2 points, but the gate leakage limit (0.5 mA at 5 V) could then shift the bias by 0.2 V. Decide after measuring the leakage of samples at the operating swing.
6. The mask is −70 dBc for 2f to 6f and −55 dBc for 7f. 2f and 7f are outside the FCC restricted bands; 8f to 10f, partly inside them, are not yet in the program's harmonic list (05-EM-2 adds them). Confirm the mask, or give the limits for 2f and for 7f to 10f.
7. Shield-can lid height over this stage (it lowers the inductance of the loops and affects 4f–7f). Antenna connector type.
