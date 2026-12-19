# Input stage of the final: GRF2013 driver into the EPC2038 gate (study)

Study on branch `worktree-agent-a866399dbf9a98ef2`. The PRDs (04, 05, 06) are not changed. Every number here comes from
`input_stage.py` (`results/input_stage.txt`, `results/input_stage.json`, picture `results/input_stage_layout.png`) or from the
maker documents cited in section 2. Run: `timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python input_stage.py`. It takes 30 s from
cold caches and 9 s warm, and ends with `RESULT: PASS`.

## 1. Answer

**Recommendation: no 50 Ω plane. Match the GRF2013 output straight to the gate with a merged high-pass L-section (structure B).**
The driver's bias feed is a printed shunt loop L_D (3.64 nH) from RF_OUT to the +3.0 V RF island. That island is bypassed by C_BYP
68 pF and C_DEC 100 nF. The feed is also the shunt arm of the match. The series arm is the gate's own −j19.8 Ω, trimmed by the DC
block C_BLK (62 pF) and a 0.55 mm gate trace. The network still presents about 50 Ω to the GRF2013 (|Γ| ≤ 0.10 over 902–928 MHz),
which is the load all of Guerrilla RF's data are measured into.

- **Parts.** B removes the 8.2 pF shunt, the 11–14 mm series trace, one of the two 100 pF DC blocks and the 50 Ω line. It also
  replaces the driver's 33 nH choke, which as a printed part would cover 4.6 × 9.5 mm, with a 3.6 nH loop.
- **Path and loss.** The RF path from the RF_OUT land to the gate bump is 1.8 mm, against 17.2 mm of trace, DC blocks, 50 Ω line
  and series trace for the 50 Ω interface. The match loss (without the 470 Ω feed) is 0.15 dB, against 0.19 dB with a printed
  choke and 0.22 dB with the maker's chip choke. The loss gain is small; the case for B is path length, area and part count. All
  are below the 0.3 dB that the drive figures of PRD 04/05 assume.
- **Footprint.** The GRF2013, its input DC block and VENABLE resistor, L_D with its bypasses, C_BLK, the 470 Ω gate feed and the
  die fit in **7.86 × 4.37 mm** (x −7.22 … 0.64, y −2.95 … 1.42 in the stage-05 coordinates). This is on the −x side of the
  existing output network, with no clearance violation at 6 mil against it.
- **Drive.** The driver must deliver 25.3 mW (+14.02 dBm) at the design point, against 25.7 mW assumed. The margin against the
  GRF2013's 1 dB compression point, estimated for 3.0 V, is +0.46 dB at 25 mA and +0.29 dB at 40 mA (hot, V_PA low): thin, and
  resting on 3.3 V data.

## 2. GRF2013: data and bias

Sources, all opened on 18 December 2026:
- Datasheet, Release A, revision of 18 December 2025:
  https://www.guerrilla-rf.com/includes/prodFiles/2013/GRF2013DS.pdf
  - Page 15 is the land pattern used in the layout: pads 0.40 × 0.20 mm with centres 0.75 mm from the package centre, 0.50 mm
    pitch, paddle 0.60 × 1.10 mm. The release of 06/10/19 (https://static.chipdip.ru/lib/292/DOC029292153.pdf) shows the same
    pattern.
- Product page with the custom tunes and the S-parameter file:
  https://www.guerrilla-rf.com/products/detail/sku/GRF2013
- Tune notes:
  - "GRF2013 3_3V 20mA 100-1000 MHz":
    https://www.guerrilla-rf.com/includes/prodFiles/2013/GRF2013%203_3V%2020mA%20100-1000%20MHz.pdf
  - "GRF2013 700-900 MHz S11 S22 optimized":
    https://www.guerrilla-rf.com/includes/prodFiles/2013/GRF2013%20700-900%20MHz%20S11%20S22%20optimized.pdf
  - "GRF2013 3_3V 100-6000 MHz":
    https://www.guerrilla-rf.com/includes/prodFiles/2013/GRF2013%203_3V%20100-6000%20MHz.pdf
- S-parameters: https://www.guerrilla-rf.com/includes/prodFiles/2013/GRF2013_SPARS.zip. The 3.3 V sets are stored, decimated, in
  `data/grf2013_spars_3v3.json`.

**How the output is biased.** Pin 4 is RF_OUT/VDD. The datasheet says "VDD must be applied through a RF choke to this pin". Both
ports are internally matched to 50 Ω, and RF_IN needs an external DC block. The supply range is 2.7–8 V and I_DDQ is 15–100 mA,
set by VENABLE and its series resistor. Below 0.2 V at VENABLE the part is off. The maker's choke and parts:

| Tune | Choke (RF_OUT to VDD) | DC blocks | VENABLE | Result near 915 MHz |
|---|---|---|---|---|
| Standard, 0.7–3.8 GHz, 5 V / 90 mA | 33 nH Murata MLC 0402 (M10) | 100 pF in and out | M5 from the 5 V curve (500 Ω at 90 mA) | Gain about 20 dB at 700 MHz |
| 700–900 MHz, S11/S22 optimised, 4.8 V / 85 mA | 33 nH | 47 pF in, 6.8 pF out | 500 Ω | 900 MHz: gain 20.4 dB, OP1dB 22.3 dBm |
| **136–941 MHz, 3.3 V / 20 mA** | 180 nH Murata LQG (and 180 nH at the input) | 100 pF | 2 kΩ from VDD | **941 MHz: gain 18.3 dB, OP1dB 14.1 dBm, OIP3 23.8 dBm, NF 1.19 dB; S11 −13.1 dB, S22 −12.1 dB** |
| 100–6000 MHz, 3.3 V / 56 mA | 220 nH, with 650 Ω and 10 pF beside it (parts photo) | 1000 pF | 374 Ω | 1000 MHz: gain 19.4 dB, OP1dB 17.9 dBm |
| 400–1000 MHz, 5 V / 63 mA | parts photo not read | — | — | 900 MHz: gain 20.0 dB, OP1dB 22.2 dBm |

Measured S-parameters at 3.3 V and 915 MHz: S21 is 17.97 / 19.24 / 19.86 / 20.15 dB at 15 / 30 / 50 / 70 mA, and S22 is −10.7 /
−13.3 / −14.8 / −15.6 dB.

**Load line.** Guerrilla RF publishes no optimum load and no load-pull. Every power figure is into 50 Ω. Into 50 Ω, 25.3 mW is a
1.59 V peak swing at 32 mA peak. On 3.0 V the voltage headroom (about 2.5 V above the knee) is not the limit; the current is. A
higher load (about 100 Ω) would need less current for the same power, but no data support it (open question 3). The design
therefore presents 50 Ω.

**At 5 V the compression point does not follow the current.** OP1dB is 22.2–22.5 dBm at 63, 85 and 90 mA alike, so at 5 V it
is set by the voltage swing. The program estimates 3.0 V from this:
- If the 3.3 V / 56 mA point (17.9 dBm) is also voltage-limited, P ∝ (V_DD − V_k)² with V_k = 0.72 V fits both points.
- That gives **16.8 dBm at 3.0 V / 56 mA** (−1.07 dB).
- The 3.3 V / 20 mA point (14.1 dBm: a 1.6 V peak with 2.6 V of headroom) is taken as current-limited and kept.

This is an estimate, not data.

**Can the driver's bias feed be printed? Yes, in B, at no extra cost.**
- **In B** the feed is L_D, a 3.64 nH loop of 0.307 mm trace, 7.9 mm long, with a 2.8 mm side and Q 157. Its field solution
  (`meander_inductor.py`) has a stray capacitance of 0.29 pF. It is a match element, so it replaces parts instead of adding one.
- **For a 50 Ω interface** the feed must be a real choke. PRD 04 as written uses the maker's 0402 multilayer 33 nH, which stage 05's
  printed-inductor rule does not allow beside the final. Guerrilla RF's 33 nH, printed, is a 12-leg serpentine of 0.2 mm trace and
  gap, 4.60 × 9.48 mm (44 mm², more than the whole B footprint), with 116 mm of trace, Q 65 and a 1.83 pF stray capacitance.
- That choke is 81° long at 915 MHz, so it works as a near-quarter-wave line (|Z| 983 Ω, lumped self-resonance about 1.1 GHz). Its
  impedance then rests on its own resonance, which is what the owner rules out for the output network.

**VENABLE.** R_EN runs from `DRV_TRIM` to pin 1. Its value cannot be read from the datasheet for 3.0 V: the selection curves are
for VDD = 5 V only (V_EN 2, 3, 5 V; 47–119 mA). It stays a bench value (04-DAT-1).

## 3. Structure B: how it works and its start point

The gate load comes from `results/final_stage_drive.json` at the design point:
- R_eq = 2(P_RG + P_LS)/(ωq₁)² = 4.80 Ω (R_G) + 3.26 Ω (reflected by the source inductance) = **8.06 Ω**,
- in series with c_in = 8.79 pF (**−j19.8 Ω**),
- and the 470 Ω feed from `VG_FINAL` at the gate node. The feed is inside the network, so its 2.2 mW is counted once.

From 50 Ω to 8.06 Ω, Q = √(50/8.06 − 1) = 2.28.
- The low-pass section (A) needs a series +j(18.4 + 19.8) Ω (6.6 nH) and a shunt C.
- The high-pass section (B) needs a shunt +j21.8 Ω (3.8 nH) at the 50 Ω side and a net series reactance of −18.4 + 19.8 = +1.4 Ω.
  The gate's own capacitance does the work of the series capacitor. What is left is the DC block, whose ESL nearly cancels its
  reactance at 62–68 pF, plus a short gate trace.
- This closed form is the program's start point: L_D 3.8 nH, w 0.30 mm, l_g 0.55 mm, C_BLK 68 pF, C_BYP 39 pF.
- The optimiser then works locally, with exact JAX gradients:
  - L_D is calibrated on its field solution, in 3 + 2 passes.
  - The capacitors are fixed to E24 one at a time (C_BLK 65.3 → 62 pF, C_BYP 68 pF).
  - L_D is held to a 2.8 mm side so that it stays within the depth of the R_BIAS/VG_FINAL column.

## 4. Comparison, at nominal values (`input_stage.txt` sections 1–5)

A0 is A with the maker's 0402 chip choke, modelled as 33 nH, Q 25 and 2.0 GHz self-resonance (typical multilayer figures, not a
chosen part). It needs no printed choke; its match loss is 0.212 / 0.219 / 0.228 dB at 902 / 915 / 928 MHz, with reflection 0.100 /
0.038 / 0.026.

| | B: merged (recommended) | A: 50 Ω interface, choke printed |
|---|---|---|
| Elements between RF_OUT and gate | L_D 3.64 nH printed (shunt, to C_BYP 68 pF ∥ 100 nF), C_BLK 62 pF, 0.55 mm × 0.40 mm gate trace | 33 nH printed choke (to 100 pF ∥ 100 nF), 100 pF, 1 mm of 50 Ω line (2.08 mm wide), 100 pF, shunt 6.8 pF, 13.8 mm × 0.60 mm series trace |
| Reflection at the GRF2013, 902 / 915 / 928 MHz | 0.064 / 0.077 / 0.100 | 0.100 / 0.052 / 0.061 |
| Match loss, without the 470 Ω feed | 0.156 / 0.151 / 0.147 dB | 0.187 / 0.193 / 0.201 dB |
| Loss to the gate resistance, with the feed | 0.646 dB at 915 MHz | 0.687 dB |
| C_ISS at the datasheet maximum (×1.2): loss, \|Γ\| | 0.501 dB, 0.246 | 0.584 dB, 0.148 |
| C_ISS ×0.9 | 0.754 dB, 0.075 | 0.771 dB, 0.160 |
| R_G −30 % / +30 % (assumed: the datasheet gives no spread) | 0.743 dB, 0.077 / 0.581 dB, 0.129 | 0.786 dB, 0.064 / 0.622 dB, 0.111 |
| Driver harmonics at the gate, relative to f0 (equal available power) | 2f −7.0 dB, 3f −9.5 dB | 2f −26.8 dB, 3f −35.9 dB |
| GRF2013 stability with this load, 15–70 mA, 10 MHz–10 GHz (any passive source) | max \|Γ_in\| 0.942 (at 10 MHz): stable | max \|Γ_in\| 0.966 (at 10 MHz): stable |
| RF path, RF_OUT land to gate bump | 1.8 mm | 17.2 mm (A and A0) |
| Area | 7.86 × 4.37 mm with the GRF2013 and the die | the choke alone 4.60 × 9.48 mm (A0: one 0402), plus a 13.8 mm trace |

B is the better choice on path length, area and part count; the loss gain is small (0.04–0.07 dB). Its bandwidth is slightly better
than A's: its series arm is nearly zero reactance, so it adds little slope. What A keeps (information only; rule 4):
1. **Tolerance to C_ISS.** At the datasheet maximum, B as designed lets the driver see |Γ| 0.25 (A: 0.15). C_BLK is B's bench trim:
   a larger gate capacitance makes the series arm less capacitive, and a smaller block restores it.

   | C_BLK with C_ISS ×1.2, all else as designed | 27 pF | 30 pF | 33 pF | 39 pF | 62 pF (as designed) |
   |---|---|---|---|---|---|
   | \|Γ\| at 902 / 915 / 928 MHz | 0.042 / 0.047 / 0.072 | 0.060 / 0.081 / 0.108 | 0.085 / 0.110 / 0.138 | 0.130 / 0.155 / 0.182 | 0.246 at 915 MHz |

2. **Harmonic rejection.** B is a high-pass section and passes the driver's 2f and 3f to the gate about 20–26 dB more strongly than A.
   The GRF2013's harmonic levels at 3 V in compression are not published.
3. **The 50 Ω test plane** (open question 4).

## 5. Layout (`results/input_stage_layout.png`)

The die is at the origin of `output_network_printed.py` and the gate bump at (−0.318, 0). The RF row runs along y = 0 toward −x.

| Item | Place [mm] |
|---|---|
| Gate trace, 0.40 mm | C_BLK land to the gate bump; the C_BLK body ends at x = −0.867, 0.23 mm from the die body (≥ 0.20 required) |
| C_BLK 62 pF 0402 | body x −1.87 … −0.87, on the axis |
| R_BIAS 470 Ω 0402 | vertical at x = −1.115, body y −1.75 … −0.75; 0.165 mm clear of the −y source pad. VG_FINAL leaves downward |
| L_D | centre line leaves the RF_OUT trace at x −2.22, 6 mil before the C_BLK land: down to y −2.80, left to x −5.02, up to y −0.90, then 0.45 mm to the +3.0 V RF island (x −6.07 … −5.42, y −1.55 … −0.70) |
| U8 GRF2013, DFN-6 1.5 × 1.5 | centre (−3.17, 0.50); RF_IN and RF_OUT lands on y = 0; paddle with 3 vias; pins 2, 5, 6 tied to the paddle; RF_OUT land 1.90 mm from the gate bump |
| C_IN 100 pF 0402 | RF_IN to the SAW, on the axis, body x −5.52 … −4.52 |
| R_EN 0402 | left of pin 1, above C_IN (body x −5.32 … −4.32, y 0.87 … 1.37), to DRV_TRIM |
| C_BYP 68 pF and C_DEC 100 nF, 0402 | vertical under the +3.0 V RF island (bodies x −6.02 … −5.52 and −6.92 … −6.42, y −2.30 … −1.30), on one ground land with 3 vias |

**Outline of the input stage: 7.86 × 4.37 mm, x −7.22 … 0.64, y −2.95 … 1.42.** The feeds that leave it (SAW, +3.0 V RF,
VG_FINAL) are not counted. With the stage-05 output network the stage is 19.57 × 11.74 mm (x −7.22 … 12.35, y −4.51 … 7.23); the
height is set by the output network.

The clearance check runs at 0.1524 mm over 28 new shapes, the segments of L_D, and the 28 shapes of the stage-05 network as drawn
by `output_network_printed.drawn()`, with no violation. Every capacitor and resistor body is ≥ 0.20 mm from the die body. The +y
side (V_PA feed at y 2.0–2.3) is not used.

## 6. Drive margin and efficiency (`input_stage.txt` section 7)

The driver output that gives +28.0 dBm at the antenna is computed from the gate power (P_RG + P_LS) of `final_stage_drive.json`
for each case, divided by the network's efficiency:

| Case (typical part) | Gate needs | B: driver output | A | PRD (0.3 dB assumed) | Quiescent current at which the 3.0 V OP1dB estimate reaches it |
|---|---|---|---|---|---|
| Design point, 8.28 V, 25 °C | 21.8 mW | **25.3 mW, +14.02 dBm** | 25.5 mW | 25.7 mW | 19.0 mA |
| Board 60 °C, 8.28 V | 26.1 mW | 30.6 mW, +14.85 dBm | 30.8 mW | 31.1 mW | 29.9 mA |
| Board 60 °C, 8.05 V | 29.0 mW | 34.0 mW, +15.32 dBm | 34.3 mW | 34.7 mW | 36.1 mA |

**Margin.** The driver's OP1dB at 3.0 V is the estimate of section 2: 14.1 dBm at 20 mA and 16.8 dBm at 56 mA, linear in current
between them. That gives 14.5 dBm at 25 mA and 15.6 dBm at 40 mA. B's margin is **+0.46 dB at 25 mA (design point)** and **+0.29 dB
at 40 mA (hot, V_PA low)**. Both are thin.
- OP1dB is not saturation, and the constant-envelope signal allows compression.
- Against that, the supply current under compression is not published, and the 3.0 V values are an estimate from 3.3 V and 5 V
  tunes at 941 and 1000 MHz.

**Efficiency.** The `efficiency_budget.py` model is used unchanged (driver 34 % assumed, buck 90 %):
- **Design point.** B's driver DC power is 74.7 mW, against 76.1 mW with the 0.3 dB assumption. Battery-to-RF is 50.15 / 50.94 /
  51.41 % at a 3.0 / 3.7 / 4.2 V cell, against 50.08 / 50.88 / 51.35 %: +0.06 points.
- **Hot cases.** 90.4 mW instead of 92.0 mW, and 100.7 mW instead of 102.5 mW: +0.07–0.08 points.

## 7. Part list of the input stage (structure B)

| Ref | Value / part | Function |
|---|---|---|
| U8 | Guerrilla RF GRF2013, DFN-6 1.5 × 1.5 mm | Driver (stage 04) |
| Q5 | EPC EPC2038, bumped die 0.9 × 0.9 mm at 45° | Final (stage 05) |
| L_D | Printed on layer 1, 3.64 nH, 0.307 mm trace, 7.9 mm, square side 2.8 mm (Q 157) | Driver bias feed and shunt arm of the match |
| C_BLK | 62 pF C0G 0402 (E24) | DC block, driver output to gate, and series trim |
| C_BYP | 68 pF C0G 0402 (E24) | RF ground of the cold end of L_D |
| C_DEC | 100 nF X7R 0402 | Low-frequency decoupling of +3.0 V RF at the island |
| R_BIAS | 470 Ω 0402 | Gate bias feed from VG_FINAL (as in PRD 05 §4.1) |
| C_IN | 100 pF C0G 0402 | DC block at RF_IN (maker's value) |
| R_EN | 0402, value open (04-DAT-1) | VENABLE series resistor from DRV_TRIM |

The VG_FINAL bus decoupling (100 pF + 10 nF) stays at the bus as in PRD 05.

62 pF and 68 pF are not among the parts verified in `00_system/BOM_verified.md`; 47 pF (the CB part, GJM1555C1H470FB01D) is. The
program also re-optimised B with C_BLK and C_BYP both at 47 pF. It meets the conditions with |Γ| 0.051 / 0.071 / 0.100, a match loss
of 0.169 dB and L_D 3.86 nH, w 0.259 mm. That point comes from the line model only, not a field solution or a drawing. Which value
is used is the owner's choice after the live stock check. Not used in B: the 8.2 pF shunt, the printed series
inductor, the second 100 pF block, the 50 Ω line and the 33 nH choke. No part's stock was checked here; that is the owner's
live-browser check.

## 8. Open questions and what is not verified

1. **No GRF2013 data at 3.0 V.**
   - All gain, OP1dB and S-parameter data are at 3.3 V or higher.
   - The 3.0 V compression points behind the margins (+0.46 / +0.29 dB) are an estimate from the 3.3 V and 5 V tunes (941, 900 and
     1000 MHz).
   - Current under compression and saturated power are not published.
   - The 34 % driver efficiency is still an assumption (04-DAT-1, 04-MEAS-1).
   - The parts photo of the 400–1000 MHz tune was not read.
   - The Mouser copies of the tune notes could not be reached; the maker's own files were used.
2. **Low-frequency stability.**
   - The measured μ of the part alone falls to 0.45 at 10 MHz.
   - With B (and A) as the load, |Γ_in| stays below 1 down to 10 MHz but reaches 0.94. The 100 nF makes the low-frequency load a
     short through L_D.
   - Below 10 MHz there are no data, and the S2P's own bias network is not documented ("de-embedded by port extension").
   - A few ohms in series between C_BYP and C_DEC would damp this at no RF cost. That resistor is not in the design and needs a
     check against the bench.
3. **Load line.** A load of about 100 Ω could cut the driver current for the same power. There is no load-pull or nonlinear model to
   support it, so 50 Ω is kept.
4. **The 50 Ω test plane disappears.** Criterion 04-1 ("into 50 Ω") and 04-MEAS-1 measure the driver into 50 Ω. In B, node D carries
   L_D, so lifting C_BLK does not give 50 Ω. Options:
   - a separate driver coupon with the same land pattern and a 50 Ω output;
   - or redefine 04-1 as the gate swing at a given DRV_TRIM.

   Either way PRD 04 and 05 would change, which is outside this branch.
5. **C_ISS spread** (|Γ| 0.25 at 8.4 pF) and **driver harmonics** at the gate (2f −7 dB relative) are not constraints (rule 4).
   Samples settle both: 05-CV-1 for the gate capacitance, and the GRF2013's 2f/3f in compression at 3 V.
6. **Models not verified by a field solution of the input stage.**
   - Part parasitics are estimates: 0402 ESL 0.45 nH and via pair 0.28 nH, as in the output network program. The cold end of L_D
     relies on them; C_BYP 68 pF + 0.73 nH is +1.6 Ω at 915 MHz.
   - There is no gate-bump inductance in the gate model.
   - There is no coupling between L_D and the GRF2013 paddle or the stage-05 network.
   - The 3D FEM of this layout was not run in this study (the main session holds the field solver).
7. **EPC2038 bump order.** Pad 1 is gate, pad 3 drain, pads 2 and 4 source (EPC datasheet,
   https://epc-co.com/epc/Portals/0/epc/documents/datasheets/EPC2038_datasheet.pdf). The 45° placement and the gate bump at
   (−0.318, 0) follow the stage-05 program. The bump height is still open (05-DAT-1).
8. **Not changed on purpose:** the PRDs, `README.md`, `run_all.sh` and `efficiency_budget.py`. This study stays in the branch.
