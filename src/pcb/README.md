# TX915 front end: KiCad layout (with the PA block as a rigid unit)

One board, all parts on the top side, signal copper on L1 only, L2 a solid ground plane.
KiCad 10.0.9. The project is generated: `design.py` (parts, pins and nets, named as in the PRDs) and `placement.py` are
the sources; `build.sh` makes the schematic, the board and the checks from them.

**Status (20 December 2026, BACKLOG #6 with the PA unit of #28, owner's floor plan `floorplan_owner2.webp`): placed and
routed, 2 open connections (one net, +5V0_VP_B, listed under "Open connections"); DRC errors only the PA model's known
exceptions (listed under "Checks"), ERC 0, parity 0, no tracks on L2, no dangling copper; `pa_roundtrip.py` on the
routed board PASS.**

## Files

| File | What |
|---|---|
| `design.py` | parts, values, part numbers, pins and nets (167 parts incl. the PA block, 95 nets) |
| `placement.py` | position and rotation of every part, with the floor plan in its docstring; frozen: a courtyard overlap stops the build and prints the legal positions |
| `units.py`, `units/copper_35890e7.json`, `extract_units.py` | the rigid routed units (below) |
| `gen_footprints.py` | project footprint library `tx915.pretty` (sources below) |
| `gen_schematic.py` | `tx915.kicad_sym`, `tx915_frontend.kicad_sch` (one A0 sheet; every pin on a stub with a global label), `.kicad_pro` (rules, severities, net classes), `.kicad_dru`, library tables |
| `gen_board.py`, `routing.py`, `astar.c` | board: outline, footprints, the units' copper, drawn copper (RF chain, VTUNE, RF_FB, RFINA, the MCU's lines, the +3.3 V lanes), ground vias, L1 router, pours, fences; `gen_board.py units` stops before the router (placement picture) |
| `report.py` | the figures of this file: area, stages, vias, L2, crossings, converter orientation and distances, open connections by stage, detours over 2x |
| `pa_unit.py`, `pa_roundtrip.py`, `units/pa_block.*` | the PA block unit (BACKLOG #28): writer, round-trip check, unit board and its table |
| `open_picture.py` | the open-connection pictures (DRC ratsnest pairs as black straight lines pad to pad) |
| `render.py` | pictures with kicad-cli |
| `pictures/` | `top_copper_silk.png` (L1, silk, fab), `l2_ground.png`, `render_3d_top.png` (no 3D models installed: bare board), `open_placement.png` (placement with the units' and the drawn copper only, open connections as black straight lines pad to pad), `open_routed.png` (the routed board, open connections the same way), `pa_unit_on_board.png` (the PA unit on the board with its routed feeds), `closeup_pll_rf_input.png` (RFINA under U1's body, C114 / R109 on the PLL's west side), `closeup_vco_can_u3.png` (the can with U3 turned) |

Build: `./build.sh` (about one minute). It needs `~/opt/ngsolve-venv` for the footprints only.

## Board

- Outline **52.0 x 63.9 mm = 3323 mm²**: the left column sets the height (PLL 13.5 mm, VCO can 26.8 mm, the LO drop,
  mixer and IF chain 8.7 mm, SAWs), the PA block (17.66 mm tall with J1) the bottom middle.
- Stack-up as PRD 00: L1, 0.762 mm laminate (Dk 2.65), L2 ground; 0.832 mm thick.
- Rules: 0.1524 mm (6 mil) minimum track and clearance; via 0.3 mm drill, 0.6 mm pad (PRD 00 §2); copper to edge 0.3 mm.
  Net classes: Default 0.2 mm, PWR 0.4 mm, RF 2.08 mm. Router widths per net in `routing.py`.
- Drawn RF copper (`routing.rf_lines`, `trunks`): the LO drop from L204 straight down, 0.5 mm in the LO stage, 2.08 mm
  (50 ohm) through the can's bottom wall, 0.6 mm into C218 and on, 0.76 mm into the mixer's LO pin (LO line 8.1 mm);
  RF_MIX 0.76 / 0.6 mm from the mixer's pin 5 straight down to FL1; FL1 to FL2 and FL2 east and up into the PA block's RF
  input 0.6 mm (SAW_OUT 23.2 mm); VTUNE 0.2 mm, **8.0 mm**; RF_FB 0.3 mm, **43.6 mm**; RFINA 0.25 mm, 7.5 mm.
- PA block: the rigid unit `units/pa_block.kicad_pcb` (BACKLOG #28, `pa_unit.py`: the field model of record, geometry
  40d83d41), 17.66 x 11.91 mm, both stages with J1 (U.FL, Hirose U.FL-R-SMT-1(10)), 15 parts (Q5, U8, C501-C510,
  R501-R502, J1; refs, values and pad nets of `units/pa_block.json`, in `design.py`). `gen_board.py` places it whole with
  `pa_unit.place(board, (72.0, 94.3), 270)` (board (32.0, 54.3), turned a quarter clockwise), no edits inside it: the
  19 copper polygons, 24 vias and 15 footprints as the model has them. RF input SAW_OUT, DRV_TRIM and VG_PA on its west
  edge, +3V3_PA on its top edge, V_PA on its east edge, J1 at the bottom. Each external net ends at its feed's centre on
  the box edge: a stub as wide as the feed (0.5 / 0.3 / 0.2 mm), 0.3 mm long outside the box, and the routed copper
  beyond it; nothing is added inside the box. A rule area keeps the ground pour out of the box (L1 there is the model's
  copper only; L2 is the plane). Check: `pa_roundtrip.py <board> 72 94.3 270`, RESULT PASS on the routed board (19 / 19
  polygons identical in nm, 24 / 24 vias and 38 pads within 1 nm).

### Area per stage (bounding box of the courtyards / sum of the courtyards, `report.py`)

| Stage | Parts | Box (x0, y0)-(x1, y1) mm | Box mm² | Courtyards mm² |
|---|---|---|---|---|
| 01 reference + PLL | 25 | (0.6, 1.0)-(18.0, 14.5) | 235 | 98 |
| 02 VCO + buffer (can 15.55 x 26.8 mm, LO line parts) | 44 | (1.8, 16.2)-(15.4, 45.9) | 406 | 125 |
| 03 IF modulator (with the mixer) | 8 | (3.0, 46.6)-(22.1, 55.4) | 167 | 103 |
| 04 SAWs | 2 | (9.6, 56.2)-(15.4, 60.4) | 24 | 12 |
| 05 PA block + J1 | 2 | (26.0, 45.4)-(38.0, 63.9) | 224 | 232 |
| 06 power + bias | 74 | spread over the board | | 492 |
| 07 MCU + J5 pads | 12 | (21.2, 1.3)-(36.8, 22.9) | 336 | 155 |

## Floor plan and signal flow

The owner's floor plan (`floorplan_owner2.webp`, 20 December 2026: "push VCO, Mixer, PA, bias and 8.6V
counterclockwise, and get the top left corner for the PLL"), made in `placement.py` (docstring):

- top row: the PLL unit in the top-left corner, turned half a turn (VTUNE and the RF input on its south side over the
  can, the digital pins north); the MCU U6 top middle with the J5 pads; U2 (+3.3 V RF) top right, the cell pads J3
  below it;
- left middle: the VCO can directly below the PLL, turned a quarter clockwise (tank and the varactor feed R204 at the
  top under the loop filter, the LO stage at the bottom); U3 (the VCO's LDO) turned a quarter anticlockwise inside the
  can (owner) so that the can is 15.55 mm wide; its east wall is set by the tank's 3 mm keep-clear round L1 (PRD 02
  §3.1);
- bottom left: the LO line down through C218 into the mixer's LO pin 10, the PLL tap R213 on its west side; the mixer
  MX1 with the IF chain east to the IF buffer U10; the SAWs under the mixer running east to the PA block;
- bottom middle: the PA block with J1; bottom right: the shunt R609 / R610 and current sense U14 at the block's V_PA
  corner, the V_PA divider, the VP LDO U7;
- right middle: the V_PA converter U9 with L601 on its east side (board edge), the cell input north, the output
  capacitors, L602 and D2 south;
- the centre left open for the MCU's lines; the gate buffer U12 with its feedback and filter in the corridor between the
  can and the MCU's bottom lines.

**VTUNE and RF_FB (owner's priorities).** VTUNE runs from the loop filter's R108 straight down into R204 (8.0 mm with
the link to C113). RF_FB runs from R213 west to the board edge, up outside the can's west wall and into the PLL's RF
input termination R109 and coupling capacitor C114 on the PLL's west side; RFINA runs from U1's pin 6 under the body
(between the pad rows, beside the +2.8 V link) to C114 (owner: "C114 is on the left of the chip and RFINA is under the
chip"). No jumper over RF_FB, no crossing with VTUNE.

**Converters (PRD 06 §5).** Both TPS63070 converters have their switching side away from the VCO can and the PLL
(`report.py`): U2's inductor L603 on its east side, 29.5 mm from the can and 27.9 mm from the PLL; U9's inductor L601 on
its east side at the board edge, 30.3 mm from the can and 36.0 mm from the PLL.

## Power tree

- +3V3_RF from **U2, TI TPS63070RNMR** in power-save mode (PS/SYNC to V_CELL through R621, 100 kohm), L603 1.5 µH,
  C616/C617 10 µF + C628 100 nF in, C630-C633 4 x 22 µF out, C629 VAUX, divider R615/R620 = 316k/100k 1 % (Panasonic
  ERJ-2RKF3163X / ERJ-2RKF1003X, PRD 06; 3.328 V), post-filter L604/C618. It feeds the MCU LDO U5 and, down between U5's
  pad rows beside the VRM lines, the jumper RJ1; after RJ1 (net +3V3_IF) RJ4 (+3V3_PA: the PA unit's +3.3 V feed, and
  through RJ11 the current sense U14) and RJ14 (+3V3_VCO: the PLL LDO U4, the IF buffer U10 and the VCO can).
- V_PA from U9 (TPS63070RNMR) in power save (PS/SYNC to V_CELL through R623, 100 kohm, item 26): divider R601/R602 =
  100k/10.2k 0.1 % thin film 0603 (Vishay TNPW0603100KBEEA / TNPW060310K2BEEA), 8.643 V; post-filter L602 / C610.
- +5V0_VP from U7 (from V_PA_F) through RJ10 to the gate buffer U12 and the PLL's VP filter R102 (+5V0_VP_B): not yet
  connected, see "Open connections".

## Zero-ohm jumpers and crossing places

All bridges are stocked parts with a parts-log row and a screenshot (`00_system/parts_live_check.md`): Yageo
RC1206JR-070RL and RC0603JR-070RL (findchips.com, 19 December 2026). `report.py` lists what passes each pad gap.

| Part | Net in / out | Nets in its pad gap | Purpose |
|---|---|---|---|
| RJ1, 1206 | +3V3_RF -> +3V3_IF | VRM_PG, VRM_EN | +3.3 V from U2 / U5 to the IF, PLL and PA side |
| RJ14, 1206 | +3V3_IF -> +3V3_VCO | VG_TRIM, DRV_TRIM, VPA_SENSE, STREAM, IDQ_SENSE | +3.3 V west of the MCU's bottom lines (U4, U10, the can) |
| RJ4, 1206 | +3V3_IF -> +3V3_PA | IDQ_SENSE, VPA_SENSE | +3.3 V to the PA unit's +3.3 V feed |
| RJ11, 1206 | +3V3_PA -> +3V3_PA_B | IDQ_SENSE, VPA_SENSE | U14's supply |
| RJ8, 1206 | VCELL_SENSE -> VCELL_SENSE_B | VRM_PG, VRM_EN, +3V3_RF | the cell-voltage sense to its divider at the cell input |
| RJ9, 1206 | STREAM -> STREAM_B | VG_TRIM, DRV_TRIM, VPA_SENSE | STREAM west to U10 |
| RJ3, 1206 | VG_FINAL -> VG_PA | SAW_OUT | the gate bias into the PA block's west edge, over the RF input |
| RJ7, 0603 | PLL_CLK -> PLL_CLK_B | REF_MCU | PLL_CLK over REF_MCU (PH0) so that REF_MCU reaches R105 first |
| RJ12, 0603 | V_PA_F -> V_PA_FK | V_PA | U14's Kelvin line to the shunt's V_PA_F end |
| RJ10, 1206 | +5V0_VP -> +5V0_VP_B | (not routed) | +5.0 V VP to U12 and R102 |
| R623, 0603 100k | V_CELL -> VRM_PS | VRM_ENI | U9's PS/SYNC pull-up; U9's enable passes between its pads |
| R105, 0603 0 ohm | REF_26M -> REF_MCU | +2V8_SYN | inside the PLL unit |

Inside stages: C208/C213 (+2V8_VCO in the can), L701 (+2V8_DIG at the MCU); R602 has V_PA_RAW between its pads.

## Dangling tracks and vias

- `track_dangling`, `via_dangling` and `isolated_copper` are DRC **errors** (`gen_schematic.py`). Board now: none;
  `report.py`: track ends touching nothing **0**.

## Routing

**Rigid units** (`units.py`: a moved block keeps its routing). The PLL (01), the VCO can (02), the mixer and IF chain
(03), the MCU with J5 and U5 (07) and the +3.3 V converter U2 with its filter (06) are units. Each takes its footprints
and the tracks of its internal nets from the last build in which every stage was routed inside, commit 35890e7
(`units/copper_35890e7.json`, written by `extract_units.py`), under one rotation and translation (`units.UNITS`). Parts
taken out of a unit and placed on their own (`units.TAKEN_OUT`): R608 (VRM_PG pull-up, east of the MCU: owner's rule
below), U10 (turned for its STREAM pin), C114 / R109 (the PLL's RF input on its west side), U3 / C219 / C220 (turned in
the can); the unit tracks left with a free end at their former pads are pruned (`routing.lay_units`).

**Low-priority nets (owner, 20 December 2026).** A pull-up, status, enable, sense or slow-control net never detours to
block other nets; it takes a 0 ohm bridge over what is in its way. The MCU's lines are drawn as buses
(`routing.bus`, 0.16 mm at 0.33 mm pitch) so that each keeps its place: the left pins (PLL lines, REF_MCU) west, north
beside the PLL and west along the top edge into the PLL's north pin row; the bottom pins at 45 degrees south-west and down
west of C706, peeling off in order (VCELL_SENSE east through RJ8, then IDQ_SENSE and VPA_SENSE east through RJ4 / RJ11,
STREAM west through RJ9, VG_TRIM into U12, DRV_TRIM on to the PA block); the VRM lines east past R608, down between U5's
pad rows beside +3V3_RF, through RJ8 and RJ1 to U9.

`routing.py`: then the drawn rails (`trunks()`), the RF lines, ground vias and the A* router for everything else.
Keep-outs: the tank (3 mm, PRD 02 §3.1), the PA block, the can's wall (only GND and +3V3_VCO cross it), the bridge
gaps (their nets only), each converter's switch-node gap, the area under the ICs' bodies (their listed nets only).

### MCU pins set by the layout (STM32U545CETxQ, ST pin data `STM32U545CETxQ.xml`)

| Signal | Pin | Note |
|---|---|---|
| MUXOUT, PLL_LE, PLL_DATA | 2, 3, 4 (PC13-PC15) | GPIO |
| REF_MCU | 5 (PH0) | HSE bypass input |
| PLL_CLK | 6 (PH1) | GPIO (PH1 free with the HSE in bypass) |
| VG_TRIM, DRV_TRIM | 14, 15 (PA4, PA5) | DAC1 channels 1 and 2 |
| VPA_SENSE | 16 (PA6) | ADC1_IN11 |
| STREAM | 17 (PA7) | SPI1 MOSI |
| IDQ_SENSE | 18 (PB0) | ADC1_IN15 |
| VCELL_SENSE | 19 (PB1) | ADC1_IN16 |
| VRM_PG, VRM_EN | 29, 30 (PA8, PA9) | GPIO input, GPIO output |
| BOOT0 | 44 (PH3-BOOT0) | tied to ground (boot from flash) |
| J5 pads | 1 +2V8_DIG, 2 GND, 3 VID_READY, 4 UART_RX, 5 UART_TX, 6 VID_MOSI, 7 VID_MISO, 8 VID_CLK, 9 VID_CS, 10 SWCLK, 11 SWDIO | unchanged |

Pins 10-13, 26-28, 31-33 are free.

## Ground plane

- No track on L2 (`report.py`: 0). L2 is one ground zone, 3208 mm² filled.
- 220 vias, all ground: a via at every ground pad (fixed places, `GND_VIA_AT`, where the neighbours leave no room),
  fences along the 50 ohm line, the can fence, stitching every 2.5 mm.
- L1 is poured with ground (clearance 0.25 mm, minimum width 0.3 mm; the ground pads in `FULL_PADS` joined solid),
  except at the tank and inside the PA block.

## Checks (`build/drc.rpt`, `build/drc.json`, `build/erc.rpt`)

- DRC with schematic parity: 2 unconnected items (+5V0_VP_B), parity 0. Errors: only the PA model's, below.
  Warnings: 139 silkscreen over copper, and the model's.
- Known DRC exceptions, all inside the PA unit (the field model's copper as it is; changing them changes the field
  geometry; flagged for the owner, not fixed): errors: 8 via diameter (0.40 / 0.50 mm against 0.60: the source pads'
  six at 0.50, U8 paddle's two outer at 0.40) and the same 8 vias' annular ring (0.10 / 0.05 mm against 0.15); 1
  courtyard overlap (J1's library courtyard over C504's body). Warnings: 9 hole-to-hole (0.05 mm between U8's paddle
  vias, 0.20 mm in the source and C_DEC / C_BYP via rows, against 0.25) and 5 connection width (0.0995 mm between the
  source-pad vias, 0.079 mm at the C_DEC / C_BYP row's end via, against 0.1524). The board adds no violation of its own.
- ERC: **0** errors, 0 warnings.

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
| PA_C0402, PA_R0402, EPC2038_45, GRF2013_DFN6 | the PA unit's parts | copies of the unit's footprints (`pa_unit_footprints`) so that the schematic's links resolve; the board takes the instances from the unit, whose pads are the model's copper under each part (they differ part to part) |
| PADS_CELL_2x3mm, PADS_1x11_P1.27mm | cell pads J3, J5 | wire / pogo pads, no part |

## Open connections (2; `pictures/open_routed.png`)

| Net | Open | Why |
|---|---|---|
| +5V0_VP_B | RJ10 (bias, bottom right) to the gate buffer's supply (U12 / C624, west corridor) | fewest crossings found (least-crossing search, RF lines and RF parts closed): V_PA_F, V_PA, IDQ_SENSE + VPA_SENSE, +3V3_PA, DRV_TRIM, VG_FINAL: 5 to 6 bridges; the V_PA crossing has no room for a bridge beside RJ12 and the PA box |
| +5V0_VP_B | to R102, the PLL's VP filter in the PLL's north-west corner | the corner is closed by RF_FB / C114 / RFINA (south; no jumper over RF_FB, owner), U1 and the PLL lines (MUXOUT, LE, DATA, CLK_B) dropping from the board's top edge into U1's north pins. Fewest crossings without RF_FB: those four lines, PLL_CLK twice, +2V8_SYN, +3V3_VCO, STREAM_B, VG_FB (about 8 bridges); with one bridge over RF_FB's 3.6 mm stub west of C114: that one plus +3V3_VCO, STREAM_B, VG_FB |

The owner decides (open in BACKLOG #6): a bridge over RF_FB's stub, a different VP feed for the PLL, or the bridge chains.

### Before and after (the round of 20 December 2026)

Before (commit 0b1bfde, previous floor plan): 23 open connections. MUXOUT, PLL_LE, PLL_DATA, PLL_CLK, REF_MCU (blocked by
VRM_PG, a status line routed 98 mm round the MCU); +5V0_VP to R102 (the MCU-PLL lines); +3V3_VCO to U3 pin 1 (the VCO
unit's +2V8_VCO copper); STREAM (the DAC lines); DRV_TRIM, V_PA, VG_FINAL to PA1; IDQ_SENSE, VPA_SENSE, VRM_TRIM, VRM_EN,
VG_TRIM, VCELL_SENSE (VRM_PG); +5V0_VP to U12, VRM_ENI, VPA_SENSE, VG_BUF, V_PA_F, V_PA (inside the bias). Detours over 2x
the pad tree: +3V3_RF 2.72x (the top-edge lane), VRM_PG 2.44x.

After (this board): R608 out of the MCU unit east of the MCU, the VRM lines down between U5's pad rows (no detour);
every crossing on a bridge (table above); U3 turned with its supply routed in the can; 2 open connections (+5V0_VP_B,
above); no detour over 2x (`report.py`).

## Deviations from the PRDs made for the layout

- REF_EXT (U.FL J2 and the select resistor R106 of PRD 01 §1/§3.1) removed: the connector and its line took the space
  the PLL needs; R104 (series 100 ohm) stays.
- BOOT0 tied straight to ground (no 10 kohm), MCU VDDA 1 µF dropped (100 nF kept). C709 (VDD11) sits at L701 with
  C708, not at pin 46; pin 46 is reached by the VDD11 run under the body (to be checked against DS14216).
- MCU pin assignment made here (PRD 07 has none, 07-DAT-1): see "MCU pins set by the layout"; video SPI on SPI3
  (PA15, PB3, PB4, PB5), UART PB6/PB7, SWD PA13/PA14.
- Tag-Connect footprint removed; SWD is on the J5 pads with the video SPI and the UART (NRST is not on J5).
- The +3.3 V rail is split by 0 ohm bridges into +3V3_RF / +3V3_IF / +3V3_VCO / +3V3_PA / +3V3_PA_B, and
  +5V0_VP / +5V0_VP_B, STREAM / STREAM_B, PLL_CLK / PLL_CLK_B, VCELL_SENSE / VCELL_SENSE_B, VG_FINAL / VG_PA, V_PA_F /
  V_PA_FK (the same node through 0 ohm).
- C611 (U14's decoupling) on +3V3_PA_B, at U14.
