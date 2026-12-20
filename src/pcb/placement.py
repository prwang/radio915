"""Placement of the TX915 front end: reference -> (x, y, rotation in degrees), board coordinates in mm with the origin at
the top-left corner of the board outline, y down (KiCad's convention). Floor plan: the owner's (20 December 2026,
`floorplan_owner2.webp`). The PLL, VCO, mixer / IF, MCU and U2 blocks are rigid units (`units.py`): their positions come from
the routed first layout under one rotation and translation each.

- top row: the PLL unit in the top-left corner, turned half a turn (loop filter output VTUNE and the RF input on its south
  side over the can, the digital pins north, the reference east); the MCU U6 top middle with the J5 pads at the top edge;
  the +3.3 V RF converter U2 at the top right, the cell pads J3 below it;
- left middle: the VCO can directly below the PLL, turned a quarter clockwise (tank and the varactor feed R204 at the top,
  the LO stage at the bottom); VTUNE from R108 straight down into R204;
- bottom left: the LO line down out of the can through C218 (the PLL tap R213 beside it) into the mixer's LO pin 10; the
  mixer MX1 with the IF chain east to the IF buffer U10; the SAWs FL1, FL2 under the mixer running east to the PA block;
- bottom middle: the PA block (17.66 x 11.91 mm with J1), turned a quarter clockwise: RF input and the gate / driver
  pads on its west edge, +3.3 V on its top edge, V_PA at its north-east corner, J1 at the bottom edge;
- right middle: the V_PA converter U9 with L601 on its east side (the board edge, away from the PLL and the can), the cell
  input on its north side, V_PA_RAW and its capacitors, L602 and D2 south of it;
- bottom right: the shunt and current sense U14 at the PA block's V_PA corner, the VP LDO U7, the gate buffer U12;
- centre: open for the MCU's lines down to the bias and the converter.
"""

BOARD_W, BOARD_H = 52.0, 63.9

MX = (7.69, 51.0)                # mixer centre: LO pin 10 at (x - 2.54, y - 2.855), RF pin 5 at (x + 2.54, y + 2.855)
PA_C = (32.0, 54.3)              # PA block centre (17.66 x 11.91 mm, both stages with J1), turned a quarter clockwise:
                                 # 11.91 mm wide, 17.66 mm tall, the RF input and the gate / driver pads on its west edge,
                                 # +3.3 V on its top edge, V_PA at its north-east corner, J1 at the bottom
CAN = (1.45, 15.9, 17.0, 42.7)    # VCO shield can outline (x0, y0, x1, y1), round the VCO unit's copper

PLACE = {
    # --- LO drop under the can, the PLL tap R213 beside it; RJ2 brings +3.3 V into the can's bottom, RF_FB between its pads
    # --- inside the can: the VCO's LDO U3 turned a quarter anticlockwise (owner: U3 set the can's width), its +3.3 V
    # pins north, +2.8 V out at its south-east corner; the east wall as close as the tank's 3 mm keep-clear allows ------
    "U3": (13.7, 38.9, 270),
    "C219": (11.35, 38.6, 90),
    "C220": (13.9, 41.9, 0),
    "C218": (5.15, 44.9, 270),
    "R213": (3.55, 44.9, 90),
    "RJ2": (14.35, 45.15, 90),
    "RJ1": (36.26, 26.35, 0),
    # --- SAWs under the mixer, running east to the PA block's RF input; RJ3 takes VG_FINAL over it ---------------------
    "FL1": (10.83, 57.6, 270),     # input pad 1 straight under the mixer's RF pin 5
    "FL2": (14.2, 59.0, 270),
    "PA1": (PA_C[0], PA_C[1], 270),
    "J1": (PA_C[0] - 1.175, PA_C[1] + 7.740, 270),   # J1_AT of gen_footprints.py, turned with the block
    "RJ3": (PA_C[0] - 7.4, PA_C[1] - 6.179, 270),
    "RJ4": (33.0, 34.87, 270),
    # --- IF buffer U10 at the end of the IF chain, turned half a turn: STREAM_B on its east side -----------------------
    "U10": (20.6, 49.7, 180),
    "C301": (16.6, 49.4, 180),
    "C302": (16.6, 50.5, 180),
    "RJ9": (24.08, 33.0, 180),
    "RJ14": (24.41, 29.0, 0),
    # --- PLL's LDO at the PLL's south-east corner -------------------------------------------------------------------
    "U4": (20.0, 16.2, 90),
    # --- the PLL's RF input coupling C114 and termination R109 on the PLL's west side, RFINA under U1's body (owner) ----
    "C114": (4.5, 7.5, 0),
    "R109": (3.0, 7.0, 90),
    "C620": (19.6, 13.4, 0),
    "C619": (20.0, 19.0, 0),
    "RJ7": (19.1, 6.5, 0),
    # --- VRM_PG pull-up, out of the MCU unit: east of the MCU's right pins ------------------------------------------
    "R608": (34.25, 13.0, 90),
    # --- cell pads; the cell-voltage divider west of them -------------------------------------------------------------
    "J3": (48.4, 21.0, 180),
    "RJ8": (36.26, 23.75, 0),
    "R613": (43.5, 24.4, 0),
    "R614": (43.5, 25.8, 0),
    "C615": (43.5, 27.2, 0),
    # --- V_PA converter U9 at the right edge below the cell pads: the cell input on its north side, L601 east (the board
    # edge, away from the PLL and the can), V_PA_RAW and the feedback south, PS / PG / VAUX west ---------------------
    "U9": (44.0, 33.0, 0),
    "L601": (49.6, 33.0, 270),
    "C601": (46.4, 28.8, 0),
    "C602": (50.2, 26.0, 90),
    "C603": (45.8, 30.3, 0),
    "C604": (41.0, 34.0, 180),
    "R607": (39.7, 30.1, 0),
    "R605": (42.9, 29.3, 270),
    "R606": (40.21, 31.6, 270),
    "R623": (41.5, 30.1, 270),
    "R601": (40.6, 35.6, 180),
    "R602": (40.6, 37.2, 0),
    "C605": (43.4, 39.6, 90),
    "C606": (45.8, 39.6, 90),
    "C607": (48.2, 39.6, 90),
    "C608": (50.6, 39.6, 90),
    "L602": (45.0, 44.0, 0),
    "D2": (49.4, 44.0, 0),
    "C610": (46.8, 51.3, 90),
    # --- bias, bottom right of the PA block: shunt and current sense at the block's V_PA corner, the VP LDO, the gate
    # buffer and its filter ---------------------------------------------------------------------------------------------
    "R609": (42.5, 50.0, 180),
    "R610": (42.5, 52.1, 180),
    "U14": (42.5, 47.0, 0),
    "C611": (45.1, 47.8, 90),
    "RJ11": (38.47, 40.0, 0),
    "RJ12": (39.9, 50.3, 90),
    "R611": (38.6, 48.9, 90),
    "R612": (35.6, 35.75, 270),
    "C614": (36.6, 35.75, 270),
    "U7": (48.2, 55.4, 180),
    "C612": (51.1, 55.4, 90),
    "C613": (46.4, 58.4, 0),
    "RJ10": (43.0, 57.2, 90),
    "U12": (21.4, 41.5, 180),
    "C624": (19.1, 38.7, 90),
    "R616": (21.6, 37.9, 180),
    "R617": (19.7, 36.8, 0),
    "R618": (23.1, 44.4, 270),
    "R622": (23.15, 38.7, 90),
    "C625": (20.6, 44.4, 90),
    "R619": (19.35, 44.4, 90),
}

# stage blocks moved as rigid routed units (units.py): their parts sit where the unit's transform puts them
import units  # noqa: E402

PLACE.update(units.unit_place())
