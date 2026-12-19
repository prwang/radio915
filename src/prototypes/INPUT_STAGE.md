# Input network of the final: GRF2013 driver into the EPC2038 gate

Design of the network between the stage-04 driver and the stage-05 gate (PRD 04, PRD 05 §4.1). Every number here comes from
`input_stage.py` (`results/input_stage.txt`, `results/input_stage.json`, picture `results/input_stage_layout.png`) or from the
maker documents cited in section 2. Run: `timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python input_stage.py`. The run takes about 14 s
and ends with `RESULT: PASS`.

## 1. The design

**No 50 Ω plane: the GRF2013 output is matched straight to the gate with a merged high-pass L-section (structure B).**
The driver's bias feed is a printed shunt loop L_D (3.70 nH) from RF_OUT to the +3.3 V RF island. That island is bypassed by C_BYP
68 pF and C_DEC 100 nF. The feed is also the shunt arm of the match. The series arm is the gate's own −j19.6 Ω, trimmed by the DC
block C_BLK (56 pF) and a 0.549 mm gate trace. The network presents |Γ| ≤ 0.100 against 50 Ω to the GRF2013 over 902–928 MHz,
the load all of Guerrilla RF's data are measured into; this is a condition, because there is no load-pull data.

- **Parts.** Against a 50 Ω interface (structure A), B has no shunt capacitor at the gate, no series trace, one DC block instead of two,
  no 50 Ω line, and a 3.7 nH loop instead of the driver's 33 nH choke, which as a printed part would cover 4.6 × 9.5 mm.
- **Path and loss.** The RF path from the RF_OUT land to the gate bump is 1.9 mm, against 17.2 mm of trace, DC blocks, 50 Ω line
  and series trace for the 50 Ω interface. The match loss (without the 470 Ω feed) is 0.142–0.151 dB, against 0.189–0.203 dB with a
  printed choke and 0.215–0.232 dB with the maker's chip choke; it is reported, not judged, against the 0.3 dB that the drive figures of
  `drain_hb.py` assume. The case for B is path length, area and part count.
- **Footprint.** The input network and the stage-05 output network together measure **14.65 × 10.73 mm** (x −4.51 … 10.14, y −4.17 …
  6.56 in the stage-05 coordinates), inside the owner's 15 × 15 mm. No violation of the layout rules (6 mil clearance, slots and slivers, part bodies) over both stages (section 5).
- **Drive.** At the design point the driver must deliver 23.8 mW (+13.76 dBm) through B for +28.0 dBm at the antenna (typical part,
  8.64 V, 25 °C; `final_stage_drive.json`). The margin against the GRF2013's OP1dB at 3.3 V is **+0.77 dB at 24.1 mA** (the design's
  driver current, OP1dB 14.53 dBm) and **+1.38 dB at 40 mA** with the board at 60 °C and V_PA at 8.54 V (OP1dB 16.21 dBm).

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

**Driver model on 3.3 V** (`efficiency_budget.py`): OP1dB interpolated linearly in dBm against the quiescent current between the measured
14.1 dBm at 20 mA (941 MHz) and 17.9 dBm at 56 mA (1000 MHz); this is an interpolation, not data. At 5 V the compression point does not
follow the current (22.2–22.5 dBm at 63, 85 and 90 mA), so at 5 V it is set by the voltage swing; at 3.3 V the two measured points differ
by 3.8 dB over 20–56 mA.

**Load line.** Guerrilla RF publishes no optimum load and no load-pull. Every power figure is into 50 Ω, so the design presents 50 Ω
(|Γ| ≤ 0.10). A higher load (about 100 Ω) would need less current for the same power, but no data support it (open question 3).

**The driver's bias feed is printed, at no extra cost.**
- L_D is a 3.70 nH C-shaped loop of 0.400 mm trace, 8.64 mm long from the C_BLK land (bars 2.044 and 1.682 mm, 4.11 mm high),
  R 0.118 Ω smooth (Q 180). Its field solution (`meander_inductor.py`) has a stray capacitance of 0.352 pF. It is a match element, so it
  replaces parts instead of adding one.
- A 50 Ω interface would need a real choke. Guerrilla RF's 33 nH, printed, is a 12-leg serpentine of 0.2 mm trace and gap, 4.60 × 9.48 mm,
  with 116 mm of trace, Q 65 and a 1.83 pF stray capacitance. It is 81° long at 915 MHz (Z 134 Ω, |Z| 983 Ω into it, lumped
  self-resonance about 1.12 GHz): its impedance would rest on its own resonance, which the owner rules out for the output network.
  The maker's 0402 multilayer choke is a chip inductor, which the printed-inductor rule of stage 05 does not allow beside the final.

**VENABLE.** R_EN runs from `DRV_TRIM` to pin 1. Its value for 3.3 V cannot be read from the datasheet: the selection curves are for
VDD = 5 V only (V_EN 2, 3, 5 V; 47–119 mA). It is task 04-DAT-1.

## 3. Structure B: how it works

The gate load comes from `results/final_stage_drive.json` at the design point:
- R_eq = 2(P_RG + P_LS)/(ωq₁)² = 4.80 Ω (R_G) + 3.06 Ω (reflected by the source inductance) = **7.86 Ω**,
- in series with 8.86 pF (**−j19.6 Ω**), at a gate swing of ±1.42 V,
- and the 470 Ω feed from `VG_FINAL` at the gate node. The feed is inside the network, so its loss is counted once.

The high-pass L-section from 50 Ω to R_eq needs a shunt inductance at the 50 Ω side (L_D) and a series capacitive reactance at the gate
side. The gate's own capacitance does that work; what is left is the DC block, whose ESL nearly cancels its reactance at 56–68 pF, plus a
short gate trace.

The optimiser works locally, from the start point written in `input_stage.py`, with exact JAX gradients:
- L_D is calibrated on its field solution, in 3 + 1 passes (kL/kR/kC 0.784/0.908/1.000). The last pass keeps L_D (inductance, width,
  bars) as drawn and solved, so that the drawing is what the model evaluates.
- The capacitors are fixed to E24 one at a time (C_BLK 53.7 → 56 pF, C_BYP 68 pF).
- The placement is part of the same optimisation: the GRF2013 position, the bars of L_D (its height follows from its length), the offsets
  of C_IN and R_EN. The gaps between parts that can approach each other and the outline of both stages (≤ 14.9 × 14.9 mm) are conditions;
  0.002 dB per mm of outline width + height in the objective packs the free placement.

## 4. Comparison, at nominal values (`input_stage.txt` sections 1–5)

A0 is A with the maker's 0402 chip choke, modelled as 33 nH, Q 25 and 2.0 GHz self-resonance (typical multilayer figures, not a
chosen part): match loss 0.215 / 0.223 / 0.232 dB at 902 / 915 / 928 MHz, reflection 0.100 / 0.039 / 0.030.

| | B: merged (the design) | A: 50 Ω interface, choke printed |
|---|---|---|
| Elements between RF_OUT and gate | L_D 3.70 nH printed (shunt, to C_BYP 68 pF ∥ 100 nF), C_BLK 56 pF, 0.549 mm × 0.40 mm gate trace | 33 nH printed choke, DC block, 1 mm of 50 Ω line (2.08 mm wide), DC block, shunt 6.8 pF, 13.75 mm × 0.60 mm series trace |
| Reflection at the GRF2013, 902 / 915 / 928 MHz | 0.046 / 0.070 / 0.100 | 0.100 / 0.045 / 0.051 |
| Match loss, without the 470 Ω feed | 0.151 / 0.146 / 0.142 dB | 0.189 / 0.196 / 0.203 dB |
| Loss to the gate resistance, with the feed, 915 MHz | 0.642 dB | 0.691 dB |
| C_ISS at the datasheet maximum (×1.2): loss, \|Γ\| | 0.499 dB, 0.246 | 0.588 dB, 0.146 |
| C_ISS ×0.9 | 0.749 dB, 0.056 | 0.776 dB, 0.159 |
| R_G −30 % / +30 % (assumed: the datasheet gives no spread) | 0.743 dB, 0.099 / 0.575 dB, 0.111 | 0.795 dB, 0.075 / 0.624 dB, 0.102 |
| Driver harmonics at the gate, relative to f0 (equal available power) | 2f −7.1 dB, 3f −9.7 dB | 2f −26.9 dB, 3f −36.0 dB |
| GRF2013 stability with this load, 15–70 mA, 10 MHz–10 GHz (any passive source) | max \|Γ_in\| 0.943 (at 10 MHz): stable | max \|Γ_in\| 0.966 (at 10 MHz): stable |
| RF path, RF_OUT land to gate bump | 1.9 mm | 17.2 mm (A and A0) |

B is the design on path length, area and part count; the loss difference is small (0.04–0.06 dB). Reported, not conditions (rule 4):
1. **Tolerance to C_ISS.** At the datasheet maximum, B lets the driver see |Γ| 0.25 (A: 0.15). C_BLK is B's bench trim: a larger gate
   capacitance makes the series arm less capacitive, and a smaller block restores it.

   | C_BLK with C_ISS ×1.2, all else as designed | 27 pF | 30 pF | 33 pF | 39 pF | 56 pF (as designed) |
   |---|---|---|---|---|---|
   | \|Γ\| at 902 / 915 / 928 MHz | 0.028 / 0.058 / 0.091 | 0.065 / 0.095 / 0.127 | 0.095 / 0.126 / 0.156 | 0.143 / 0.172 / 0.200 | 0.220 / 0.246 / 0.271 |

2. **Harmonic rejection.** B is a high-pass section and passes the driver's 2f and 3f to the gate about 20–26 dB more strongly than A.
   The GRF2013's harmonic levels in compression are not published.

## 5. Layout (`results/input_stage_layout.png`)

The die is at the origin of `output_network_printed.py` and the gate bump at (−0.318, 0). The picture shows both stages complete, their
common outline and the 15 × 15 mm box. Arrangement: C_BLK and R_BIAS at the gate on the RF axis; the GRF2013 turned by 90° below the
axis, its RF_OUT land feeding node D from below, the SAW arriving from below; L_D above the axis as a C (left along the axis, up, right)
with its cold end and bypasses at the top. Stage 05's V_PA feed rises beside its LF loop to the top (`output_network_printed.vpa_feed`),
which frees the space above the axis on −x.

| Item | Place [mm] |
|---|---|
| U8 GRF2013, DFN-6 1.5 × 1.5 | turned 90°, centre (−2.270, −1.564); RF_OUT land top edge 0.314 mm below the C_BLK land; pins 2, 5, 6 tied to the paddle by ties as wide as the pins (0.20 mm) |
| C_IN 100 pF 0402 | under RF_IN, centre x −1.870, top y −2.764; the SAW line leaves downward |
| R_EN 0402 | under VENABLE, centre x −2.770, top y −2.674, to DRV_TRIM |
| L_D | from x −2.270 on the axis: left to x −4.314, up to y 4.108, right to x −2.632, lead up to the +3.3 V RF island (x −3.082 … −2.432, y 4.462 … 5.208); the island and the +3.3 V RF feed start 0.154 mm (`MIN_D`) above the top bar, which they do not join |
| C_BYP 68 pF and C_DEC 100 nF, 0402 | above the island, on one ground land whose top is at y 6.558 |
| Gate trace, 0.40 mm | C_BLK land to the gate bump, 0.549 mm |

**Outline.** The input network alone (GRF2013, C_IN, R_EN, L_D, bypasses, C_BLK, R_BIAS, gate trace and die, without the SAW, +3.3 V RF
and VG_FINAL feeds, which leave it) is 5.15 × 10.73 mm, x −4.51 … 0.64, y −4.17 … 6.56. **Both stages together: 14.65 × 10.73 mm,
x −4.51 … 10.14, y −4.17 … 6.56**, with stage 05 counted as `output_network_printed.stage_box` counts it. The placement reads stage 05 as
drawn at every run (its outline and the V_PA riser), so it follows the stage-05 design.

The layout check (`clearances`) runs at 0.1524 mm over 30 new shapes, the segments of L_D, and the 28 shapes of the stage-05 network as drawn by
`output_network_printed.drawn()`: 0.1524 mm between nets that may not touch, and the rules that hold whatever the nets
(`output_network_printed.process_rules`, on the copper of both stages): no copper slot or notch and no neck or sliver narrower than 0.1524 mm
(closing and opening by 0.0762 mm with mitred corners add or remove no piece above 0.001 mm²), part bodies at least 0.20 mm apart. No violation. `ports_b()` gives the port sheets of the field model of both stages (RF_OUT, gate,
C_BLK, C_BYP, C_DEC, R_BIAS, R_EN, C_IN) and 6 ground vias.

## 6. Drive margin and efficiency (`input_stage.txt` section 7)

The driver output that gives +28.0 dBm at the antenna is computed from the gate power (P_RG + P_LS) of `final_stage_drive.json`
for each case, divided by the network's efficiency:

| Case (typical part) | Gate needs | B: driver output | A | `drain_hb.py` (0.3 dB assumed) | Quiescent current at which OP1dB reaches B's output |
|---|---|---|---|---|---|
| Design point, 8.64 V, 25 °C | 20.5 mW | **23.8 mW, +13.76 dBm** | 24.1 mW | 24.3 mW | 16.8 mA |
| Board 60 °C, 8.64 V | 24.6 mW | 28.8 mW, +14.59 dBm | 29.1 mW | 29.4 mW | 24.6 mA |
| Board 60 °C, 8.54 V | 26.0 mW | 30.4 mW, +14.83 dBm | 30.7 mW | 31.0 mW | 26.9 mA |

**Margin** of B against OP1dB: **+0.77 dB at 24.1 mA** (design point; OP1dB 14.53 dBm) and **+1.38 dB at 40 mA** (board 60 °C,
V_PA 8.54 V; OP1dB 16.21 dBm, the firmware's temperature term). OP1dB is the 1 dB compression point, not saturation, and the
constant-envelope signal allows compression; the supply current under compression is not published.

**Efficiency** (`results/efficiency_budget.txt`, driver at 24.1 mA from +3.3 V RF, LO +6 dBm): battery-to-RF 50.6 / 51.3 / 51.8 % at a 3.0 / 3.7 / 4.2 V
cell at the design point, 50.2 / 50.9 / 51.4 % with the board at 60 °C and 50.6 / 51.3 / 51.7 % at 60 °C and 8.54 V (V_PA converter in power save). The driver's DC
power is set by its quiescent current, not by the drive, so B, A and the 0.3 dB assumption give the same figures. At 24.1 mA the driver's
compressed gain falls short of what it needs from the −5.60 dBm SAW output (PRD 04, task 04-SIM-2); its current and the LO level, and with them these figures
and the hot cases (task 06-SIM-5), follow from that task.

## 7. Part list of the input network (structure B)

| Ref | Value / part | Function |
|---|---|---|
| U8 | Guerrilla RF GRF2013, DFN-6 1.5 × 1.5 mm | Driver (stage 04) |
| Q5 | EPC EPC2038, bumped die 0.9 × 0.9 mm at 45° | Final (stage 05) |
| L_D | Printed on layer 1, 3.70 nH, 0.400 mm trace, 8.64 mm, C-shaped (Q 180) | Driver bias feed and shunt arm of the match |
| C_BLK | 56 pF C0G 0402 (E24) | DC block, driver output to gate, and series trim |
| C_BYP | 68 pF C0G 0402 (E24) | RF ground of the cold end of L_D |
| C_DEC | 100 nF X7R 0402 | Low-frequency decoupling of +3.3 V RF at the island |
| R_BIAS | 470 Ω 0402 | Gate bias feed from VG_FINAL (PRD 05 §4.1) |
| C_IN | 100 pF C0G 0402 | DC block at RF_IN (maker's value) |
| R_EN | 0402, value open (04-DAT-1) | VENABLE series resistor from DRV_TRIM |

The VG_FINAL bus decoupling (100 pF + 10 nF) sits at the bus (PRD 05 §4.1). C_BLK 56 pF and C_BYP 68 pF have no live stock check yet
(`00_system/BOM_verified.md`, open stock checks).

## 8. Open questions and what is not verified

1. **GRF2013 data.**
   - The OP1dB between 20 and 56 mA is an interpolation between two tune notes at 941 and 1000 MHz.
   - Current under compression and saturated power are not published (04-MEAS-1).
   - The parts photo of the 400–1000 MHz tune was not read.
2. **Low-frequency stability.**
   - The measured μ of the part alone falls to 0.45 at 10 MHz.
   - With B as the load, |Γ_in| stays below 1 down to 10 MHz but reaches 0.94. The 100 nF makes the low-frequency load a short through L_D.
   - Below 10 MHz there are no data, and the S2P's own bias network is not documented ("de-embedded by port extension").
   - A few ohms in series between C_BYP and C_DEC would damp this at no RF cost. That resistor is not in the design and needs a
     check against the bench.
3. **Load line.** A load of about 100 Ω could cut the driver current for the same power. There is no load-pull or nonlinear model to
   support it, so 50 Ω is kept.
4. **No 50 Ω test plane on the board.** Node D carries L_D, so lifting C_BLK does not give 50 Ω. The driver's 50 Ω figures (04-1, 04-2)
   are measured on a separate driver coupon with the same land pattern and a 50 Ω output (04-MEAS-1); on the board the gate swing is
   measured against `DRV_TRIM`.
5. **C_ISS spread** (|Γ| 0.25 at 8.4 pF) and **driver harmonics** at the gate (2f −7 dB relative) are not constraints (rule 4).
   Samples settle both: 05-CV-1 for the gate capacitance, and the GRF2013's 2f/3f in compression.
6. **Models not verified by a field solution.**
   - Part parasitics are estimates: 0402 ESL 0.45 nH and via pair 0.28 nH, as in the output network program. The cold end of L_D
     relies on them.
   - There is no gate-bump inductance in the gate model.
   - There is no coupling between L_D and the GRF2013 paddle or the stage-05 network.
   - The full-wave model of both stages is built (`src/geometry/final_stage.py`, `src/em/stage05/ngsolve/field.py`); its solution at the
     current layout is open (PRD 05, 05-EM-2). The field trim of the input network (`data/input_stage_field_trim.json`) is zero.
7. **EPC2038 bump order.** Pad 1 is gate, pad 3 drain, pads 2 and 4 source (EPC datasheet,
   https://epc-co.com/epc/Portals/0/epc/documents/datasheets/EPC2038_datasheet.pdf). The 45° placement and the gate bump at
   (−0.318, 0) follow the stage-05 program. The bump height is still open (05-DAT-1).
