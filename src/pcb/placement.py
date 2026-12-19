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

BOARD_W, BOARD_H = 52.0, 59.8

MX = (6.84, 36.4)                # mixer centre: LO pin 10 at (x - 2.54, y - 2.855), RF pin 5 at (x + 2.54, y + 2.855)
PA_C = (8.0, 52.1)               # PA block centre (15 x 15 mm), turned a quarter clockwise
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
    "FL1": (11.0, 42.9, 180),
    "FL2": (7.0, 42.9, 180),
    "PA1": (PA_C[0], PA_C[1], 270),
    "J1": (PA_C[0], PA_C[1] + 5.5 - 1.52, 90),
    # --- PLL's LDO, with the PLL unit ---------------------------------------------------------------------------------
    "U4": (4.4 + PLL_D[0], 49.6 + PLL_D[1], 0),
    "C619": (2.63 + PLL_D[0], 47.33 + PLL_D[1], 0),
    "C620": (7.0 + PLL_D[0], 48.9 + PLL_D[1], 90),
    # --- cell pads and the cell-voltage divider, right edge below U2 --------------------------------------------------
    "J3": (48.4, 21.0, 180),
    "R613": (46.3, 25.1, 90),
    "R614": (47.63, 25.05, 90),
    "C615": (48.73, 25.05, 90),
    # --- gate buffer of the final beside the PA block's DC pads ------------------------------------------------------
    "U12": (20.95, 48.78, 0),
    "C624": (20.6, 46.42, 0),
    "R616": (23.65, 48.0, 90),
    "R617": (24.7, 48.0, 90),
    "R618": (17.6, 48.8, 90),
    "C625": (16.9, 51.14, 0),
    "R619": (18.9, 51.14, 0),
    "R622": (23.6, 50.6, 90),
    # --- V_PA shunt, current sense and V_PA divider, bottom middle beside the PA block's V_PA pad ----------------------
    "R609": (17.6, 54.6, 90),
    "R610": (19.6, 54.6, 90),
    "U14": (22.7, 54.9, 0),
    "C611": (22.8, 57.6, 0),
    "R611": (17.6, 52.26, 0),
    "R612": (19.6, 52.27, 0),
    "C614": (21.6, 52.2, 0),
    # --- VP LDO and the V_PA filter along the bottom edge -------------------------------------------------------------
    "U7": (28.6, 52.6, 0),
    "C612": (25.7, 52.0, 90),
    "C613": (31.6, 52.6, 90),
    "C610": (31.4, 57.4, 0),
    "L602": (35.1, 57.4, 0),
    "D2": (39.0, 57.8, 0),
    # --- V_PA converter U9, bottom right, inductor east -------------------------------------------------------------
    "U9": (43.0, 50.4, 0),
    "L601": (47.4, 50.4, 270),
    "C601": (42.4, 46.0, 0),
    "C602": (46.0, 46.0, 0),
    "C603": (43.9, 47.6, 0),
    "C604": (40.2, 50.8, 90),
    "R605": (39.6, 46.4, 0),
    "R606": (39.6, 47.6, 0),
    "R607": (39.6, 45.2, 0),
    "C605": (42.8, 56.6, 90),
    "C606": (45.25, 56.6, 90),
    "C607": (47.7, 56.6, 90),
    "C608": (50.15, 56.6, 90),
    "R601": (40.6, 54.0, 90),
    "R602": (38.9, 54.0, 90),
    "R603": (37.4, 54.0, 90),
    "R604": (36.3, 54.0, 90),
    "C609": (35.2, 54.0, 90),
}

# stage blocks moved as rigid routed units (units.py): their parts sit where the unit's transform puts them
import units  # noqa: E402

PLACE.update(units.unit_place())
