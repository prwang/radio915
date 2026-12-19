# TX915 front end: KiCad layout (all stages except the PA)

One board, all parts on the top side, signal copper on L1 only, L2 a solid ground plane.
KiCad 10.0.9. The project is generated: `design.py` (parts, pins and nets, named as in the PRDs) and `placement.py` are
the sources; `build.sh` makes the schematic, the board and the checks from them.

**Status: open connections inside every stage: 0. Open connections between stages: 11** (listed below; two of them wait for the PA block). DRC has no
errors (dangling tracks and vias are errors and there are none), schematic parity 0 issues, ERC 0 errors.

## Files

| File | What |
|---|---|
| `design.py` | parts, values, part numbers, pins and nets (170 parts incl. the PA block, 96 nets) |
| `placement.py` | position and rotation of every part, with the floor plan in its docstring; frozen: a courtyard overlap stops the build and prints the legal positions |
| `gen_footprints.py` | project footprint library `tx915.pretty` (sources below) |
| `gen_schematic.py` | `tx915.kicad_sym`, `tx915_frontend.kicad_sch` (one A0 sheet; every pin on a stub with a global label), `.kicad_pro` (rules, severities, net classes), library tables |
| `gen_board.py`, `routing.py`, `astar.c` | board: outline, footprints, drawn copper (50 ohm lines, +3.3 V RF trunk and branch, MCU fan-out and power, the short links where lines interlock), ground vias, L1 router, pours, fences |
| `report.py` | the figures of this file: area, stages, vias, L2, crossings, converter distances, open connections by stage |
| `render.py` | pictures with kicad-cli |
| `pictures/` | `top_copper_silk.png` (L1, silk, fab), `l2_ground.png`, `render_3d_top.png` (no 3D models installed: bare board) |

Build: `./build.sh` (about 3 minutes). It needs `~/opt/ngsolve-venv` for the footprints only.

## Board

- Outline 90.0 x 53.0 mm = **4770 mm²**, the floor plan of the first layout (kept; the owner ruled out a re-floorplan).
  Part of it is empty (the strip under the RF line, the corner under the PLL: about 900 mm²).
- Stack-up as PRD 00: L1, 0.762 mm laminate (Dk 2.65), L2 ground; 0.832 mm thick.
- Rules: 0.1524 mm (6 mil) minimum track and clearance; via 0.3 mm drill, 0.6 mm pad (PRD 00 §2); copper to edge 0.3 mm.
  Net classes: Default 0.2 mm, PWR 0.4 mm, RF 2.08 mm. Router widths per net in `routing.py` (V_CELL 0.8, V_PA 0.5,
  switch nodes 0.6, rails 0.3 to 0.5, 0.2 at the MCU and PLL pins).
- Drawn RF copper: 2.08 mm (50 ohm) on RF_MIX, SAW_OUT and ANT and on the LO run from L204 to the LO line;
  1.2 mm between C218 and RJ1; 0.76 mm into the mixer's LO pin and out of its RF pin; 0.6 mm at the SAW pads;
  RF_FB (PLL tap) 0.3 mm.
- Antenna connector: **U.FL** (Hirose U.FL-R-SMT-1(10)), J1 at the right edge after the PA block.

### Area per stage (bounding box of the courtyards / sum of the courtyards)

| Stage | Parts | Box (x0, y0)-(x1, y1) mm | Box mm² | Courtyards mm² |
|---|---|---|---|---|
| 01 reference + PLL | 26 | (17.8, 19.9)-(35.2, 38.2) | 318 | 109 |
| 02 VCO + buffer (can 26.8 x 15 mm, LO line parts) | 45 | (10.9, 5.9)-(41.7, 29.6) | 730 | 140 |
| 03 IF modulator | 8 | (38.3, 29.8)-(60.0, 38.6) | 190 | 103 |
| 04 SAWs | 2 | (50.6, 37.9)-(57.4, 40.3) | 16 | 12 |
| 05 PA block (keep-out) + J1 | 2 | 15 x 15 mm block | **225** | 247 |
| 06 power + bias, power region only (x > 44 mm) | 72 | (58.2, 0.6)-(89.3, 35.7) | 1094 | 428 (all of 06) |
| 07 MCU + J5 pads | 12 | (43.8, 1.1)-(59.4, 22.7) | 336 | 155 |

Stage 06 also has the LDOs placed at their loads (U3 in the VCO can, U4 at the PLL, U5 at the MCU).

## Floor plan and signal flow

The 50 ohm chain is one line: VCO in its can (top left) -> LO line down (C218 DC block, R213 PLL tap, RJ1) to the
mixer's LO pin -> RF_MIX right -> FL1 -> FL2 -> PA block (RF in at the middle of its left edge) -> 50 ohm out at its
right edge -> J1. On one copper layer this line, with the PA block and J1 at the edge, cuts the board in two:

- left of the LO line / below the can: PLL U1 with loop filter, TCXO Y1, PLL LDO U4;
- right of it / above the RF line: MCU U6 (J5 pads at the top edge), IF modulator U10 beside the mixer, power region
  (cell pads J3, VRM U9, +3.3 V buck-boost U2, VP LDO U7, V_PA filter, current sense U14, dividers) and the PA bias (U12, U13, U15)
  at the PA block's left edge, where the DC pads are: V_PA top-left; +3.3 V RF, VG_FINAL, DRV_TRIM_G on the left edge
  above the RF input.

A net crosses the LO line only between the pads of a part in the line (C218 1206, RJ1 0805) or under the mixer body:
the 3.3 mm between its pad rows is reserved for the PLL lines, REF_MCU and the IF, and +3.3 V RF uses it now (the
mixer drawing has not been checked for copper under the body). The +3.3 V RF trunk is drawn along the top edge,
round the VCO can. Both TPS63070 converters are more than 20 mm from the can and the PLL (`report.py`: U2 24.1 mm from the can and
29.4 mm from the PLL parts, U9 35.5 / 41.1 mm).
The tank loop L1 has a 3 mm keep-out and no pour; the VCO can is drawn (silk, fab) with a via fence. The tank is 30 mm
and the loop filter about 12 mm from the MCU; STREAM leaves the MCU on the side away from both. REF_MCU (26 MHz), once
routed, runs about 50 mm from the TCXO past the PLL, under the mixer and up to the MCU.

## Power tree

- Rails: +3V3_RF from **U2, a TI TPS63070RNMR** in power-save mode (PS/SYNC to V_CELL through R621, 100 kohm; EN to
  V_CELL), with L603 1.5 µH (XFL4020 class), C616/C617 10 µF + C628 100 nF in, C630-C633 4 x 22 µF out, C629 VAUX,
  divider R615/R620 = 316k/100k 1 % (Panasonic ERJ-2RKF3163X / ERJ-2RKF1003X, PRD 06; 0.8 V x 4.16 = 3.328 V), then
  the post-filter L604/C618. +3V3_RF feeds the LDOs U3, U4, U5 (2.8 V), the LO stage and the driver (PA1 pad 4).
- VRM U9 (TPS63070RNMR): divider R601/R602 = 100k/10.2k 0.1 % thin film 0603 (Vishay TNPW0603100KBEEA /
  TNPW060310K2BEEA), 8.643 V; trim R603 620 kohm; PS/SYNC to ground (forced PWM). The 0402 Panasonic ERA-2AEB parts of
  the same values are not in authorised stock (`00_system/BOM_verified.md`).
- U2 follows U9's arrangement (IC, inductor to the right, input capacitors above, output row below, divider under the
  IC, VAUX capacitor between the column and the IC; the IC-inductor gap reserved for the switch nodes), with these
  differences: the output capacitors C630-C633 are turned 180° against C605-C608 (output pads towards the IC), U2's
  output reaches them by a drawn 0.3 mm track through the gap of RJ4 (U9's by routed 0.5 mm copper round L601), and
  the offsets differ by up to about 0.5 mm where the parts were legalised. Why U2 is not an exact copy of U9: U9's
  output runs as 0.5 mm copper round the east side of its inductor; copied to U2 it would lie at x ≈ 73.1 mm, 0.1 mm
  from the U9 column (0.165 mm needed). The 0.95 mm channel between L603 and the U9 column also carries VRM PG to
  U9 pin 2 (`trunks()` in `routing.py`); the output and PG together need about 1.2 mm there, and an output run round
  L603 would enclose the PG line. So U2's output goes the other way, through RJ4 to output capacitors turned towards
  the IC; the coordinator accepted this as the minimum deviation (19 December 2026).
- Both converters are more than 20 mm from the VCO can and the PLL (`report.py`).

## Zero-ohm jumpers and crossing places

Every crossing is a part whose pad gap carries another net (`report.py`, "crossing"):

| Part | Carries | Over | Why |
|---|---|---|---|
| RJ1, 0 ohm 0805 (Yageo RC0805JR-070RL) | LO line (LO_OUT -> LO_MX) | nothing yet | reserved for +5V0_VP to the PLL's VP filter R102, which is still open (01/06) |
| RJ2, 0 ohm 0603 (Yageo RC0603JR-070RL) | VRM_PG -> VRM_PG_J | +3V3_RF trunk | PG of the VRM (U9, east) to the MCU and the PA gate (west) |
| RJ4, 0 ohm 0603 (RC0603JR-070RL) | VRM_PG_J -> VRM_PG_U9 | +3V3_BUCK | the same line under U2, between U2 and its output capacitors |
| RJ6, 0 ohm 0603 (RC0603JR-070RL) | VRM_PG -> VRM_PG_G | +2V8_DIG | PG into the PA gate U11; +2.8 V DIG reaches U11 and C623 |
| RJ3, 0 ohm 0603 (RC0603JR-070RL) | +5V0_VP -> +5V0_VPB | +3V3_RF branch | VP from U7 to the bias column U12, U13, U15 |
| RJ5, 0 ohm 0603 (RC0603JR-070RL) | +3V3_RF -> +3V3_CSA | V_PA | +3.3 V to the current-sense amplifier U14 over the V_PA line to the PA |
| C208, 1 pF 0603; C213, 100 pF 0603 | their own nets | +2V8_VCO | VCO can: the rail reaches Q1, C206/C207 and L202/C211/C212 (both were 0402) |
| L701 (MCU step-down inductor) | SMPS_LX -> VDD11 | +2V8_DIG | MCU pin 21 (VDDSMPS) to C707 |
| C218, 100 pF 1206 (LO DC block) | LO line | crossing place (unused) | |
| R108, 3.6 kohm 0603 (loop filter R3) | CP -> VTUNE | RF_FB | the PLL feedback reaches RFIN |
| MX1 (mixer body, between its pad rows) | its pads | PLL_LE, PLL_DATA, PLL_CLK, REF_MCU, MUXOUT, +3V3_RF | the MCU-PLL lines and the +3.3 V feed of stage 03 (U4 -> C301); the IF leaves pad 3 south of them |
| R105, 0 ohm 0603 (RC0603JR-070RL; was 0402) | REF_26M -> REF_MCU | +2V8_SYN | the reference resistor turned 270 under the PLL; the +2.8 V SYN rail to U1 pin 10 runs through its gap, so REF_MCU leaves outside the rail |
| RJ7, 0 ohm 1206 (Yageo RC1206JR-070RL) | MUXOUT_P -> MUXOUT | PLL_LE, PLL_DATA, PLL_CLK, REF_MCU | U1 pin 14 lies inside the four MCU-PLL lines; MUXOUT crosses all four in one pad gap (owner, 19 Dec: 1206 bridges allowed) |

**7 zero-ohm jumpers** (RJ1-RJ7) and R105 (0 ohm). Stock: RC0603JR-070RL Avnet 990,000, RC0805JR-070RL Newark 160,000 /
Avnet 864,804, RC1206JR-070RL Newark 122,115 / Avnet 90,000 / TME 66,285 (findchips, 19 Dec; lifecycle not shown).

## Dangling tracks and vias

- `track_dangling`, `via_dangling` and `isolated_copper` are DRC **errors** (`gen_schematic.py`); KiCad's default for the
  first two is warning, and earlier reports counted errors only. There are no DRC exclusions.
- Board now: **0 track_dangling, 0 via_dangling**. `report.py` also checks independently: track ends that touch no pad,
  via or track of their net: **0**.
- Track ends that stop within 0.1 mm of a pad edge (connected copper, not a stub; DRC does not flag this class): 302
  (the drawn fan-outs and links start at the pad tips by construction).

## Routing

Two passes (`routing.route_all`): first, for every net, only the pads of one stage (one area colour), with rip-up;
then the legs between stages on top of that copper, without rip-up. Where a stage's own lines interlock, the copper is
drawn (`trunks`, `mcu_power`): the +3.3 V RF trunk and its branch to RJ5 and the PA pad, the VTUNE lane along the
bottom of the can, the MCU's VDD11 and +2V8_DIG under the body, the J5 fan-out (pins and pads in the same order),
SWDIO outside it, pin 21 through the gap of L701, SMPS_LX, U2's output through RJ4, VRM PG to U9, +2V8_DIG round the
PG line at U5/U11, V_PA through RJ5, VG_BUF; stage 03's +3.3 V from U4 along the bottom and through the mixer body to
C301; the four MCU-PLL lines in fixed order (U6 pins 2-5 west of C710/C704, east to clear the mixer's top pads, down
into the mixer body, west through the gap of RJ7 under C103/C104, up into U1 pins 13/12/11 and on to R105); MUXOUT from
U1 pin 14 through RJ7, east in the mixer body between the PLL lines and the feed, up east of the run to MCU pin 12;
+2V8_SYN pin 15 to pin 10 under U1 and from C108 through the gap of R105 to pin 10.

### Reorientations and moves (all inside the floor plan)

- VCO can: Q4 group (Q4, R210-R212, C214-C217, L203, L204) 1.3 mm right; U3 rotated 270 and C219/C220 beside it;
  C213 rotated 0 at (29.25, 16.6); C205, R202, R203 moved inside the can; Q1-Q4 SAV-541+ with the source pads joined.
- PLL/reference: C114, C115, R109 turned so RFINB reaches C115; R103 270, C110 90, C109 below R104, R105 180; R109
  0.3 mm down off the VTUNE lane; L10 and C10 turned 180 (IF chain in pin order). R105 0603, turned 270 at (20.6, 31.4)
  across the +2V8_SYN rail; C103/C104 0.1-0.16 mm up for RJ7; C11/L11 (IF shunts) 1.1 mm south, to y 36.3, so the
  stage-03 feed passes over their ground pads (L11 pad 2 solid to the pour).
- MCU: C701-C710 and L701 moved round the IC (C708/C709 at L701, C703 left of the fan-out); J5 at x 52.16 (pad 11
  clear of the trunk and of C618, pad 2 above pin 47); U5, C621, C622 at the MCU's south-east corner.
- Power: the U2 block as above; R601/R602 under U9, C604 between the column and U9, R603/R604/C609 in the column;
  D2 east of the output row; L602 270; U7 180; U14 90; R609/R610 270; R611/R612/C614 below U14; U12 group 0.65 mm
  right, R616-R618/C625 below U12; R608 270; U5 180 (VRM PG runs under its body; its ground pin goes to C621's ground
  pad); C613 beside U7; C623 180.

### MCU pins set by the layout (STM32U545CETxQ)

| Signal | Pin | Note |
|---|---|---|
| PA_EN | 13 (PA3) | GPIO output, south side towards U11 |
| VRM_PG | 29 (PA8) | GPIO input; lowest of the VRM lines: PG goes east (RJ2) and south (U11) |
| VRM_TRIM | 31 (PA10) | PWM on TIM1_CH3 (ST STM32_open_pin_data, `mcu/STM32U545CETxQ.xml`: PA10 = pin 31 with TIM1_CH3; the KiCad symbol lists the same) |
| pin 32 (PA11) | free | |
| J5 pads | 1 +2V8_DIG, 2 GND, 3 VID_READY, 4 UART_RX, 5 UART_TX, 6 VID_MOSI, 7 VID_MISO, 8 VID_CLK, 9 VID_CS, 10 SWCLK, 11 SWDIO | in the order of the MCU pins (no crossing in the fan-out) |

## Ground plane

- No track on L2 (`report.py`: 0). L2 is one ground zone, 4628 mm² filled.
- 477 vias, all ground: a via at every ground pad (fixed places, `GND_VIA_AT`, where the pads' neighbours leave no
  room: L1.2, U6 pins 8/22/24/35/44, R602.2; U6.47 and C604.2 by a track to a ground pin with a via; U5.2 onto C621's
  ground pad), fences along the 50 ohm lines, the can fence, stitching every 2.5 mm.
- L1 is poured with ground (clearance 0.25 mm, minimum width 0.3 mm), except at the tank and inside the PA block.

## Checks (`build/drc.rpt`, `build/drc.json`, `build/erc.rpt`)

- DRC with schematic parity: **0 errors**; 11 unconnected items, all between stages; parity 0. Warnings: 171 silkscreen
  over copper (reference texts; silk is not cleaned up), 1 connection width.
- ERC: 0 errors, 1 warning: U6 pin 44 (BOOT0) tied to ground, which has a power flag.

## Footprints

Standard KiCad libraries where they exist (passives, SOT, TSSOP-16, LQFP-48, SOD-523, U.FL, inductors). Project
library `tx915.pretty`, made by `gen_footprints.py`:

| Footprint | Part | Source |
|---|---|---|
| SOT-343_SAV541 | SAV-541+ (Q1-Q4) | KiCad SOT-343 (SC-70-4) with a jumper pad group on pads 2 and 4: both are the source lead, joined inside the package (Mini-Circuits SAV-541+ datasheet: "Source, pins 2&4"); the router and DRC treat the two pads as one |
| VCO_TANK_LOOP | printed tank L1 (6.99 nH) | `src/prototypes/results/vco_tank.json`, `meander_inductor.loop_pts`; net tie |
| MiniCircuits_DZ885 | MCA1-24LH+ | Mini-Circuits case DZ885-2 (datasheet M151777 rev. B, suggested layout PL-288) |
| RFM_SM2016-4 | SF2098H | RFM SM2016-4 pad figure; the pad size labels read from the drawing, to be confirmed |
| TI_RNM0015A_VQFN-HR-15 | TPS63070 (U9, U2) | TI SLVSC58B p. 40 land pattern, pad positions read from the drawing at scale |
| PA_BLOCK_15x15 | PA keep-out | this layout: pads where the PA's interfaces cross its edge |
| PADS_CELL_2x3mm, PADS_1x11_P1.27mm | cell pads J3, J5 | wire / pogo pads, no part |

## Open connections (11, all between stages)

`report.py` counts copper clusters per net and stage: a stage whose pads of one net lie in k clusters has k - 1 open
connections inside the stage. **Inside every stage: 0.** In stage 02 this counts pads 2 and 4 of each SAV-541+
(Q1-Q4) as one source lead (footprint jumper group): no track joins them on Q1-Q4, so up to four stage-02 connections
rest on it. Mini-Circuits' SAV-541+ datasheet (pin description, case MMM1362) gives pins 2 and 4 as one function,
"Source terminal", with one source in the simplified schematic. Between stages (DRC ratsnest pairs, "tr" = a track of the
net):

| Stages | Open connections |
|---|---|
| 01 / 06 | +5V0_VP to R102 (PLL VP filter; RJ1 carries it under the LO line, the rest is open) |
| 03 / 07 | STREAM (U6-U10) |
| 05 / 06 | DRV_TRIM_G (U15-PA1), VG_FINAL (to PA1 pad 5): wait for the PA block |
| 06 / 07 | VG_TRIM (U6-U12), DRV_TRIM (U6-U15), IDQ_SENSE (U6-U14), VRM_EN (U6-R607), VRM_TRIM (U6-R604), VCELL_SENSE (C615-U6) |
| 07 / tr | VPA_SENSE (U6 to the R611/R612 track) |

Closed on 19 December 2026 (owner's decision, BACKLOG #6): PLL_LE, PLL_DATA, PLL_CLK, REF_MCU with no bridge (stage 03's
+3.3 V moved off the MCU-PLL path into the mixer body, the lines drawn in their pin order), MUXOUT U6-U1 and U11-U6 with one
1206 bridge (RJ7; MUXOUT moved from PH1, pin 6, which C710 walls in, to PA2, pin 12).

What is left, per connection (a search that lets each one cross other nets' tracks at a high cost, after the changes
above):

- STREAM (pin 17): crosses PA_EN and MUXOUT (they run from the MCU's south-west corner to U11), then the +3.3 V feed at
  C301: one 1206 and one 0603, or STREAM on another pin (SPI1 MOSI is only on PA7 and PA12).
- DRV_TRIM, IDQ_SENSE, VPA_SENSE (pins 15, 16, 18): cross PA_EN and MUXOUT too, then the +5V0_VPB loop round U15/C627;
  IDQ and VPA also the +3.3 V leg to PA1 pad 4 and V_PA beside it (one 1206 can take both). Two to three bridges each.
  One 1206 in PA_EN and one in MUXOUT, each over the four pin-15..18 lines, would replace the first hop of all four.
- VG_TRIM (pin 14): U12 pin 3 is boxed by VG_BUF (U12 pin 1 down its west side to R616) and, from the north, by the
  +2V8_DIG and VRM_PG_G lines into U11: two to four crossings, or U12 turned with VG_BUF redrawn.
- VRM_EN, VRM_TRIM (pins 30, 31): the +3.3 V trunk at x = 60.9 mm, then +3V3_BUCK and VRM_PG_J/VRM_PG_U9 round U2
  (R604 turned 0 saves the double VRM_FB crossing): two to three each.
- VCELL_SENSE (pin 19, the only free ADC pins being 10, 11): walled in by SMPS_LX and L701 at the MCU; its divider is at
  J3: two to three crossings.
- +5V0_VP to R102: R102 is inside the MCU-PLL lines (east of LE at U1); from U7 it crosses the +3.3 V branch and the four
  lines: a 0603 and a 1206 (the RJ1 gap then takes it under the LO line).

The re-placement of the stage 06/07 control parts (U11-U15, U14/R611, VCELL divider) is not done: in the placements
tried on paper, U11's inputs (PA_EN, MUXOUT from the west, VRM_PG_G and +2V8_DIG from the north) and its output PA_EN_G
to U13/U15 still cut the MCU's south lines, and STREAM's target U10 lies south-west of all the others; a re-placement
that removes these crossings moves U11 and the PA-bias column together with the MCU pin map, which is a floor-plan
change.

## Deviations from the PRDs made for the layout

- REF_EXT (U.FL J2 and the select resistor R106 of PRD 01 §1/§3.1) removed: the connector and its line took the space
  the PLL needs; R104 (series 100 ohm) stays.
- BOOT0 tied straight to ground (no 10 kohm), MCU VDDA 1 µF dropped (100 nF kept). C709 (VDD11) sits at L701 with
  C708, not at pin 46; pin 46 is reached by the VDD11 run under the body (to be checked against DS14216).
- MCU pin assignment made here (PRD 07 has none, 07-DAT-1): PLL bit-bang lines on PC13-PC15 (low-speed pins), MUXOUT
  on PA2 (pin 12), REF on PH0 (HSE bypass), DAC1 PA4 = VG_TRIM, DAC2 PA5 = DRV_TRIM, STREAM PA7 (SPI1 MOSI), sense on PA6, PB0,
  PB1 (ADC), VRM_TRIM PA10 (TIM1_CH3), VRM_PG PA8, PA_EN PA3, video SPI on SPI3 (PA15, PB3, PB4, PB5), UART PB6/PB7, SWD PA13/PA14.
- Tag-Connect footprint removed; SWD is on the J5 pads with the video SPI and the UART (NRST is not on J5).
- C218 (LO DC block) is a 1206 so that its pad gap can carry a crossing.
- VRM_PG, +5V0_VP and +3V3_RF are split by the jumpers RJ2-RJ6 into VRM_PG / VRM_PG_J / VRM_PG_U9 / VRM_PG_G,
  +5V0_VP / +5V0_VPB and +3V3_RF / +3V3_CSA (the same node through 0 ohm).
