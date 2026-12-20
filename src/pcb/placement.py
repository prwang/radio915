"""Placement of the TX915 front end: reference -> (x, y, rotation in degrees), board coordinates in mm with the origin at
the top-left corner of the board outline, y down (KiCad's convention). Floor plan: the owner's re-floorplan
(19 December 2026, `floorplan_owner.webp`: the RF chain down the left side, the PLL and the converter / bias reaching the
MCU without crossing it). The VCO, PLL, mixer / IF, MCU and U2 blocks are rigid units (`units.py`): their positions
come from the routed first layout under one rotation and translation each.

- left column, top to bottom: the VCO can (stage 02) turned a quarter clockwise, tank at the top, the LO stage at the
  bottom; the LO line straight down out of the can through C218 (DC block, the PLL tap R213 beside it) into the mixer's
  LO pin 10; the mixer MX1 with the IF chain running east to the IF modulator U10; the SAWs FL2, FL1 under the mixer;
  the PA block (15 x 15 mm keep-out, turned a quarter clockwise: RF in on its top edge, the DC pads and V_PA on its
  east edge, J1 inside it at its output) at the bottom left;
- top: the MCU U6 with the J5 pads at the top edge, the +3.3 V RF converter U2 at the top right; the cell pads J3 at
  the right edge below it with the cell-voltage divider;
- middle: the PLL, loop filter and reference (stage 01) with its LDO U4, turned a quarter anticlockwise (VTUNE and the
  RF input west, the digital pins east), below the MCU and east of the IF chain;
- bottom: the gate buffer U12 beside the PA block's DC pads, the V_PA shunt, current sense U14, VP LDO U7 and the
  V_PA filter L602 / C610 along the bottom edge, the V_PA converter U9 at the bottom right with its inductor L601 on
  its east side, away from the PLL and the VCO can.
"""

BOARD_W, BOARD_H = 52.0, 63.9

MX = (6.84, 36.4)                # mixer centre: LO pin 10 at (x - 2.54, y - 2.855), RF pin 5 at (x + 2.54, y + 2.855)
PA_C = (9.8, 54.3)              # PA block centre (17.66 x 11.91 mm, both stages with J1), turned a quarter clockwise:
                                 # 11.91 mm wide, 17.66 mm tall, the input stage at the top under FL1 / FL2, J1 at the bottom
CAN = (0.6, 1.3, 17.0, 28.1)     # VCO shield can outline (x0, y0, x1, y1), round the VCO unit's copper
PLL_D = (22.72, -5.48)           # the PLL unit's translation from its former place; its LDO U4 moves with it

PLACE = {
    # --- RF chain: LO drop, mixer (unit), SAWs, PA block with J1 ------------------------------------------------------
    "C218": (4.3, 30.3, 270),
    "R213": (5.8, 30.9, 0),
    # --- +3.3 V RF jumpers below the can: VTUNE and RF_FB pass between their pads ------------------------------------
    "RJ1": (19.0, 30.55, 90),
    "RJ2": (13.5, 30.55, 90),
    "C301": (22.2, 34.85, 0),
    "C302": (22.2, 35.9, 0),
    "FL1": (8.68, 42.0, 180),       # input pad 1 straight under the mixer's RF pin 5
    "FL2": (4.6, 42.0, 180),
    "PA1": (PA_C[0], PA_C[1], 270),
    "J1": (PA_C[0] - 1.175, PA_C[1] + 7.740, 270),   # J1_AT of gen_footprints.py, turned with the block
    # VG_FINAL over the RF input (SAW_OUT) into the block's west edge; +3.3 V to the block's driver pad over DRV_TRIM / VG
    "RJ3": (2.4, PA_C[1] - 6.179, 270),
    "RJ4": (12.8, 42.6, 270),
    # --- PLL's LDO, with the PLL unit ---------------------------------------------------------------------------------
    "U4": (4.4 + PLL_D[0], 49.6 + PLL_D[1], 0),
    "C619": (2.63 + PLL_D[0], 47.33 + PLL_D[1], 0),
    "C620": (7.0 + PLL_D[0], 48.9 + PLL_D[1], 90),
    # --- VRM_PG pull-up, out of the MCU unit: east of the MCU's right pins, its +2.8 V pad on the unit's +2.8 V run, so that
    # the VRM lines from pins 29-31 drop past it and between U5's pad rows to the channel below the MCU
    "R608": (34.25, 13.0, 90),     # on pin 29's line (VRM_PG), its +2.8 V pad beside C701's
    # --- cell pads; the cell-voltage divider below them, reached over VRM_PG / VRM_EN through RJ8 ---------------------
    "J3": (48.4, 21.0, 180),
    "RJ8": (46.57, 26.6, 0),
    "R613": (49.7, 28.3, 180),
    "R614": (49.7, 29.9, 180),
    "C615": (49.7, 31.5, 180),
    # --- the PLL's VP filter R102 (out of the PLL unit, a 1206) at the PLL's east side: the four MCU-PLL lines and
    # REF_MCU pass between its pads; RJ7 takes PLL_CLK over REF_MCU into pin 11 ----------------------------------------
    "R102": (40.4, 29.5, 180),
    "RJ7": (40.73, 38.2, 180),
    # --- IF buffer U10 out of the IF unit, turned half a turn: STREAM_B on its east side from the corridor beside the
    # PLL, its supply pin and decoupling on its south-west side -----------------------------------------------------
    "U10": (21.33, 37.8, 180),
    "C301": (18.55, 39.5, 0),
    "C302": (20.5, 39.5, 0),
    # --- under the PLL (inside VG_TRIM's turn): the gate buffer U12 with its feedback (VG_BUF under the body to R616)
    # and R618; RJ10 brings +5.0 V VP up over the MCU lines; RJ9 takes STREAM north over +3V3_IF, VG_FINAL, DRV_TRIM and
    # IDQ_SENSE; the gate filter's C625 / R619 sit on VG_FINAL beside the PA block's top ------------------------------
    "U12": (27.6, 48.0, 0),
    "C624": (30.9, 46.6, 0),
    "R616": (30.9, 48.0, 0),
    "R617": (32.9, 48.0, 90),
    "R618": (24.6, 47.3, 270),
    "R622": (24.6, 49.4, 90),
    "C625": (16.5, 41.7, 0),
    "R619": (18.6, 41.7, 0),
    "RJ9": (22.2, 50.95, 90),
    "RJ10": (31.0, 51.53, 90),
    "RJ11": (19.4, 52.9, 0),
    "RJ12": (16.85, 58.09, 90),
    # --- south band: VP LDO U7 under RJ10, the V_PA divider, the shunt and current sense U14 beside the PA block's
    # V_PA pad; the V_PA filter and the V_PA converter's output capacitors west of U9 ---------------------------------
    "U7": (31.0, 56.0, 0),
    "C612": (34.0, 53.9, 90),
    "C613": (28.3, 53.35, 180),
    "R611": (23.4, 54.8, 90),
    "R612": (24.6, 54.8, 90),
    "C614": (25.8, 54.8, 90),
    "U14": (20.5, 55.45, 0),
    "C611": (17.4, 51.6, 0),
    "R609": (18.6, 59.0, 90),
    "R610": (21.4, 59.0, 90),
    "C610": (27.0, 60.6, 90),
    "L602": (30.5, 60.6, 0),
    "D2": (34.2, 61.8, 0),
    # --- V_PA converter U9 at the bottom right, turned a quarter clockwise: PG / PS on its north edge, EN and the cell
    # input on its east edge, V_PA_RAW and the feedback on its west edge, the inductor L601 south of it (away from the
    # PLL and the can); R623 (PS/SYNC pull-up) spans VRM_ENI on its way to the EN pin ------------------------------
    "U9": (46.5, 52.6, 270),
    "L601": (46.5, 58.2, 0),
    "C605": (42.3, 57.6, 90),
    "C606": (39.9, 57.6, 90),
    "C607": (37.5, 57.6, 90),
    "C608": (35.1, 58.2, 90),
    "R601": (43.0, 51.9, 0),
    "R602": (43.0, 50.4, 0),
    "C604": (45.4, 49.6, 90),
    "R607": (46.73, 47.8, 270),
    "R623": (49.2, 50.1, 180),
    "R605": (49.71, 51.6, 180),
    "R606": (48.3, 48.09, 90),
    "C603": (49.35, 55.4, 270),
    "C601": (50.95, 56.6, 270),
    "C602": (50.95, 60.3, 270),
}

# stage blocks moved as rigid routed units (units.py): their parts sit where the unit's transform puts them
import units  # noqa: E402

PLACE.update(units.unit_place())
