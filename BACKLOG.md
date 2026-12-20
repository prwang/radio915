# Backlog

Open tasks, numbered. "Now" is being worked on; "Decisions" wait for the owner; "Next" waits in this order. A finished task is deleted here;
its result is in the PRD it names. Numbers are not reused.

Each item is the complete brief of its task: an agent is started with "Do the backlog issue #N" and nothing more (owner, 19 December 2026), so
the item states the goal, the files, the limits and what to report, and `src/CLAUDE.md` applies to every item. The agent updates its item (state,
result, what is left) in the same commit as its work, and deletes it when the task is finished.

## Now

3. **Field steps** of stage 05 and the input stage until every judged row holds in the field: mask, battery-to-RF ≥ 50 % per channel, |Γ| ≤ 0.10 at
   RF_OUT, drive margin, 6 V gate rating, stability, stage 05 inside 12 × 12 mm and the layout rules (PRD 05; the 15 × 15 mm limit for both
   stages was dropped by the owner on 20 December 2026). State: every judged row holds in the field of geometry 40d83d41 (item 25, solve 2;
   `analyse.py` RESULT PASS): 2f −40.6, 3f −70.9, 7f −61.0 dBc; battery-to-RF 52.6 / 52.0 / 52.5 % (V_PA in power save); |Γ| 0.065 / 0.092 / 0.092; drive margin
   +2.20 / +2.67 dB. Left before acceptance: item 5 (adaption at its unknowns cap, remaining error 1.35 tolerances) and item 22 (cap0402_sheet.py
   for the changed capacitor values).
5. **Mesh refinement stops at its unknowns cap** before its two-pass criterion (remaining error 0.8–1.3 tolerances at 3.3–3.6 M unknowns; the
   port-level goals of `field.py` behave the same, 0.95 at 3.34 M). Resolve before acceptance.
6. **Front-end KiCad layout on the owner's floor plan** (branch `frontend-layout`, worktree /home/ubuntu/tx915_frontend, `src/pcb/`).
   Floor plan (owner, 20 December 2026, `src/pcb/floorplan_owner2.webp`): "push VCO, Mixer, PA, bias and 8.6V counterclockwise, and get the
   top left corner for the PLL." As rigid units (internal routing kept): top row the PLL unit (U1, loop filter, TCXO) in the top-left
   corner, the MCU U6 top middle, U2 (+3.3 V) top right; left middle the VCO can directly below the PLL; bottom left the mixer MX1 with the
   IF chain and the SAWs; bottom middle the PA block (both stages with J1, 17.66 x 11.91 mm, turned -90 degrees, FL1 / FL2 above its RF
   input); bottom right of the PA the bias / U7; right middle the 8.6 V converter (U9, L601, switching side facing the board edge, away from
   the PLL and the VCO; report the inductor's distance to the PLL and the can); the centre left open for the MCU's lines down to bias and
   converter. Inside the can, U3 (the VCO's LDO) turned 90 degrees anticlockwise seen from the top (owner: U3 set the can's width), the
   east wall pulled in as far as U3 and the tank's 3 mm keep-clear round L1 allow (PRD 02 section 3.1).
   Priorities (owner): VTUNE as short as possible from the loop filter to the varactor (R204 / D1); LO_OUT is a large signal and may run
   longer. RF_FB (the LO tap R213 to the PLL's RF input) runs up the west side of the can to the PLL with no jumper over it: the RF input's
   coupling capacitor C114 and termination R109 sit on the PLL's west side, RFINA runs from U1's pin 6 under the body (between the pad
   rows) to C114 (owner: "C114 is on the left of the chip and RFINA is under the chip"), so RF_FB does not cross VTUNE.
   Rule (owner): a low-priority net (pull-ups, status, enable, sense, slow control) never detours to block other nets; it takes a 0 ohm
   bridge (1206, 0805 or 0603) over what is in its way, one or two bridges if needed; R608 (VRM_PG pull-up) sits east of the MCU, out of
   the MCU unit. Item 26: no VRM_MODE / VRM_TRIM lines (U9's PS/SYNC tied high).
   Done when: 0 open connections, DRC 0, ERC 0, parity 0, no tracks on L2, no dangling items; every bridge stocked with a parts-log row and
   a screenshot (`src/CLAUDE.md` rule 11); each open connection and long detour (over about 2x the straight distance) of the previous
   board listed in README with its blocking net, before and after; board as small as this allows, size reported; VTUNE, RF_FB and LO
   lengths reported; the open-connection picture posted first, then the routed one (black straight lines pad to pad).
   State (this commit; `src/pcb/README.md` is the record): placement approved by the owner; routed with the PA unit of item 28,
   **52.0 x 63.9 mm**, **2 open connections** (one net, +5V0_VP_B), ERC 0, parity 0, no tracks on L2, no dangling copper, no
   detour over 2x; DRC errors only the PA model's known exceptions (8 via diameter, 8 annular ring, J1 / C504 courtyard; warnings
   9 hole-to-hole, 5 connection width, all inside the unit). VTUNE 8.0 mm, RF_FB 43.6 mm (west side), RFINA 7.5 mm (under U1),
   LO line 8.1 mm; can 15.55 x 26.8 mm. L601 30.3 mm from the can and 36.0 mm from the PLL (L603 29.5 / 27.9 mm). Bridges (all
   RC1206JR-070RL / RC0603JR-070RL, stock-checked, BOM and parts-log rows): RJ1, RJ3, RJ4, RJ7, RJ8, RJ9, RJ10, RJ11, RJ12, RJ14
   (RJ2 dropped, coordinator: it crossed nothing; +3V3_VCO runs from RJ14 into the can).
   Open for the owner, +5V0_VP_B (coordinator: close both with bridges, no U7 move). A least-crossing search (RF lines, RF parts
   and pads closed) gives: RJ10 to U12 crosses V_PA_F, V_PA, IDQ_SENSE + VPA_SENSE, +3V3_PA, DRV_TRIM, VG_FINAL (5 to 6 bridges;
   the V_PA crossing has no room beside RJ12 and the PA box); to R102 the PLL's VP corner is closed by RF_FB / C114 / RFINA (no
   jumper over RF_FB) and by MUXOUT, LE, DATA, CLK_B dropping from the board's top edge into U1, so without RF_FB it is about 8
   bridges (those four lines, PLL_CLK twice, +2V8_SYN, +3V3_VCO, STREAM_B, VG_FB); with one bridge over RF_FB's 3.6 mm stub west
   of C114 it is 4 (that one, +3V3_VCO, STREAM_B, VG_FB). Decide: the bridge over RF_FB's stub, a different VP feed for the PLL,
   or the chains. Pictures (posted): `src/pcb/pictures/open_routed.png`, `pa_unit_on_board.png`; `open_placement.png`.

28. **PA block into KiCad, exact copy of the field model of record** (owner, 20 December 2026: "did the PA integrate, at least is the external
   fanout pad at the right coordinates? how do you do the direct layout interop copy? how do they put the connector and components exactly at
   what we prescribed?"). State: done; merged into `frontend-layout` (item 6): the unit placed with `pa_unit.place(board, (72, 94.3), 270)`, its feeds routed to the interface points, `pa_roundtrip.py` on the routed board RESULT PASS; the model's DRC exceptions below are listed in `src/pcb/README.md` (Checks).
   - `src/pcb/pa_unit.py` writes the unit `src/pcb/units/pa_block.kicad_pcb` from `final_stage.layout()` (geometry key 40d83d41e74b4b93e373),
     in integer nm, frame of today's PA_BLOCK (unit x = model x − 4.311 mm, unit y = 1.175 mm − model y): the 19 F.Cu polygons as filled
     net-assigned copper polygons, clipped to the 17.66 × 11.91 mm box (the field model continues the feeds 10.4 mm beyond it); the 24 vias; 15
     footprints: Q5 EPC2038 (bump lands, die at 45°), U8 GRF2013 (DFN-6 lands of `input_stage.build_b`, 90°), C501–C510 and R501–R502 (CH, C2,
     C3, C4, CB, V_PA bypass, C_BLK, C_BYP, C_DEC, C_IN; R_BIAS, R_EN; values of `final_stage_field_parts.json` and `stage05.yaml`), J1 from KiCad's
     library as it is. Every pad is the model's copper under it, so no pad adds copper. One net per copper polygon (a polygon is one DC node:
     LF joins the drain to V_PA, L_D the driver output to +3.3 V, the tuning traces are ground): PA1's nets SAW_OUT, V_PA, +3V3_PA, VG_PA,
     DRV_TRIM, ANT (the whole output from CB to J1), GND, and inside PA_GATE, PA_VENABLE, PA_RFIN. Table of parts, pad nets and interface
     points: `units/pa_block.json`. The printed inductors are copper of their polygon, not footprints.
   - `src/pcb/pa_roundtrip.py` reads the board back with pcbnew and compares with a fresh `layout()`: RESULT PASS on the unit file and on a copy
     placed by `pa_unit.place()` at PA1's (72, 94.3) mm, rotation 270: 19 / 19 copper polygons identical in nm vertex for vertex, 24 / 24 via
     centres within 1 nm, 38 pads on 15 footprints within 1 nm, every pad inside the copper on its own net, each part's port sheet between the
     copper of its two pads; DRC of the unit board 0 shorts, 0 unconnected. A unit moved by 0.5 µm fails. The field key itself is not
     reproduced, because the unit leaves out the feeds' continuation outside the box.
   - Interface points of the model against today's PA_BLOCK (unit frame, mm, feed centre on the box edge; PA_BLOCK's pads are 0.8 mm long, centred
     0.4 mm inside the edge): RF in (SAW_OUT) x −6.179304 / −6.179; RF out (J1 signal pad) (6.215321, 1.175) / (6.215, 1.175); V_PA x −6.438371 /
     −6.438; +3V3_PA y −1.538195 / −1.538; VG_PA x −5.424053 / −5.424; DRV_TRIM x −7.079304 / −7.079; J1 centre x 7.740321 / 7.740; box half
     8.8406 × 5.9540 / 8.841 × 5.954. PA_BLOCK agrees within 0.4 µm. Its pads are wider than the feeds (V_PA 0.4 for 0.3 mm, +3V3_PA 0.4 for
     0.2, VG_PA and DRV_TRIM 0.3 for 0.2).
   - Pictures (posted): `src/pcb/pictures/pa_unit.png`, `pa_unit_input.png` (KiCad plot with the model's outline from `layout()` overlaid).
   - The model's copper does not meet the board rules (`tx915_frontend.kicad_pro`) at these points. The unit keeps the model as it is and
     DRC reports them; changing them changes the field geometry: 8 vias narrower than 0.60 mm because their land is (the source pads' six
     at 0.50 mm, U8 paddle's two outer at 0.40 mm; annular ring 0.10 / 0.05 mm against 0.15); hole-to-hole 0.05 mm between U8's paddle vias
     (0.35 mm pitch, 0.30 mm drill) and 0.20 mm in the source and C_DEC / C_BYP via rows against 0.25; copper 0.0995 mm wide between the
     source-pad vias against 0.1524; J1's library courtyard overlaps C504's body. The model's 0402 ends overlap their copper unevenly (C_IN's SAW
     end 0.10 mm, R_BIAS 0.20 mm, the others 0.25–0.30 mm).
   Merge into frontend-layout (item 6): merge `pa-interop`; remove PA1 (and the PA_BLOCK footprint) and the separate J1; put the unit with
   `pa_unit.place(board, (x, y), 270)` as one rigid unit, no edits inside; add its parts with the refs and pad nets of `units/pa_block.json` to
   `design.py` for schematic parity; route to the interface points; run `pa_roundtrip.py <board> <x> <y> 270` on the placed board (PASS needed).

## Decisions (owner)

7. **SYS-5** in PRD 00 reads ≤ −69 dBc for 2f–7f; the design mask is 2f −40, 3f–6f −70, 7f −55 dBc. Rewrite SYS-5 to the mask?
8. **02-4, LO stage current ≤ 3.5 mA.** With the SAV-541+ drain held to its 5 V rating on +3.3 V RF the stage runs at about 24 %: 5.3 mA at +6 dBm,
   13.4 mA at +10 dBm; 3.5 mA gives +4.2 dBm. Raise the limit, or another LO-stage part.
10. **R_L sized for the typical part** instead of the RDS(on)-maximum part at the lowest V_PA (`src/CLAUDE.md` rule 4: no design on tolerance corners
    before samples). Reported effect: R_L 62.7 Ω, drain efficiency 80.9 % against 77.9 %, drive +0.6 dB; no help to the driver's gain.
4. **Driver gain closure** (branch `lo-driver-opt`; PRD 04 task 04-SIM-2). Done: the LO level at the mixer (+6 to +10 dBm,
   the MCA1-24LH+'s level) and the GRF2013 current are variables of `output_network_printed.py` with the network; the driver's input is a smooth
   function of the LO (ring table +6 to +10 dBm in 0.5 dB steps, `diode_ring.curve`); the LO stage's DC current follows the LO with its drain swing at
   the SAV-541+'s 5 V rating (24.3 %, 5.3 mA at +6 dBm, 13.4 mA at +10 dBm); the final's gate swing per channel is a variable with +28.0 dBm as an
   equality (the balance had no root where the network cannot give +28.0 dBm at any swing; no trial point stops the run now); SLSQP ends on its
   tolerance (three runs identical); a least-shortfall stage reports the shortfall. Result: no feasible point inside the program's bounds, with two start values that decide it: the LO stage's 24.3 % (02-SIM-1) and the 0.3 dB input-match loss. With every other condition held
   (capacitors continuous, no harmonic margin) the compressed gain at 928 MHz is 0.16 dB short at LO +9.70 dBm and 25.9 mA (915 / 902 MHz met by
   0.36 / 0.65 dB); SYS-3 at 902 MHz binds, with the 2f / 3f mask at stray ×1.2, 6f from the balance at 928 MHz, the outline width and the LF
   opening, and at bounds: the search bounds of l1, L2, L3 (upper), the stocked capacitor values C3, CB (upper) and C2 (lower), and the rules' widths and lengths l2 0.3 mm, w1 0.30, w2 / w3 0.20 mm (lower). The masks hold over the LO range (worst from 960 MHz −71.3 dBc/MHz
   at +6, −77.7 at +10). The rating-held LO stage raises the stored design's overhead from 247 to 256 mW (battery-to-RF 50.3 % at 3.7 V in the
   budget); 06-1 (≤ 247 mW) is not met, the owner decides with item 8. Input-match loss: `drain_hb` assumes 0.3 dB, `input_stage.py` computes 0.152–0.164 dB; in a scratch run with 0.164 dB
   (not a program of the package) the 928 MHz shortfall is 0.00 dB, still without harmonic margin and with continuous capacitors, so it does not close the design; the owner decides
   whether `drain_hb` takes the computed figure. Decide: how the gain is closed (LO stage part or efficiency, the match-loss figure, the driver, a bound); then the chain again and the
   documents. The copper did not move. The field rows of item 2 were computed with the 247 mW overhead.
   Item 25 (19 December 2026): drain_hb.L_S is now the field's common source inductance, 0.164 nH (0.075 die + 0.089 board; was 0.25 nH),
   drive at the design point 21.3 mW instead of 24.3 mW (0.3 dB match loss kept). A scratch run of `output_network_printed.py` with it (not
   stored, the copper did not move) finds a feasible point: RESULT PASS, 1235.2 mW from the cell, driver 20.0 mA, LO +9.30 dBm, compressed gain
   at 928 MHz 17.47 dB for 17.47 dB needed (binding), battery-to-RF 51.3 / 50.3 / 51.7 %, 7f at stray ×1.2 −55.0 dBc (binding). The field's
   own drive is lower still (17.5 mW at d80f09a1, match loss 0.60 dB, through the field's drain-to-gate transfer).
   With the V_PA converter in power save (item 26, branch `vpa-pfm`: 88.1 % at 3.7 V instead of 86.0 %) and the old L_S (0.25 nH) the same
   program ends PASS: LO +9.71 dBm, driver 24.0 mA, compressed gain at 928 MHz met (0.00 dB), battery-to-RF 51.4 / 50.4 / 51.8 %, the network
   moving by at most 0.24 mm (l4 3.53 -> 3.29 mm). With both (power save and L_S 0.164 nH), a scratch run on `vpa-pfm` after merging item 25:
   every condition met at LO +9.35 dBm and 20.0 mA (compressed gain 17.54 / 17.54 / 17.46 dB for 17.11 / 17.07 / 17.46 dB needed; 7f at stray
   x1.2, 3f at 902 and 6f at 928 MHz binding), battery-to-RF 52.3 / 51.3 / 52.7 % at 915 / 902 / 928 MHz, 1211.4 mW from the cell; but the stage
   as drawn with the field trim is 12.04 x 11.90 mm, outside 12 x 12 mm: RESULT FAIL. Neither is stored; the owner decides here.

27. **Power save on V_PA, what is left for the owner (item 26).** (a) 06-5, ripple at the stage-05 feed <= 20 mV peak, was set for the
   converter-spur figure the owner removed; in power save the post-filter rings with the bursts, up to 47.9 mV peak (every judged limit holds,
   PRD 06 §2.1.1). Drop 06-5, or damp the filter (about 0.21 ohm in series, Q = 1, 2.4 mW, 06-5 then met)? (b) The V_PA set-point trim
   (VRM_TRIM, 620 kohm into FB) is removed: an upward trim would take a +3 % part above 9 V; the drive calibration absorbs the window. Keep it
   removed? (c) PRD 07's fault threshold VPA_SENSE > 9.0 V sits 25 mV above a legitimate crest (8.975 V): raise it, filter VPA_SENSE, or keep?

## Next

11. **V_PA backstop Zener:** a 5 %-low MMSZ5239B knees at 8.65 V, below the typical V_PA in power save (8.73 V) and inside the window
   8.54–8.92 V (crest with the burst ripple 8.98 V); choose one whose knee at the low end of its tolerance is above 8.98 V and below the VOUT
   pin's 12 V, and read its current at 8.98 V (PRD 06 06-CHK-1; the budget counts no Zener current).
12. **Stock checks with screenshots** (`src/CLAUDE.md` rule 11, checklist 12): 2.7 pF, 1.5 pF, 56 pF, 68 pF, and the XFL4020-152ME inductor (no BOM row yet).
13. **Leftovers of the goal cleanup:** `output_network_tuning.py` still tunes to |Z(2f)| / |Z(3f)| (information rows now); docstrings that are false
    (capacitors "all stock-verified", input stage "study in branch", `run_all.sh` "efficiency floor").
14. **Enable of the +3.3 V RF converter:** it feeds the MCU's LDO, so the MCU cannot be its only enable (PRD 06 open question 2).
15. **74LVC1G34 at 3.3 V:** the Nexperia datasheet could not be opened from this machine; its 3.3 V output figures (PRD 03 03-DAT-3).
16. **Front end, digital IF:** the MCA1-24LH+ datasheet (03-DAT-1); the 78 Mbit/s stream on an STM32U545 board (07-BENCH-1); measure the switched ring
    (03-MEAS-1); size the PLL tap within the 0.3 dB line allowance (01-EM-1); the varactor's C–V curve and Kvco, then `vco_tank.py` and
    `pll_loop_filter.py` again (02-SIM-1, 02-MEAS-1); Q of the IF filter inductors at 15 MHz (03-DAT-2); patterns for 2 Mchip/s (03-SIM-2).
17. **Lumped calibration of stage 05** (`calibrate.py`): its fit is not unique. Either drain inductance straight from the field solution, the couplings
    CH–T1, LF–T1, L2–L3 as T-equivalents, loop factors ±0.03 and capacitors frozen; or remove the lumped fit, which only `epc2038_sizing.L_BOARD` reads.
18. **Solver speed:** factorisation 8.7 s at 524 Gflop/s (65 % of the 803 Gflop/s target peak). Left: run-to-run variation, barriers at the top of the
    tree, METIS ordering on one core (6.9 s per mesh) (`src/em/profile/ANALYSIS.md`).
19. **Cost of a refinement pass outside the factorisations** (48.8 s on 1.79 M unknowns: indicators 9.2 s, projections 3.5 s, numpy 1.6 s, matrix files
    1.1 s; `pass_timing.py`, `pass_profile.py`).
20. **NGSolve worker threads poll while they wait** (`taskmanager.cpp`: `sched_yield`, short sleeps): make them block, rebuild, patch in `src/env/`
    (`src/CLAUDE.md` rule 8).
21. **Remaining mesh error at 915 MHz:** order 4 on stretched elements, or which edges carry the rest.
22. **Part-model layer:** `cap0402/sheet.json` holds one entry per site at its stored part, and `network.z_cap` keeps that offset when a value moves;
   a value change should be a lookup in a table per (sheet, body) (`src/em/cap0402_sheet.py` solves keyed by sheet and body). Until then a changed
   capacitor value needs `cap0402_sheet.py` before `analyse.py`.
24. **V_PA converter survey for efficiency** (owner, 19 December 2026). Today: TPS63070 buck-boost in power save (item 26), 86.6–89.1 % at 3.0–4.2 V
   in, 9 V out (SLVSC58B Figure 13), about 115 mW of loss at about 0.86 W out (8.643 V, about 100 mA; PRD 06 §2). The survey's conditions below
   were set for forced PWM (85.5–86.4 %, Figure 14), the mode before item 26. V_PA is always above the cell, so a
   synchronous boost suffices. Goal: a converter that gives V_PA at ≥ 93 % in the conditions below, or the best that exists, with numbers.
   Conditions: input 3.0–4.2 V (Li-ion; starts at 3.0 V), output 8.643 V (feedback divider allowed), 90–110 mA load, fixed-frequency (forced-PWM)
   operation at that load, set-point accuracy ±1 % or better over temperature (the reference's spec), output ≤ 9 V within tolerance, ripple and
   switching frequency stated (spurs on the drain: 06-SIM-3), no output disconnect needed. Candidates: TI first (small synchronous boosts with a
   forced-PWM option, also TPS610891 and the TPS63070's siblings), then ADI/Maxim, ST, onsemi, Richtek, Diodes, Monolithic Power, Renesas. Method:
   the maker's datasheet (fetch it; note revision and date); read the efficiency at 3.0 / 3.7 / 4.2 V in, ~9 V out, 100 mA from the curve's
   vector data where possible (as done for the TPS63070: overlay the trace on the curve image and keep the picture), stating the inductor and
   mode of that curve; where no curve exists at this point, say so, do not extrapolate. For the best two: a loss estimate from datasheet R_DS(on),
   quiescent current and switching frequency with a stocked inductor (DCR), stock check with screenshot (`src/CLAUDE.md` rule 11), and the
   battery-to-RF it gives (`efficiency_budget.py` with its curve, run under `timeout 45`; scratch only, the design is not changed). Deliver: a
   table (part, topology, mode, efficiency at the three inputs, accuracy, f_sw, package, stock), the recommendation, pictures of the read curves;
   write the result into this item (no design change, no PRD change before the owner decides); commit on a branch `vpa-survey`, no merge.
   **State: survey done (19 December 2026), merged into `drain-connection` as the record (owner, 20 December 2026; programs and pictures in
   `src/tools/vpa_survey/`, branch and worktree retired); the owner decides (a)–(d) below.** No part has a published
   forced-PWM curve with ≥ 93 % at ~9 V out, 3.0–4.2 V in, 100 mA; every figure of 92 % or more below is an estimate, not a curve. Of the boosts
   whose reference was read, none meets ±1 % over temperature. Curves read from their vector paths (`src/tools/vpa_survey/datasheet_curve.py`,
   checked on SLVSC58B Fig 14: 85.6 / 86.4 % at 110 mA as the budget reads; reading spread about ±0.4 points), overlays with the read points in
   `src/tools/vpa_survey/pictures/`. "No curve" = no curve at ~9 V out in a fixed-frequency mode; the nearest is given as information, not as the value.

   | Part (datasheet, source) | Topology | Curve and its mode | η at 3.0 / 3.7 / 4.2 V in, 100 mA | V_FB over T | f_sw | Package | Stock (19 Dec, UTC) |
   |---|---|---|---|---|---|---|---|
   | TPS63070 (SLVSC58B, Mar 2019, ti.com), today | 4-switch buck-boost | Fig 14, 9 V, PWM, 1.5 µH | 84.7 / 85.1 / 85.3 % (110 mA: 85.6 / 86.0 / 86.4) | ±1 % | 2.4 MHz | VQFN 2.5×3 | in BOM (DigiKey 39,870) |
   | TPS61378-Q1 (SLVSET0F, Nov 2026, ti.com) | sync boost + series isolation FET | Fig 6-4, 9 V, FPWM, 2.2 MHz, 1 µH (2.7 / 3.3 / 5 V in, interpolated) | 87.7 / 87.8 / 87.9 % | ±1.5 % (0.788–0.812 V) | 0.2–2.2 MHz by R; ±10 % spread spectrum when free-running, off only with an external clock on MODE/SYNC | WQFN-16 3×3 | TI.com "Not available"; findchips: brokers only (Win Source 45,000), 21:03 |
   | TPS61379-Q1 (SLVSFJ0B, Oct 2021, ti.com) | same silicon family, 2 A limit | Fig 7-2, 9 V, FPWM, 2.2 MHz, 1 µH | 86.0 / 85.9 / 85.8 % | ±1.5 % | as TPS61378-Q1 | WQFN-16 3×3 | TI.com "Not available"; findchips: no listing (orderable and base number), 20:54 / 21:03 |
   | LTC3122 (Rev A, May 2013, analog.com) | sync boost, output disconnect | PWM, 7.5 V and 12 V only (1 MHz, 3.3 µH) | no 9 V curve; 7.5 V: 86.5 (2.3 V) / 89.7 (3.8 V); 12 V: 84.5 (2.6 V) / 87.0 (4.2 V) | −2.0 / +1.9 % | 0.1–3 MHz by R | DFN-12 4×3, MSOP-12 | Newark 92 (#PBF), 3,505 (#TRPBF), 20:54 |
   | LTC3121 (Rev A, Apr 2016, analog.com) | as LTC3122, 1.5 A limit, same 121 / 188 mΩ switches | PWM, 7.5 V and 12 V only (6.8 µH) | no 9 V curve; the curves read the same as the LTC3122's (86.4 / 89.6 / 90.9 at 7.5 V; 84.5 / 87.0 / 88.0 at 12 V) | −2.0 / +1.9 % | 0.1–3 MHz | DFN-12, MSOP-12 | not checked |
   | TPS61089 (SLVSD38C, Aug 2021, ti.com) | sync boost | Fig 7-1, 9 V, the PFM variant; its kink at ~40 mA suggests fixed-frequency PWM at 100 mA, not stated | 91.7 / 92.2 / 93.1 % (PFM variant; the FPWM variant TPS610891 is Product Preview, not orderable) | ±2 % (1.188–1.236 V) | 0.2–2.2 MHz | VQFN-HR 2×2.5 | not checked |
   | TPS61372 (SLVSEE7B, Jan 2021, ti.com) | sync boost + disconnect | Fig 6-2, 12 V only, FPWM, 1.5 MHz | no 9 V curve; 12 V: 87.3 (3 V) / 88.0 (4 V) | ±1.5 % | 1.5 MHz fixed | WCSP 1.57×1.52 | not checked |
   | MPQ3431C / MP3429 / MPQ3432 (Rev 1.0 Mar 2022 / Rev 1.1 Nov 2017 / Rev 1.0 Apr 2022; copies from mouser.com and xdevs.com, the MPS site refuses this machine) | sync boost, 12–21 A | USM curves at 9 V on a 0–8 A linear axis; no FCCM curve near 100 mA | no curve | ±1.5 % | 450 / 600 kHz fixed | QFN-13 3×4 | not checked |
   | LT8336 (Rev B, analog.com) | sync boost, 40 V | Burst / pulse-skip, V_IN 8–16 V curves | no curve | −1.5 / +1.0 % (E grade) | 0.3–3 MHz | LQFN-16 3×3 | not checked |
   | TPS61288 / TPS61178, TPS611781 / TPS61377 (ti.com) | sync boost, 10–15 A | curves at 13 / 16 / 24 V out | no curve | TPS61288 ±2 %; the others not read | 0.5 MHz; ≤ 2.2 MHz | — | not checked |

   Excluded at the table stage: TPS63060 (V_OUT ≤ 8 V), TPS630701 / TPS630702 (the TPS63070's silicon: fixed 5 V / discharge variant), TPS55288
   (16 A buck-boost, curves at V_IN ≥ 5 V), TPS61022 / TPS61094 / TPS61299 / TPS61230A / TPS63802 / TPS63810 / RT4812 (V_OUT ≤ 5.5 V), MAX17291,
   TPS61175, TPS61096A, TPS61040 (not synchronous). TPS61088 (FPWM by MODE pin, 12.6 V): its datasheet returns 404 from ti.com (PDF and document
   viewer). ST, onsemi, Diodes and Renesas were not surveyed beyond one combined web search, which returned only TI parts; Richtek only RT4812.

   Loss estimate for the best two (`src/tools/vpa_survey/loss_estimate.py`): conduction with the ripple from the datasheet R_DS(on) and the inductor's
   DCR; everything the datasheet does not give (gate drive, transitions, core loss, quiescent and switching supply current) is the remainder anchored
   on the maker's own curve. TPS61378-Q1 / TPS61379-Q1: at their 2.2 MHz points the loss is 125 / 147 mW, conduction 12 mW; the TPS61379-Q1's larger
   remainder (135 mW) is moved to lower f between two bounds: all of it ∝ f (optimistic), or a fixed 48 mW per W of output that the LTC3122's G19 keeps
   at 0 Hz (conservative); the TPS61378-Q1 would be about 2 points better at 2.2 MHz. LTC3122: anchor 87.3 / 88.6 / 89.3 % at 8.643 V and 1 MHz,
   interpolated between its 7.5 V and 12 V PWM curves (no curve at this point); frequency term from its G19 (front-page circuit, 12 V out, 100 mA,
   PWM: the curves fall to 84 / 56 / 35 % at 10 mA; 80 / 169 / 337 mW of loss at 0.2 / 1 / 3 MHz, 111 mW/MHz, scaled by 8.643 / 12). Inductors:
   Bourns SRP6030VA (datasheet REV. 10/26, 6.6 × 6.4 × 3.0 mm, DCR max 68 / 114 / 168 mΩ for 10 / 15 / 22 µH); findchips 21:02 UTC, Newark:
   SRP6030VA-100M 338, -150M 1,000, -220M 517 (the 6.8 µH -6R8M: 0 at Newark and Avnet). Coilcraft's site refuses this machine (headless and headed).
   Battery-to-RF from `efficiency_budget.system` at the design point (typical part, 8.643 V, 25 °C; `battery_to_rf.py`, 0.457 points per converter point):

   | Converter, condition | η 3.0 / 3.7 / 4.2 V | battery-to-RF 3.0 / 3.7 / 4.2 V |
   |---|---|---|
   | TPS63070 Fig 14, 110 mA (the budget today) | 85.5 / 86.0 / 86.4 % | 50.1 / 50.3 / 50.5 % |
   | TPS63070 Fig 14, 100 mA | 84.7 / 85.1 / 85.3 % | 49.7 / 49.9 / 50.0 % |
   | TPS61379-Q1, 2.2 MHz FPWM (read) | 86.0 / 85.9 / 85.8 % | 50.4 / 50.3 / 50.3 % |
   | TPS61379-Q1, 0.5 MHz, SRP6030VA-100M, estimate (conservative–optimistic) | 91.8–95.2 / 92.2–95.5 / 92.4–95.7 % | 53.0–54.5 / 53.2–54.7 / 53.3–54.8 % |
   | TPS61379-Q1, 0.3 MHz, SRP6030VA-150M, estimate | 92.1–95.9 / 92.6–96.4 / 92.9–96.6 % | 53.2–54.9 / 53.4–55.1 / 53.5–55.2 % |
   | LTC3122, 0.3 MHz, SRP6030VA-150M, estimate | 91.8 / 93.7 / 94.5 % | 53.0 / 53.9 / 54.2 % |
   | LTC3122, 0.2 MHz, SRP6030VA-220M, estimate | 92.0 / 94.0 / 94.9 % | 53.1 / 54.0 / 54.4 % |

   Output ripple p-p (22 µF effective, ceramic ESR neglected) and at the drain feed after the 1 µH + 22 µF post-filter (PRD 06), at 3.0 / 4.2 V in:
   TPS63070 2.4 MHz 1.2 / 1.0 mV → < 0.01 mV; 0.5 MHz 5.9 / 4.7 → 0.03 / 0.02 mV; 0.3 MHz 9.9 / 7.8 → 0.13 / 0.10 mV; 0.2 MHz 14.8 / 11.7 → 0.44 / 0.35 mV
   (the PRD's 8 mV at the feed gives −66 dBc); the spurs sit at ±f_sw from the carrier (06-SIM-3).

   Recommendation: no published curve supports ≥ 93 % in forced PWM. The estimates say a synchronous boost at 0.2–0.5 MHz with a 10–22 µH inductor
   reaches 92–95 % (about +3 to +4 points of battery-to-RF), mostly by the lower frequency, not by the part. On the evidence the best candidate is the
   LTC3122 at 0.2–0.3 MHz with SRP6030VA-150M / -220M: its own G19 shows the frequency gain, and it and the inductors are at Newark. Against it: its
   reference is ±2 % (window 8.46–8.82 V with the 0.1 % divider: below 9 V, outside the ±1 % condition), it is 2–3 points weaker at a 3.0 V cell than at
   4.2 V, and the spurs move to ±0.2–0.3 MHz. The TPS6137x-Q1 (±1.5 %, best TI curve at 9 V FPWM) is not available from TI today and dithers ±10 %
   unless clocked. Owner decides: (a) relax the ±1 % condition (the 9 V ceiling still holds at ±2 %), (b) accept spurs at 0.2–0.5 MHz offsets, (c) a
   bench measurement of the LTC3122 at 8.64 V / 100 mA, 0.2–0.3 MHz, before any design change, or (d) keep the TPS63070 (85 % at 100 mA). Stock
   screenshots in `~/Desktop/stock_checks_2026-12-19/`: findchips_TPS61379QWRTERQ1, findchips_TPS61379-Q1, ti_TPS61379-Q1, findchips_TPS61378QWRTERQ1,
   ti_TPS61378-Q1, findchips_LTC3122EDE, findchips_SRP6030VA-6R8M / -100M / -150M / -220M (and the Coilcraft XGL pages, brokers only or blocked).
25. **Field step aimed at the cause of the input mismatch** (owner, 19 December 2026: "start the re-planned field solve, fix the real cause of
   the mismatch"). Work in the main tree on `drain-connection` (the runs cache with the solved field lives there; no other agent works in it). Cause,
   from `input_diagnosis.py` on the solved geometry d80f09a1 (915 MHz): Z_in at RF_OUT field 26.7 − j15.7 Ω (|Γ| 0.36), circuit 43.9 − j2.5 Ω.
   (a) Passive network: the field's L_D is +0.37 nH and the gate path +0.31 nH over the line models (R part 32 against 52 Ω); (b) the die's
   feedback: the board's common source inductance is 0.089 nH in the field against 0.175 nH in the circuit model (`drain_hb.L_S`, input_stage's
   gate model), and zgd −0.85 − j0.16 Ω against +j1.0 Ω, so the drain current cancels +j5 Ω instead of +j18 Ω. Each alone gives |Γ| 0.21 / 0.24.
   Step 1 (`lengths.py`, stored but not solved, geometry a7f41e9b) cancelled it mostly with C_BLK 56→39 pF and C_BYP 68→33 pF, match loss 1.0–1.2
   dB, the gate trace stuck at a clearance bound. Do: (1) calibrate the circuit models to the field where the field measures the copper: the board's
   source inductance and drain-to-gate transfer from the field result into `drain_hb` and `input_stage.py` (read from a result file written by
   `input_diagnosis.py`, rule 5), and the drive of the field step from the field's input network (`network.input_j`), not from the 0.3 dB assumption;
   say what that does to item 4's shortfall. (2) Give the gate trace room where its clearance bound binds (layout change in `final_stage.py`,
   layout check PASS) so the step can change the gate path. (3) Re-plan the step from the solved field (stored design back to geometry d80f09a1),
   and show what it cancels: Z_in at RF_OUT and its decomposition (passive part, feedback part) before and after, and which unknowns carry it;
   the match loss stays an information row, the judged limits are unchanged (`src/CLAUDE.md` rule 4). (4) Post the step picture on the desktop
   (`DISPLAY=:10`, `src/env/post.py`, detached), then run `field.py` at the step's geometry (nice 19, one field solve at a time, about 45–55 min,
   in the background), then `lengths.py` (check of the step) and `analyse.py`. (5) Repeat steps while the judged rows are not all met in the field
   and the steps improve them, at most three field solves, posting each step picture before its solve. Capacitor values (owner, 19 December 2026): C3 = 2.2 pF and C4 = 1.8 pF, fixed; every large capacitor (C_BLK, C_BYP, CB) is 33 or 47 pF, chosen between those two only (the step's rounding takes that list; the copper carries the rest). Output port (owner, 19 December 2026): J1 is the load port in the field model: the KiCad footprint the layout uses (`Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical`; centre pad (−1.525, 0) 1.05 × 1.0, ground pads (0, ±1.475) 2.2 × 1.05), ground pads tied to L2 by vias, the port a same-plane lumped port from the centre pad to its ground pads. Placement (owner, sketch `src/em/stage05/j1_owner.png`): "that final island or 50 ohm trace is gone": J1 takes the place of the output island at node C's end, its centre pad on node C's output, ground pads above and below, signal pad toward −x; no 50 Ω line or island remains. The 15 × 15 mm outline stays the limit (rule 4): if J1 there pushes the outline past 15 mm, the field step brings it back inside with its outline condition (loops, T1, the gate side), and the starting width is reported. Re-plan from d80f09a1 with the change at P2 modelled first if the step needs it, then draw J1, run the layout check, post the picture, solve. Commit each step; update this item and
   items 3 and 4 with the field results; report the acceptance table, Z_in at RF_OUT per step, and what is left.
   State (19 December 2026). (1) Done: `input_diagnosis.py` writes `results/input_diagnosis.json` (geometry, capacitors, l_c and zgd at 902 / 915
   / 928 MHz); `drain_hb.L_S` reads L_S = 0.075 + 0.089 = 0.164 nH from it; `input_stage.py`'s gate model adds the field's further drain-to-gate
   term r_ls K_X (K_X from zgd − jωl_c: −1.44 + j1.80 Ω at the design point); `final_stage_drive.py` rerun (21.3 mW, 15.0 dB at the design
   point); `lengths.py` judges the design-point drive margin at the step's own operating point (field input network), the hot case stays the
   operating point of `final_stage_drive.json`; drain_hb's 0.3 dB figure is information only. Item 4's shortfall: see item 4 (closes to 0.00 dB).
   `input_stage.py` itself is not rerun: it would redesign the copper the field holds. (2) Not done, by measurement: shortening the gate trace
   binds at −0.002 mm (L_D / +3.3 V island to the stage-05 V_PA feed), then −0.013 (R_BIAS lands to the −y source pad), −0.031 (C_BLK body to the
   die body, 0.20 mm rule); clearing all three buys 0.03 mm (about 0.02 nH of the 0.31 nH). A scratch step with the gate trace free to −0.25 mm
   takes −0.146 mm and saves 0.44 mW of 1215 mW, every judged row met either way: the clearance bound does not limit the step, so the layout
   stays and the d80f09a1 field stays usable. (3) Done: stored design back to d80f09a1 (56 / 68 pF), step re-planned with the owner's
   capacitors (C3 2.2, C4 1.8; CB, C_BLK, C_BYP all 47 pF by the rounding): predicted |Γ| 0.044 / 0.057 / 0.097, battery-to-RF 52.2 / 51.5 /
   52.1 %, 2f −40.3, 3f −70.4, 7f −55.3 dBc, drive margin +1.63 / +2.82 dB, match loss 0.71 dB (information); it cancels the mismatch as step 1
   did, mostly with L_D height (−1.85 mm) and the large capacitors. Z_in decomposition of the previous plan (same mechanism): 915 MHz field
   31.6 − j20.6 + (−4.9 + j4.9) = 26.7 − j15.7 Ω (|Γ| 0.359), passive + feedback; carried by L_D height, C_BYP and C_BLK (each 8–12 Ω alone),
   the output network's unknowns below 1 Ω each; `input_diagnosis.py` section 5 prints it for the stored step. (4) J1 drawn in `final_stage.py`
   (pads read from KiCad's footprint file, signal pad on node C's right end, two vias per ground pad, same-plane P2 of two sheets, laminate on
   past J1; `field.motion` follows: C4's window stops at J1, the +x ramps die out beyond J1): layout check no clearance violation; both stages
   with J1 17.66 × 11.91 mm (stage 05 11.85 × 11.91): 2.66 mm over the width. `lengths.py` now counts the width over 15 mm as a shortfall
   (0.3 mm = 1) that the step reduces; only the T1 fold (−2 per mm, range to +0.28 mm at d80f09a1) and the gate trace (+1 per mm) move it,
   about 0.6 mm at most, so the width will stay over 15 mm after the step: the owner decides how the rest is found. Pictures posted (layout,
   3D). Solve 1 (geometry ff03deac, 40.8 min, 38 GB peak): adaption not converged (remaining error 27.5) and GRADIENT CHECK FAIL (up to
   9.3 %): its P2 sheets were slanted across the pad gap and fem's port voltage was wrong for them (Z(P2,P2) −j4749 Ω on the start mesh against
   −j205 Ω for a vertical sheet); P2 is now two rectangles across the 0.1 mm where the pads face each other (−j205 Ω, as the vertical sheet).
   Solve 2 (geometry 40d83d41, 52.2 min, 47 GB peak; 3.64 M unknowns, adaption not converged, remaining 1.35; gradient check 1.8e-5):
   every electrical row met in the field: 2f −40.6, 3f −70.9, 4f −84.9, 5f −85.6, 6f −83.1, 7f −61.0 dBc; battery-to-RF 52.6 / 52.0 / 52.5 % with V_PA in power save (item 26);
   |Γ| at RF_OUT 0.065 / 0.092 / 0.092; drive margin +2.20 / +2.67 dB; loop 0.73, GRF2013 |Γ_in| 0.94; stage 05 11.91 mm; clearance 0;
   MISSED: both stages with J1 17.66 mm wide (15). Match loss 0.61 dB (information). The step from it (T1 fold to the end of its range,
   +0.366 mm; C2 1.8, C_BLK 33, C_BYP 33 pF) narrows to 16.93 mm predicted, every electrical row still met; stored, geometry 77207927,
   solve 3 started 19 December 2026. The width cannot reach 15 mm by the step (T1 fold and gate trace only): about 1.9 mm stays over.
   Owner (20 December 2026): "that 17 mm is not important; on the system board the PA sits rotated −90° with FL1 and FL2 above it, the room is
   loose". The 15 × 15 mm limit for both stages is dropped (owner's change of limit; stage 05 keeps 12 × 12 mm); the board placement governs.
   Solve 3 (77207927) only pulled the width, so it is moot: stopped. Done (20 December 2026): the design of record is solve 2, geometry
   40d83d41 (inputs restored: C3 2.2, C4 1.8, CB / C_BLK / C_BYP 47 pF); `field.load()` finds it, `analyse.py` RESULT PASS (the outline of both
   stages with J1, 17.66 × 11.91 mm, an information row); the width condition is removed from `lengths.py`, `final_stage.check`, `analyse.py`,
   `input_stage.py` (optimiser and conditions), `test_step.py`, PRD 05 (§1, conditions, extent row), INPUT_STAGE.md and the prototypes README;
   `results/lengths.*` record the width step as not taken. Item 6: the PA block outline is 17.66 × 11.91 mm (input stage, output network, J1).
   Calibration from 40d83d41 (input_diagnosis.py, then final_stage_drive.py and efficiency_budget.py): L_S 0.163 nH (board 0.088), K_X term
   −1.47 + j1.79 Ω, drive 21.3 mW at the design point; the documents carry these. Left: stock checks and
   cap0402_sheet.py for C3 2.2 / C4 1.8 / 47 pF sites, `input_stage.py` with the calibrated gate model (redesigns copper) and its figures
   (INPUT_STAGE.md drive table, PRD 07 hot margin +1.38 dB, input_stage.json), `test_step.py` / `test_snap.py` timing at the stored design.
