# TX915 front end: initial KiCad layout (all stages except the PA)

One board, all parts on the top side, signal copper on L1 only, L2 a solid ground plane.
KiCad 10.0.9. The project is generated: `design.py` (parts, pins and nets, named as in the PRDs) and `placement.py` are
the sources; `build.sh` makes the schematic, the board and the checks from them.

**Status: placement done, routing not closed. 65 connections (67 DRC unconnected items) have no L1 path.**
Apart from those, DRC has no errors, and the schematic-parity check reports 0 issues. The open connections and their
causes are listed below.

## Files

| File | What |
|---|---|
| `design.py` | parts, values, part numbers, pins and nets (156 parts incl. the PA block, 88 nets) |
| `placement.py` | position and rotation of every part, with the floor plan in its docstring |
| `gen_footprints.py` | project footprint library `tx915.pretty` (sources below) |
| `gen_schematic.py` | `tx915.kicad_sym`, `tx915_frontend.kicad_sch` (one A0 sheet; every pin on a stub with a global label), `.kicad_pro` (rules, net classes), library tables |
| `gen_board.py`, `routing.py`, `astar.c` | board: outline, footprints, the drawn 50 ohm lines and +3.0 V RF trunk, ground vias, L1 router, pours, fences |
| `report.py` | the figures of this file (area, stages, vias, L2, crossings) |
| `render.py` | pictures with kicad-cli |
| `pictures/` | `top_copper_silk.png` (L1, silk, fab), `l2_ground.png`, `render_3d_top.png` (no 3D models installed: bare board) |

Build: `./build.sh` (about 3 minutes). It needs `~/opt/ngsolve-venv` for the footprints only.

## Board

- Outline 90.0 x 53.0 mm = **4770 mm²**. The outline is not minimised: the strip under the RF line and the corner
  under the PLL are empty (about 900 mm²), so the occupied area is closer to 3900 mm².
- Stack-up as PRD 00: L1, 0.762 mm laminate (Dk 2.65), L2 ground; 0.832 mm thick.
- Rules: 0.1524 mm (6 mil) minimum track and clearance; via 0.3 mm drill, 0.6 mm pad (PRD 00 §2); copper to edge 0.3 mm.
  Net classes: Default 0.2 mm, PWR 0.4 mm, RF 2.08 mm (50 ohm: LO_M, LO_OUT, LO_MX, RF_MIX, SAW_MID, SAW_OUT, ANT,
  RF_FB). Router widths per net in `routing.py` (V_CELL 0.8, V_PA 0.5, rails 0.3 to 0.4, 0.2 at the MCU and PLL pins).
- Antenna connector: **U.FL** (Hirose U.FL-R-SMT-1(10)), J1 at the right edge after the PA block.

### Area per stage (bounding box of the courtyards / sum of the courtyards)

| Stage | Parts | Box (x0, y0)-(x1, y1) mm | Box mm² | Courtyards mm² |
|---|---|---|---|---|
| 01 reference + PLL | 25 | (17.8, 19.9)-(35.2, 33.6) | 238 | 96 |
| 02 VCO + buffer (can 26.8 x 15 mm, LO line parts) | 45 | (10.9, 6.9)-(41.7, 29.6) | 701 | 135 |
| 03 IF modulator | 8 | (38.3, 29.8)-(60.0, 38.6) | 190 | 103 |
| 04 SAWs | 2 | (50.6, 37.9)-(57.4, 40.3) | 16 | 12 |
| 05 PA block (keep-out) + J1 | 2 | 15 x 15 mm block | **225** | 247 |
| 06 power + bias, power region only (x > 44 mm) | 59 | (58.2, 0.6)-(89.3, 35.7) | 1094 | 350 (all of 06) |
| 07 MCU + J5 pads | 12 | (43.6, 1.1)-(58.8, 20.3) | 292 | 155 |

Stage 06 also has the LDOs placed at their loads (U3 in the VCO can, U4 at the PLL, U5 at the MCU).

## Floor plan and signal flow

The 50 ohm chain is one line: VCO in its can (top left) -> LO line down (C218 DC block, R213 PLL tap, RJ1) to the
mixer's LO pin -> RF_MIX right -> FL1 -> FL2 -> PA block (RF in at the middle of its left edge) -> 50 ohm out at its
right edge -> J1. On one copper layer this line, with the PA block and J1 at the edge, cuts the board in two:

- left of the LO line / below the can: PLL U1 with loop filter, TCXO Y1, PLL LDO U4;
- right of it / above the RF line: MCU U6 (J5 pads at the top edge), IF modulator U10 beside the mixer, power region
  (cell pads J3, VRM U9, buck U2, VP LDO U7, V_PA filter, current sense U14, dividers) and the PA bias (U12, U13, U15)
  at the PA block's left edge, where the DC pads are: V_PA top-left; +3.0 V RF, VG_FINAL, DRV_TRIM_G on the left edge
  above the RF input.

A net crosses the LO line only between the pads of a part in the line (C218 1206, RJ1 0805) or under the mixer body
(the 3.3 mm between its pad rows, reserved for the PLL lines and the IF). The +3.0 V RF trunk is drawn along the top and
left board edges, round the VCO can, to U3 and U4. The VRM and the buck are more than 20 mm from the can and the PLL.
The tank loop L1 has a 3 mm keep-out and no pour; the VCO can is drawn (silk, fab) with a via fence. The tank is 30 mm
and the loop filter about 12 mm from the MCU; the 78 Mbit/s STREAM line leaves the MCU on the side away from both.

## Zero-ohm jumpers and crossing places

| Part | Carries | Over | Why |
|---|---|---|---|
| RJ1, 0 ohm 0805 (Yageo RC0805JR-070RL) | LO line (LO_OUT -> LO_MX) | +5V0_VP | the 5 V VP supply (U7, right side) to the PLL's VP filter R102 (left side) |
| C218, 100 pF 1206 (DC block) | LO line | (free) | crossing place kept for a second rail |
| R108, 3.6 kohm 0603 (loop filter R3) | CP -> VTUNE | RF_FB | the PLL feedback reaches RFIN past the loop filter |
| C605 1206, C617 0805 (router's choice) | their own nets | VRM_FB, BUCK_VSET | tracks between the pads of a capacitor |

**1 zero-ohm jumper** so far. Closing the routing needs more (below).

## Ground plane

- No track on L2 (`report.py`: 0). L2 is one ground zone, 4628 mm² filled.
- 535 vias, all ground: a via at every ground pad (4 pads have none: C115.2, L1.2, C704.2, C710.2; they reach ground
  through the L1 pour), fences along the 50 ohm lines (19), the can fence (35), stitching every 2.5 mm (358).
- L1 is poured with ground (clearance 0.25 mm), except at the tank and inside the PA block.

## Checks (`build/drc.rpt`, `build/erc.rpt`)

- DRC with schematic parity: **0 errors except 67 unconnected items**; parity 0. Warnings: 156 silkscreen over copper
  (reference texts; silk is not cleaned up), 11 connection width (diagonal track ends that meet a pad or a pour neck
  narrower than 0.1524 mm), 1 dangling track (the end of the drawn +3.0 V RF trunk).
- ERC: 1 warning, U6 pin 44 (BOOT0, bidirectional) tied to ground, which has a power flag. BOOT0 is tied directly to
  ground (boot from flash); the PRD's 10 kohm pull-down was left out for routing room.

## Footprints

Standard KiCad libraries where they exist (passives, SOT, TSSOP-16, LQFP-48, SOD-523, U.FL, inductors). Project
library `tx915.pretty`, made by `gen_footprints.py`:

| Footprint | Part | Source |
|---|---|---|
| VCO_TANK_LOOP | printed tank L1 (6.99 nH) | `src/prototypes/results/vco_tank.json`, `meander_inductor.loop_pts`; net tie |
| MiniCircuits_DZ885 | MCA1-24LH+ | Mini-Circuits case DZ885-2 (datasheet M151777 rev. B, suggested layout PL-288) |
| RFM_SM2016-4 | SF2098H | RFM SM2016-4 pad figure; the pad size labels read from the drawing, to be confirmed |
| TI_RNM0015A_VQFN-HR-15 | TPS63070 | TI SLVSC58B p. 40 land pattern, pad positions read from the drawing at scale |
| TI_DGR0008A_HVSSOP-8 | TPS62842 | TI SLVSEC6D p. 43 land pattern (KiCad's HVSSOP-8 has 0.15 mm pad gaps) |
| PA_BLOCK_15x15 | PA keep-out | this layout: pads where the PA's interfaces cross its edge |
| PADS_CELL_2x3mm, PADS_1x11_P1.27mm | cell pads J3, J5 | wire / pogo pads, no part |

## Unrouted connections (65) and their causes

From `diagnose()` in `routing.py`: the first relaxation under which the A* finds a path.

- **MCU fan-out against the rails (about 30).** The MCU sends nets out of all four sides (J5 up; PLL lines, REF_MCU
  and MUXOUT left and down to the mixer passage; STREAM and the DACs down; VRM and sense lines right). +5V0_VP (U7 ->
  RJ1 -> PLL) and +2V8_DIG cross that fan; the router lays the rails first in places and then the MCU lines have no
  way through: PLL_LE/DATA/CLK, MUXOUT, REF_MCU, STREAM, VG_TRIM, DRV_TRIM, IDQ/VPA/VCELL_SENSE, VRM_EN/MODE/TRIM/PG,
  PA_EN, VDD11, SMPS_LX, NRST, J5.2/J5.3.
- **Inside the VCO can (10).** The cascode chain Q1 -> Q4 with L204 and the LO exit splits the can in two halves; the
  +2V8_VCO bias resistors are on one side and the drain choke L202 and its capacitors on the other (+2V8_VCO x 9), and
  VTUNE reaches R204 only across the chain. One jumper inside the can, or the chain placed so that both halves meet at
  one end, is needed.
- **Power region (15).** V_PA_F / V_PA (filter, sense resistor, U14 and U7 cross each other), +3V0_RF to U14 and the
  PA block, the bias block (VG_FB, VG_FINAL, PA_EN_G against +5V0_VP), V_CELL to U2 MODE, VAUX.
- **Local (8).** C115 (RFINB), R103 (REF_OSC), C110 (REF_SEL), C205 (VCO_T), C10 (IF_A): pockets one part wide, each
  fixed by moving one part.

What closing needs, from this work:

1. Every net between the MCU and the left side, and every rail from the power region to the left side, crosses either
   the LO line or the MCU's fan-out. Planned crossing places, not router luck: a column of 0603 jumpers where the
   MCU's lines are spread out (about 6 to 10 jumpers), and the PLL lines laid as a drawn bus through the mixer passage.
2. Better floor plan, found too late to build: the RF chain along the bottom edge (VCO can bottom left, mixer, SAWs,
   PA, J1 in one row), everything else above it. Then only VTUNE, RF_FB and the VCO rail meet the chain, all from the
   same side, and the mixer passage carries the IF; the MCU-to-power lines are then in one region.
3. If the owner allows a few short L2 hops (a 2 mm track on L2 between two vias, under the RF line or the MCU fan),
   the remaining crossings close at the cost of small slots in the plane.

## Deviations from the PRDs made for the layout

- REF_EXT (U.FL J2 and the select resistor R106 of PRD 01 §1/§3.1) removed: the connector and its line took the space
  the PLL needs; R104 (series 100 ohm) stays.
- BOOT0 tied straight to ground (no 10 kohm), MCU VDDA 1 µF dropped (100 nF kept).
- MCU pin assignment made here (PRD 07 has none, 07-DAT-1): PLL bit-bang lines on PC13-PC15 (low-speed pins), MUXOUT
  on PH1, REF on PH0 (HSE bypass), DAC1 PA4 = VG_TRIM, DAC2 PA5 = DRV_TRIM, STREAM PA7 (SPI1 MOSI), sense on PA6, PB0,
  PB1 (ADC), VRM_TRIM PA8 (TIM1_CH1), video SPI on SPI3 (PA15, PB3, PB4, PB5), UART PB6/PB7, SWD PA13/PA14.
- Tag-Connect footprint removed; SWD is on the J5 pads with the video SPI and the UART (NRST is not on J5).
- C218 (LO DC block) is a 1206 so that its pad gap can carry a crossing.
