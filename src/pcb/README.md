# TX915 front end: KiCad layout (all stages except the PA)

One board, all parts on the top side, signal copper on L1 only, L2 a solid ground plane.
KiCad 10.0.9. The project is generated: `design.py` (parts, pins and nets, named as in the PRDs) and `placement.py` are
the sources; `build.sh` makes the schematic, the board and the checks from them.

**Status (19 December 2026, BACKLOG #6, owner's re-floorplan: the RF chain down the left side): placed, units laid,
links routed except 23 open connections (listed under "Open connections"), DRC 0 errors, parity 0, ERC 0.**

## Files

| File | What |
|---|---|
| `design.py` | parts, values, part numbers, pins and nets (160 parts incl. the PA block, 87 nets) |
| `placement.py` | position and rotation of every part, with the floor plan in its docstring; frozen: a courtyard overlap stops the build and prints the legal positions |
| `units.py`, `units/copper_35890e7.json`, `extract_units.py` | the rigid routed units (below) |
| `gen_footprints.py` | project footprint library `tx915.pretty` (sources below) |
| `gen_schematic.py` | `tx915.kicad_sym`, `tx915_frontend.kicad_sch` (one A0 sheet; every pin on a stub with a global label), `.kicad_pro` (rules, severities, net classes), `.kicad_dru`, library tables |
| `gen_board.py`, `routing.py`, `astar.c` | board: outline, footprints, the units' copper, drawn copper (RF chain, VTUNE, RF_FB, the +3.3 V lane), ground vias, L1 router, pours, fences; `gen_board.py units` stops before the router (placement picture) |
| `report.py` | the figures of this file: area, stages, vias, L2, crossings, converter orientation and distances, open connections by stage |
| `render.py` | pictures with kicad-cli |
| `pictures/` | `top_copper_silk.png` (L1, silk, fab), `l2_ground.png`, `render_3d_top.png` (no 3D models installed: bare board), `open_placement.png` (placement with the units' and the drawn copper only, open connections as black straight lines pad to pad), `open_routed.png` (the routed board, open connections the same way) |

Build: `./build.sh` (about one minute). It needs `~/opt/ngsolve-venv` for the footprints only.

## Board

- Outline **52.0 x 59.8 mm = 3110 mm²**: the left column sets the height (VCO can 26.8 mm, the LO drop with C218 and
  RJ1/RJ2 below the can, mixer and IF chain 8.7 mm, SAWs 2.4 mm, PA block 15.2 mm).
- Stack-up as PRD 00: L1, 0.762 mm laminate (Dk 2.65), L2 ground; 0.832 mm thick.
- Rules: 0.1524 mm (6 mil) minimum track and clearance; via 0.3 mm drill, 0.6 mm pad (PRD 00 §2); copper to edge 0.3 mm.
  Net classes: Default 0.2 mm, PWR 0.4 mm, RF 2.08 mm. Router widths per net in `routing.py`.
- Drawn RF copper (`routing.rf_lines`): the LO drop from L204 straight down, 0.5 mm in the LO stage, 2.08 mm (50 ohm)
  through the can's bottom wall, 0.6 mm into C218 and on, 0.76 mm into the mixer's LO pin (LO line 7.5 mm); RF_MIX 0.76 mm
  out of the mixer's pin 5 and 0.6 mm to FL1; FL1 to FL2 and FL2 to the PA block's RF input 0.6 mm.
- Antenna connector: **U.FL** (Hirose U.FL-R-SMT-1(10)), J1, part of the PA block (owner, 19 December 2026): it sits
  inside the block at its output, its signal pad on the block's output pad 2; the block's keep-out has a notch there for
  J1's ground pads and vias; a DRC rule (`tx915_frontend.kicad_dru`) lets J1's courtyard lie inside the block's.

### Area per stage (bounding box of the courtyards / sum of the courtyards, `report.py`)

| Stage | Parts | Box (x0, y0)-(x1, y1) mm | Box mm² | Courtyards mm² |
|---|---|---|---|---|
| 01 reference + PLL | 25 | (24.6, 28.1)-(38.1, 45.5) | 235 | 98 |
| 02 VCO + buffer (can 26.8 x 16.4 mm, LO line parts) | 44 | (0.9, 1.6)-(15.6, 31.4) | 438 | 125 |
| 03 IF modulator (with the mixer) | 8 | (2.1, 32.0)-(23.2, 40.8) | 184 | 103 |
| 04 SAWs | 2 | (5.6, 41.7)-(12.4, 44.1) | 16 | 12 |
| 05 PA block (keep-out) + J1 | 2 | (0.4, 44.5)-(15.6, 59.7) | 231 | 247 |
| 06 power + bias | 67 | spread over the board | | 412 |
| 07 MCU + J5 pads | 12 | (21.2, 1.3)-(36.8, 22.9) | 336 | 155 |

## Floor plan and signal flow

The owner's floor plan (`floorplan_owner.webp`, 19 December 2026: "do the floorplan with the RF all on one side, to
give way for the PLL and the converter/bias to reach the MCU"), made in `placement.py`:

- left column, top to bottom: the VCO can (stage 02), turned a quarter clockwise: the tank at the top, the LO stage at
  the bottom; the LO line straight down out of the can's bottom wall through C218 (DC block) into the mixer's LO pin 10,
  the PLL tap R213 beside C218's output pad; the mixer MX1 with the IF chain running east to the IF modulator U10; the
  SAWs FL2, FL1 under the mixer (MX1 pin 5 to FL1, FL1 to FL2, FL2 to the PA block); the PA block at the bottom left,
  turned a quarter clockwise: RF input on its top edge, its DC pads and V_PA on its east edge (north to south: +3.3 V RF,
  DRV_TRIM, VG_FINAL, V_PA), J1 inside at its output;
- top: MCU U6 with the J5 pads at the top edge, the +3.3 V RF converter U2 at the top right, the cell pads J3 at the
  right edge below it with the cell-voltage divider;
- middle: the PLL, loop filter and reference (stage 01) with its LDO U4, turned a quarter anticlockwise (VTUNE and the
  RF input on its west side, the digital pins east), below the MCU and east of the IF chain;
- bottom: the gate buffer U12 beside the PA block's DC pads; the V_PA shunt R609/R610, current sense U14, the V_PA
  divider and the VP LDO U7 along the bottom; the V_PA converter U9 at the bottom right with its inductor L601 on its
  east side, its input capacitors north, its output capacitors along the bottom edge.

**VTUNE.** The only turn of the can that puts the LO exit at the mixer end (clockwise) puts the varactor feed R204 at the
can's north-west corner, on the far side from the PLL. The PLL does not fit against the can's east side: the MCU unit
reaches x = 21.2 mm down to y = 22.9 mm and the IF chain x = 23.3 mm below y = 32 mm. VTUNE is drawn
(`routing.vtune_path`) from the loop filter's R108 west between RJ1's pads, up outside the can's east wall and along the
top board edge into R204: **57.7 mm** (the aim is about 20 mm, BACKLOG #6). The anticlockwise turn puts R204 on the east
side (VTUNE about 5 mm) but the LO exit at the can's top, so the LO line would run about 40 mm down past the can and
cross VTUNE; not built. RF_FB (`routing.rffb_path`) runs from R213 east below the can between the pads of RJ2 and RJ1,
then beside VTUNE to C114: 25.0 mm. The tank's 3 mm keep-clear stays.

**Converters (PRD 06 §5).** Both TPS63070 converters have their switching side away from the VCO can and the PLL
(`report.py`): U2's inductor L603 on its east side, 28.9 mm from the can and 19.6 mm from the PLL; U9's inductor L601 on
its east side, 34.6 mm from the can and 8.8 mm from the PLL (U9 itself 6.1 mm from the PLL); toward the PLL runs
only U9's filtered output (V_PA after L602/C610).

## Power tree

- +3V3_RF from **U2, TI TPS63070RNMR** in power-save mode (PS/SYNC to V_CELL through R621, 100 kohm), L603 1.5 µH,
  C616/C617 10 µF + C628 100 nF in, C630-C633 4 x 22 µF out, C629 VAUX, divider R615/R620 = 316k/100k 1 % (Panasonic
  ERJ-2RKF3163X / ERJ-2RKF1003X, PRD 06; 3.328 V), post-filter L604/C618. It feeds the MCU LDO U5 and, drawn along the
  top board edge above J5 and down between the VCO can and the MCU (`routing.rail_path`), the jumper RJ1; after RJ1
  (net +3V3_IF) the IF modulator U10, the PLL LDO U4, the driver (PA1 pad 4) and the current sense U14; after RJ2
  (net +3V3_VCO) the VCO LDO U3 and the LO stage.
- V_PA from U9 (TPS63070RNMR): divider R601/R602 = 100k/10.2k 0.1 % thin film 0603 (Vishay TNPW0603100KBEEA /
  TNPW060310K2BEEA), 8.643 V; trim R603 620 kohm with R604/C609; PS/SYNC to ground (forced PWM).

## Zero-ohm jumpers and crossing places

| Part | Net in / out | Nets in its pad gap | Purpose |
|---|---|---|---|
| RJ1, 0 ohm 1206 (Yageo RC1206JR-070RL) | +3V3_RF -> +3V3_IF | VTUNE, RF_FB | +3.3 V from the top-edge lane to the IF, PLL and PA side, below the VCO can |
| RJ2, 0 ohm 1206 (RC1206JR-070RL) | +3V3_IF -> +3V3_VCO | RF_FB | +3.3 V into the VCO can (U3, LO stage) |
| R105, 0 ohm 0603 (RC0603JR-070RL) | REF_26M -> REF_MCU | +2V8_SYN | inside the PLL unit |

VTUNE and RF_FB tie the PLL to the RF column; the VCO can and the IF / PLL / PA side are then reached from U2 only
across them (or across the MCU's lines), hence RJ1 and RJ2. Inside stages: C208/C213 (+2V8_VCO in the can), L701
(+2V8_DIG at the MCU) as before.

## Dangling tracks and vias

- `track_dangling`, `via_dangling` and `isolated_copper` are DRC **errors** (`gen_schematic.py`). Board now: none;
  `report.py`: track ends touching nothing **0**.

## Routing

**Rigid units** (`units.py`, owner 19 December 2026: a moved block keeps its routing). The VCO can (02), the PLL (01),
the mixer and IF modulator (03, without C301/C302, which carry no internal copper), the MCU with J5 and U5 (07) and the
+3.3 V converter U2 with its filter (06) are units. Each takes its footprints and the tracks of its internal nets (all
pads on the unit) from the last build in which every stage was routed inside, commit 35890e7 (`units/copper_35890e7.json`,
written by `extract_units.py`), under one rotation and translation: VCO a quarter turn clockwise, PLL a quarter turn
anticlockwise, mixer/IF 36.16 mm west and 2.2 mm down, MCU and U2 22.6 mm west and 0.2 mm down. `placement.py` takes their
positions from `units.py`; `routing.lay_units()` lays their copper before anything else (as drawn copper, never ripped)
and checks that every internal net is one piece with its pads: 46 nets, none broken. The can outline (0.6, 1.3)-(17.0,
28.1) encloses the VCO unit's copper.

`routing.py`: then the drawn rails (`trunks()`: VTUNE, RF_FB, the +3.3 V lane, the PLL's +2.8 V link under its body), the
RF lines, ground vias and the A* router for everything else. Keep-outs: the tank (3 mm, PRD 02 §3.1, turned with the
can), the PA block, the can's wall (only its supply +3V3_VCO crosses it), the strip between the can and the +3.3 V lane
(VTUNE's), the lane along the top edge, the bridge gaps (their nets only), each converter's switch-node gap.

### MCU pins set by the layout (STM32U545CETxQ, ST pin data `STM32U545CETxQ.xml`)

| Signal | Pin | Note |
|---|---|---|
| MUXOUT, PLL_LE, PLL_DATA | 2, 3, 4 (PC13-PC15) | GPIO; the left pins come down the MCU's west side and along the PLL's top edge, innermost, to its east pins |
| REF_MCU | 5 (PH0) | HSE bypass input |
| PLL_CLK | 6 (PH1) | GPIO (PH1 free with the HSE in bypass) |
| DRV_TRIM, VG_TRIM | 14, 15 (PA4, PA5) | DAC1 channels 1 and 2 |
| IDQ_SENSE | 16 (PA6) | ADC1_IN11 |
| STREAM | 17 (PA7) | SPI1 MOSI |
| VPA_SENSE | 18 (PB0) | ADC1_IN15 |
| VCELL_SENSE | 19 (PB1) | ADC1_IN16 |
| VRM_TRIM | 29 (PA8) | PWM on TIM1_CH1 |
| VRM_EN, VRM_PG | 30, 31 (PA9, PA10) | GPIO output, GPIO input |
| J5 pads | 1 +2V8_DIG, 2 GND, 3 VID_READY, 4 UART_RX, 5 UART_TX, 6 VID_MOSI, 7 VID_MISO, 8 VID_CLK, 9 VID_CS, 10 SWCLK, 11 SWDIO | unchanged |

Pins 10-13, 26-28, 32 and 33 are free.

## Ground plane

- No track on L2 (`report.py`: 0). L2 is one ground zone, 2999 mm² filled.
- 231 vias, all ground: a via at every ground pad (fixed places, `GND_VIA_AT`, where the neighbours leave no room:
  L1.2, U6 pins 8/22/24/35/44; U6.47 by a track to J5's ground pad), fences along the 50 ohm line, the can fence,
  stitching every 2.5 mm. The fence and stitching vias are fewer than they will be while routing is open.
- L1 is poured with ground (clearance 0.25 mm, minimum width 0.3 mm; C115's and L11's ground pads joined solid), except
  at the tank and inside the PA block.

## Checks (`build/drc.rpt`, `build/drc.json`, `build/erc.rpt`)

- DRC with schematic parity: **0 errors**; 23 unconnected items; parity 0. Warnings: 153 silkscreen over copper,
  2 connection width.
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

## Open connections (23; `pictures/open_routed.png`)

`report.py` (DRC ratsnest pairs; "tr" = a track of the net):

| Stages | Open connections |
|---|---|
| 01 / 07 | MUXOUT, PLL_LE, PLL_DATA, PLL_CLK (U6-U1), REF_MCU (U6-R105) |
| 01 / tr | +5V0_VP to R102 |
| 02 / tr | +3V3_VCO to U3 pin 1 |
| 03 / 07 | STREAM (U6-U10) |
| 05 / 07, 05 / tr | DRV_TRIM (U6-PA1), V_PA and VG_FINAL to PA1 |
| 06 / 07, 07 / tr | IDQ_SENSE, VPA_SENSE, VRM_TRIM, VRM_EN, VG_TRIM, VCELL_SENSE |
| inside 06 | +5V0_VP to U12, VRM_ENI, VPA_SENSE, VG_BUF, V_PA_F, V_PA |

**Why (topological, not the router):**

- MCU pins 29-31 (VRM) on the right side: between U6 and the +3.3 V converter the MCU unit's U5, C621, C622 and R608
  close the way down, and the +3.3 V lane goes up at L604; the router takes VRM_PG 98 mm round the MCU's top and west
  side into the channel between the MCU and the PLL, and that blocks the left-pin lines (MUXOUT, PLL_LE, PLL_DATA,
  REF_MCU, PLL_CLK) and the bottom-pin lines.
- REF_MCU can only be pin 5 (PH0); of the four PLL lines, three fit inside it (pins 2-4) and PLL_CLK (pin 6) has to
  cross it at the PLL's east side.
- STREAM can only be pin 17 (PA7, SPI1 MOSI) and the DACs pins 14/15: STREAM reaches U10 last (at the end of the way
  round the PLL), so it crosses the two DAC lines.
- +5V0_VP comes from U7 at the bottom to R102 on the PLL's top edge, across the lines from the MCU to the PLL.
- U14 (in the V_PA chain at the bottom) takes +3.3 V from the PA side, across the DRV_TRIM and VG_FINAL lines.
- +3V3_VCO reaches U3's pin 3 but not pin 1: the VCO unit's +2V8_VCO copper closes round it.

What is left: bridges for the crossings above (STREAM over the DAC lines, REF_MCU / PLL_CLK, +5V0_VP to R102, U14's
supply) and a way out for the VRM lines (U9's control on left or bottom pins crosses about five lines; or U5, C621,
C622 and R608 taken out of the MCU unit and moved to open the right side), then the stock check of any new bridge
part (`src/CLAUDE.md` rule 11). RC0603JR-070RL and RC1206JR-070RL are checked (19 December 2026).

## Deviations from the PRDs made for the layout

- REF_EXT (U.FL J2 and the select resistor R106 of PRD 01 §1/§3.1) removed: the connector and its line took the space
  the PLL needs; R104 (series 100 ohm) stays.
- BOOT0 tied straight to ground (no 10 kohm), MCU VDDA 1 µF dropped (100 nF kept). C709 (VDD11) sits at L701 with
  C708, not at pin 46; pin 46 is reached by the VDD11 run under the body (to be checked against DS14216).
- MCU pin assignment made here (PRD 07 has none, 07-DAT-1): see "MCU pins set by the layout"; video SPI on SPI3
  (PA15, PB3, PB4, PB5), UART PB6/PB7, SWD PA13/PA14.
- Tag-Connect footprint removed; SWD is on the J5 pads with the video SPI and the UART (NRST is not on J5).
- +3V3_RF is split by the jumpers RJ1 and RJ2 into +3V3_RF / +3V3_IF / +3V3_VCO (the same node through 0 ohm).
- PA block interface pads (`gen_footprints.py`, the keep-out stands in for the field-solved block): all on the block's
  north edge, which faces east on the board (the block is turned a quarter clockwise), RF input on its west edge.
- VTUNE 57.7 mm long, against an aim of about 20 mm (see "VTUNE").
