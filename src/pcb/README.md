# TX915 front end: KiCad layout (all stages except the PA)

One board, all parts on the top side, signal copper on L1 only, L2 a solid ground plane.
KiCad 10.0.9. The project is generated: `design.py` (parts, pins and nets, named as in the PRDs) and `placement.py` are
the sources; `build.sh` makes the schematic, the board and the checks from them.

**Status (19 December 2026, BACKLOG #6, owner's narrow floor plan): the stage blocks are rigid routed units, J1 inside
the PA block; 32 open connections (12 inside stage 06's bottom band, none inside the units), DRC 0 errors, parity 0, ERC 0.**
The links between the units are not finished; what is left is under "Open connections" below.

## Files

| File | What |
|---|---|
| `design.py` | parts, values, part numbers, pins and nets (164 parts incl. the PA block, 91 nets) |
| `placement.py` | position and rotation of every part, with the floor plan in its docstring; frozen: a courtyard overlap stops the build and prints the legal positions |
| `gen_footprints.py` | project footprint library `tx915.pretty` (sources below) |
| `gen_schematic.py` | `tx915.kicad_sym`, `tx915_frontend.kicad_sch` (one A0 sheet; every pin on a stub with a global label), `.kicad_pro` (rules, severities, net classes), library tables |
| `gen_board.py`, `routing.py`, `astar.c` | board: outline, footprints, drawn copper (50 ohm lines, +3.3 V RF trunk and branch, MCU fan-out and power, the short links where lines interlock), ground vias, L1 router, pours, fences |
| `report.py` | the figures of this file: area, stages, vias, L2, crossings, converter distances, open connections by stage |
| `render.py` | pictures with kicad-cli |
| `pictures/` | `top_copper_silk.png` (L1, silk, fab), `l2_ground.png`, `render_3d_top.png` (no 3D models installed: bare board) |

Build: `./build.sh` (about 3 minutes). It needs `~/opt/ngsolve-venv` for the footprints only.

## Board

- Outline **52.0 x 53.0 mm = 2756 mm²** (owner, 19 December 2026: the board as narrow as the blue box on
  `floorplan_owner.webp`, about 57 % of the first layout's 90 mm, same height).
- Stack-up as PRD 00: L1, 0.762 mm laminate (Dk 2.65), L2 ground; 0.832 mm thick.
- Rules: 0.1524 mm (6 mil) minimum track and clearance; via 0.3 mm drill, 0.6 mm pad (PRD 00 §2); copper to edge 0.3 mm.
  Net classes: Default 0.2 mm, PWR 0.4 mm, RF 2.08 mm. Router widths per net in `routing.py`.
- Drawn RF copper: 2.08 mm (50 ohm) on RF_MIX, the LO drop out of the can and the antenna line; 1.2 mm into C218 and
  between C218 and RJ1; 0.76 mm into the mixer's LO pin; 0.6 mm at the SAW pads and from FL2 to the PA block; 1.0 mm
  none on the antenna (J1 is inside the PA block).
- Antenna connector: **U.FL** (Hirose U.FL-R-SMT-1(10)), J1, **part of the PA block** (owner, 19 December 2026: "the PA
  itself has the J1"): it sits inside the block at its output, its signal pad on the block's output pad 2 (moved to
  (+5.5, 0) of the block centre), so no antenna line runs on the front-end board. The block's keep-out has a notch there for
  J1's ground pads and vias; a DRC rule (`tx915_frontend.kicad_dru`, written by `gen_schematic.py`) lets J1's courtyard
  lie inside the block's. The PA block's centre is at x = 44.35 mm, its east courtyard edge 0.05 mm from the board edge.

### Area per stage (bounding box of the courtyards / sum of the courtyards, `report.py`)

| Stage | Parts | Box (x0, y0)-(x1, y1) mm | Box mm² | Courtyards mm² |
|---|---|---|---|---|
| 01 reference + PLL | 25 | (1.9, 33.6)-(15.4, 51.0) | 235 | 98 |
| 02 VCO + buffer (can 26.8 x 15 mm, LO line parts) | 45 | (2.4, 2.2)-(17.1, 34.9) | 480 | 144 |
| 03 IF modulator (with the mixer) | 8 | (15.7, 29.8)-(35.2, 38.6) | 171 | 103 |
| 04 SAWs | 2 | (26.6, 37.9)-(34.6, 40.3) | 19 | 12 |
| 05 PA block (keep-out) + J1 | 2 | (35.4, 29.8)-(51.8, 52.1) | 367 | 247 |
| 06 power + bias | 67 | spread over the board | | 412 |
| 07 MCU + J5 pads | 12 | (21.2, 1.3)-(36.8, 22.7) | 333 | 155 |

## Floor plan and signal flow

The owner's floor plan (`floorplan_owner.webp`, 19 December 2026), made in `placement.py`:

- left column, top: the VCO can (stage 02), turned a quarter clockwise: the tank at the top, the LO stage at the bottom.
  The LO line leaves the can's bottom wall at L204, runs east along the can's bottom (C218 DC block 1206, the PLL tap
  R213, RJ1 1206) into the mixer's LO pin 10;
- left column below the LO line: the PLL, loop filter and reference (stage 01) with its LDO U4, turned a quarter
  anticlockwise: loop filter and VTUNE on the west, the digital pins east, VP at the top, the reference at the bottom;
- top middle: MCU U6 with the J5 pads at the top edge (unchanged); top right: the +3.3 V RF converter U2 and its parts
  (unchanged, "keep 3.3 here only"); the cell pads J3 at the right edge below it with the cell-voltage divider;
- middle: mixer MX1, IF modulator U10 and the gate buffer U12 between the MCU and the PA block; SAWs FL1, FL2 on the RF
  line (y = 39.4 mm);
- bottom right: the PA block keep-out (15 x 15 mm, centre (44.35, 37.4), J1 inside it at its output), its DC pads on its top edge (VG_FINAL, DRV_TRIM, +3.3 V RF), V_PA
  on its bottom edge; J1 below its output;
- bottom middle ("+8.6 supply"): the V_PA converter U9 with L601 and its capacitors, the clamp D2, and under the PA
  block the V_PA filter L602/C610, the shunt R609/R610, the current sense U14, the V_PA divider and the VP LDO U7.

The RF chain (can, LO line, mixer, SAWs, PA block, antenna line to J1 at the bottom edge) divides the single copper
layer into the MCU side (MCU, U2, U10, U12) and the PLL / +8.6 V side (PLL, U9 and its chain). Nets cross it only:

- round the VCO can: two drawn edge lanes along the top and left edges, the cell line V_CELL outside (from J3 up the right
  edge to the bottom band) and the +3.3 V RF trunk inside (from L604 to the PLL's LDO U4, with a branch down the can's east wall to
  the VCO LDO U3 and the LO stage feed);
- between the pads of RJ1 (1206, in the LO line): the MCU-PLL lines PLL_LE, PLL_DATA, PLL_CLK;
- under the mixer body, between its pad rows: REF_MCU, MUXOUT, the V_PA converter's control lines (VRM_EN, VRM_TRIM,
  VRM_PG), IDQ_SENSE and the IF into pin 3 (VPA_SENSE planned there too);
- between the pads of RJ3 (1206, +5.0 V VP to the gate buffer): the line between the SAWs (SAW_MID).

## Power tree

- +3V3_RF from **U2, TI TPS63070RNMR** in power-save mode (PS/SYNC to V_CELL through R621, 100 kohm), L603 1.5 µH,
  C616/C617 10 µF + C628 100 nF in, C630-C633 4 x 22 µF out, C629 VAUX, divider R615/R620 = 316k/100k 1 % (Panasonic
  ERJ-2RKF3163X / ERJ-2RKF1003X, PRD 06; 3.328 V), post-filter L604/C618. It feeds the LDOs U3, U4, U5 (2.8 V), the LO
  stage, the IF modulator, the driver (PA1 pad 4) and, through RJ5, the current sense U14 (+3V3_CSA).
- V_PA from U9 (TPS63070RNMR): divider R601/R602 = 100k/10.2k 0.1 % thin film 0603 (Vishay TNPW0603100KBEEA /
  TNPW060310K2BEEA), 8.643 V; trim R603 620 kohm with R604/C609; PS/SYNC to ground (forced PWM).
- **Converter distance not met:** `report.py` checks the 20 mm between the converters and the VCO can / PLL (PRD 01
  §3.2, PRD 06 §5). U2: 22.0 mm from the can, 30.4 mm from the PLL (pass). U9 in the owner's bottom-middle box: 13.7 mm
  from the can and 0.5 mm from the PLL parts (**fail**). The floor plan is the owner's; the check stays and reports it.

## Zero-ohm jumpers and crossing places

| Part | Net in / out | Nets in its pad gap | Purpose |
|---|---|---|---|
| RJ1, 0 ohm 1206 (Yageo RC1206JR-070RL) | LO_OUT -> LO_MX | PLL_LE, PLL_DATA, PLL_CLK | the MCU-PLL lines over the LO line |
| RJ3, 0 ohm 1206 (RC1206JR-070RL) | +5V0_VP -> +5V0_VPB | SAW_MID | VP from U7 (bottom band) to the gate buffer U12 over the SAW-to-SAW line |
| RJ5, 0 ohm 1206 (RC1206JR-070RL) | +3V3_RF -> +3V3_CSA | V_CELL | the sense amplifier's supply from the trunk end at U4 over the cell line |
| R105, 0 ohm 0603 (RC0603JR-070RL) | REF_26M -> REF_MCU | +2V8_SYN | the PLL's supply loop (as in the first layout, turned with the PLL) |

RJ2, RJ4 (VRM PG round U2) and RJ7 (MUXOUT inside the PLL lines) belonged to the first floor plan and are removed.
Inside stages: C218 (1206 DC block), C208/C213 (+2V8_VCO in the can), L701 (+2V8_DIG at the MCU) as before.

## Dangling tracks and vias

- `track_dangling`, `via_dangling` and `isolated_copper` are DRC **errors** (`gen_schematic.py`). Board now: none;
  `report.py`: track ends touching nothing **0**.

## Routing

**Rigid units** (`units.py`, owner 19 December 2026: a moved block keeps its routing). The VCO can (02), the PLL (01),
the mixer and IF modulator (03, without C301/C302, which carry no internal copper), the MCU with J5 and U5 (07) and the
+3.3 V converter U2 with its filter (06) are units. Each takes its footprints and the tracks of its internal nets (all
pads on the unit) from the last build in which every stage was routed inside, commit 35890e7 (`units/copper_35890e7.json`,
written by `extract_units.py`), under one rotation and translation: VCO a quarter turn clockwise, PLL a quarter turn
anticlockwise, mixer/IF 22.24 mm west and 0.15 mm up, MCU and U2 22.6 mm west and 0.2 mm down. `placement.py` takes their positions from
`units.py`; `routing.lay_units()` lays their copper before anything else (as drawn copper, never ripped) and checks that
every internal net is one piece with its pads: 46 nets, none broken. The router then routes only the rest.

`routing.py`: then drawn rails (`trunks()`: the two edge lanes, VTUNE up the can's west wall, the PLL's +2V8_SYN loop), then the RF lines, ground vias and
the A* router for everything else. Keep-outs: the tank (3 mm, PRD 02 §3.1, turned with the can), the PA block, the
mixer body (nets above only), the bridge gaps (their nets only), the channel under the can (the three MCU-PLL lines),
each converter's switch-node gap.

### MCU pins set by the layout (STM32U545CETxQ, ST pin data `STM32U545CETxQ.xml`)

| Signal | Pin | Note |
|---|---|---|
| PLL_LE, PLL_DATA, PLL_CLK | 2, 3, 4 (PC13-PC15) | bit-banged; leave west, down the strip between the can and the MCU, through RJ1 |
| REF_MCU | 5 (PH0) | HSE bypass input |
| MUXOUT | 6 (PH1) | GPIO input on EXTI1 (lock detect interrupt) |
| VRM_TRIM | 10 (PA0) | PWM on TIM2_CH1 |
| VRM_EN | 11 (PA1) | GPIO output |
| VRM_PG | 12 (PA2) | GPIO input |
| IDQ_SENSE | 13 (PA3) | ADC1_IN8 |
| VG_TRIM, DRV_TRIM | 14, 15 (PA4, PA5) | DAC1 channels 1 and 2 |
| VPA_SENSE | 16 (PA6) | ADC1_IN11 |
| STREAM | 17 (PA7) | SPI1 MOSI |
| VCELL_SENSE | 19 (PB1) | ADC1_IN16 |
| J5 pads | 1 +2V8_DIG, 2 GND, 3 VID_READY, 4 UART_RX, 5 UART_TX, 6 VID_MOSI, 7 VID_MISO, 8 VID_CLK, 9 VID_CS, 10 SWCLK, 11 SWDIO | unchanged |

The west and south-west pins take the lines that cross the RF chain through RJ1 and the mixer body; pins 18 and
26-33 are free.

## Ground plane

- No track on L2 (`report.py`: 0). L2 is one ground zone, 2652 mm² filled.
- 199 vias, all ground: a via at every ground pad (fixed places, `GND_VIA_AT`, where the neighbours leave no room:
  L1.2, U6 pins 8/22/24/35/44; U6.47 by a track to J5's ground pad), fences along the 50 ohm lines, the can fence,
  stitching every 2.5 mm. The fence and stitching vias are fewer than on the first board while routing is open.
- L1 is poured with ground (clearance 0.25 mm, minimum width 0.3 mm), except at the tank and inside the PA block.

## Checks (`build/drc.rpt`, `build/drc.json`, `build/erc.rpt`)

- DRC with schematic parity: **0 errors**; 32 unconnected items; parity 0. Warnings: 166 silkscreen over copper,
  1 connection width.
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

## Open connections (32; 12 inside stage 06, none inside the units)

`report.py` (DRC ratsnest pairs; "tr" = a track of the net):

| Stages | Open connections |
|---|---|
| 01 / 06 | +5V0_VP (RJ3-R102) |
| 01 / 07 | PLL_DATA, PLL_CLK, MUXOUT (U1-U6), REF_MCU (R105-U6) |
| 02 / tr | +3V3_RF to U3 |
| 03 / 07 | STREAM (U6-U10) |
| 03 / tr | GND at U10 |
| 06 / 07 | VG_TRIM, VRM_TRIM, VRM_EN, VRM_PG (x2), IDQ_SENSE, VPA_SENSE |
| 06 / tr | +2V8_SYN, V_PA_F, V_CELL, VRM_FB |
| 07 / tr | VCELL_SENSE |
| inside 06 | +3V3_RF (U4-RJ5), V_PA_F (x3), +5V0_VPB, V_PA_RAW (x3), VRM_FB, VAUX |
| inside tr | +3V3_RF (x2) |

**Why most MCU-PLL lines and the mixer-body lines are still open (topological):** U1's digital pins 11-14 face east;
the lines to them (PLL_LE, PLL_DATA, PLL_CLK after RJ1; the PLL unit's own VP and +2V8_SYN copper closes every other
way) and the lines leaving the mixer body westwards (REF_MCU, MUXOUT, VRM_EN, VRM_TRIM, VRM_PG, IDQ_SENSE, VPA_SENSE)
share the strip between the PLL unit's east parts (C103/C104, x = 15.4 mm) and the mixer's west pads (x = 17.84 mm).
With J1 inside the PA block and the block moved 1.16 mm east, the mixer/IF unit moved east with it and the strip is
2.44 mm: 6 lines; the 10 lines need 3.8 mm (PLL_LE is routed through it now). The strip cannot grow further inside
52 mm: the PA block is at the board edge, the edge lanes are west of the PLL. Ways out for the owner: the board about
1.4 mm wider, the PA keep-out about 1.4 mm narrower, or the edge lanes taken off the left edge.

What is left (planned, not yet built):

- **Bottom band (stage 06):** the V_PA path and U9's small parts are packed tighter than the router can finish; the
  V_PA_RAW bus to the output capacitors, V_PA_F to U7 and U14, and V_PA to the block's bottom pad are to be drawn.
  The cell line has to cross the three control lines into U9 (VRM_EN, VRM_PG, VRM_TRIM): one 1206 bridge in V_CELL.
- **MCU side:** STREAM (pin 17 to U10) and the U10 supply both cross VG_TRIM and DRV_TRIM: two 1206 bridges, one in
  each DAC line, each over the three lines (STREAM, the U10 supply and VPA_SENSE, which reaches pin 16 east of the
  DACs). +5V0_VPB from RJ3 runs up beside the PA block's west edge to U12.
- **PLL:** the MCU-PLL lines are to be drawn from MCU pins 2-4 down the strip west of the MCU and through RJ1 into U1
  pins 11-13; REF_MCU and MUXOUT through the mixer body. R102 (VP) lies between the RF tap and the PLL lines: +5V0_VP
  reaches it over those lines through a 0603 or 1206 bridge.
- Each new bridge part needs a stock check, a parts-log row and a screenshot (`src/CLAUDE.md` rule 11);
  RC0603JR-070RL and RC1206JR-070RL are checked (19 December 2026).

## Deviations from the PRDs made for the layout

- REF_EXT (U.FL J2 and the select resistor R106 of PRD 01 §1/§3.1) removed: the connector and its line took the space
  the PLL needs; R104 (series 100 ohm) stays.
- BOOT0 tied straight to ground (no 10 kohm), MCU VDDA 1 µF dropped (100 nF kept). C709 (VDD11) sits at L701 with
  C708, not at pin 46; pin 46 is reached by the VDD11 run under the body (to be checked against DS14216).
- MCU pin assignment made here (PRD 07 has none, 07-DAT-1): see "MCU pins set by the layout"; video SPI on SPI3
  (PA15, PB3, PB4, PB5), UART PB6/PB7, SWD PA13/PA14.
- Tag-Connect footprint removed; SWD is on the J5 pads with the video SPI and the UART (NRST is not on J5).
- C218 (LO DC block) is a 1206 so that its pad gap can carry a crossing.
- +5V0_VP and +3V3_RF are split by the jumpers RJ3 and RJ5 into +5V0_VP / +5V0_VPB and +3V3_RF / +3V3_CSA (the same
  node through 0 ohm).
- PA block interface pads (`gen_footprints.py`, the keep-out stands in for the field-solved block): DC pads on its top
  edge, V_PA on its bottom edge (they were on its left and top edges) to face the MCU side and the +8.6 V supply.
- The 20 mm between the V_PA converter and the VCO can / PLL (PRD 01 §3.2, PRD 06 §5) is not met in the owner's floor
  plan (see "Power tree").
