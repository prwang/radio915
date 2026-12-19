"""Placement of the TX915 front end: reference -> (x, y, rotation in degrees), board coordinates in mm with the origin at
the top-left corner of the board outline, y down (KiCad's convention). Floor plan: the owner's narrow board
(19 December 2026, `floorplan_owner.webp`), 52 x 53 mm. The VCO, PLL, mixer / IF, MCU and U2 blocks are rigid
units (`units.py`): their positions come from the routed first layout under one rotation and translation each.

- left column: the VCO can (stage 02) turned a quarter clockwise, tank at the top; below it the LO line runs east along
  the can's bottom (C218, the PLL tap R213, RJ1) to the mixer MX1; below the LO line the PLL, loop filter and reference
  (stage 01) with its LDO U4, turned a quarter anticlockwise;
- top: the MCU U6 with the J5 pads at the top edge, the +3.3 V RF converter U2 at the top right; the cell pads J3 at
  the right edge below it;
- middle: mixer, IF modulator U10, SAWs FL1/FL2 on the RF line (y = 39.4 mm), the gate buffer U12 below the MCU;
- bottom right: the PA block (15 x 15 mm keep-out) with J1 below its output; bottom middle: the V_PA converter U9 and
  its chain (filter, shunt, current sense, VP LDO), the last part of it under the PA block.
- the VRM (U9) is 0.5 mm from the PLL parts and 13.7 mm from the can in this floor plan, short of the 20 mm of
  PRD 01 §3.2 / PRD 06 §5 (`report.py` reports it).
"""

BOARD_W, BOARD_H = 52.0, 53.0

Y_RF = 39.4                      # centre line of the mixer output and the SAWs (the PA block sits 2 mm higher)
MX = (20.4, 34.2)                # mixer centre: LO pin 10 at (x - 2.54, y - 2.855), RF pin 5 at (x + 2.54, y + 2.855)
PA_C = (44.35, 37.4)              # PA block centre (15 x 15 mm)
CAN = (2.0, 1.9, 17.0, 28.7)    # VCO shield can outline (x0, y0, x1, y1)

PLACE = {
    "C301": (31.93, 33.37, 0),
    "C302": (33.9, 33.3, 0),
    # --- RF chain: mixer, SAWs, PA block, antenna connector; the LO line along the bottom of the VCO can to the mixer --
    "FL1": (28.0, 39.1, 0),
    "FL2": (33.2, 39.1, 0),
    "PA1": (PA_C[0], PA_C[1], 0),
    "J1": (PA_C[0] + 5.5 - 1.52, PA_C[1], 180),
    "C218": (8.76, 31.6, 0),
    "R213": (8.79, 33.89, 270),
    "RJ1": (13.56, 31.6, 0),
    # --- IF modulator: right of the mixer, above the RF line -----------------------------------------------------------
    # --- VCO can (stage 02), left column top, turned a quarter clockwise: tank at the top, LO stage at the bottom ------
    # --- PLL, loop filter and reference (stage 01) with the PLL's LDO, left column below the LO line, turned a quarter anticlockwise 
    "U4": (4.4, 49.6, 0),
    "C619": (2.63, 47.33, 0),
    "C620": (7.0, 48.9, 90),
    # --- MCU (stage 07), top middle, J5 pads along the top edge; its LDO U5 --------------------------------------------
    # --- +3.3 V RF converter U2 and its parts, top right; the cell-voltage divider beside it ---------------------------
    "R613": (46.3, 25.1, 90),
    "R614": (47.63, 25.05, 90),
    "C615": (48.73, 25.05, 90),
    # --- gate buffer of the final, above the PA block's left edge ------------------------------------------------------
    "U12": (31.1, 26.6, 0),
    "C624": (31.5, 24.2, 0),
    "R616": (34.46, 25.0, 0),
    "R617": (34.31, 26.1, 0),
    "R618": (34.27, 27.2, 0),
    "C625": (34.17, 28.3, 0),
    "R619": (34.0, 29.4, 0),
    "R622": (28.39, 26.6, 90),
    # --- +8.6 V supply (V_PA converter U9), bottom middle: cell pads, U9 with L601 and its capacitors, V_PA filter, shunt and current sense, VP LDO 
    "J3": (48.4, 21.0, 180),
    "U9": (19.6, 49.4, 90),
    "L601": (20.6, 44.6, 0),
    "C601": (17.1, 45.2, 90),
    "C602": (15.0, 45.2, 90),
    "C603": (16.46, 47.76, 0),
    "C604": (20.95, 52.1, 0),
    "C605": (26.6, 50.0, 270),
    "C606": (29.0, 50.0, 270),
    "C607": (31.4, 50.0, 270),
    "C608": (33.8, 50.0, 270),
    "R601": (22.4, 49.3, 90),
    "R602": (23.45, 51.94, 0),
    "R603": (23.8, 49.7, 90),
    "R604": (24.83, 47.47, 90),
    "C609": (24.86, 49.84, 90),
    "R605": (16.85, 52.1, 0),
    "R606": (18.95, 52.1, 0),
    "R607": (17.0, 49.6, 90),
    "D2": (25.5, 44.6, 0),
    "L602": (36.3, 49.6, 270),
    "C610": (38.6, 50.0, 270),
    "R609": (40.85, 47.1, 90),
    "R610": (42.85, 47.1, 90),
    "U14": (41.9, 50.95, 0),
    "C611": (44.9, 50.4, 90),
    "RJ5": (13.5, 51.15, 0),
    "U7": (31.8, 44.4, 0),
    "C612": (35.78, 46.54, 90),
    "C613": (28.9, 45.2, 90),
    "RJ3": (30.6, 39.05, 90),
    "R611": (44.37, 46.07, 90),
    "R612": (45.4, 46.0, 90),
    "C614": (46.22, 47.99, 90),
}

# stage blocks moved as rigid routed units (units.py): their parts sit where the unit's transform puts them
import units  # noqa: E402

PLACE.update(units.unit_place())
