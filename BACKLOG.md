# Backlog

Open tasks, numbered. "Now" is being worked on; "Decisions" wait for the owner; "Next" waits in this order. A finished task is deleted here;
its result is in the PRD it names. Numbers are not reused.

Each item is the complete brief of its task: an agent is started with "Do the backlog issue #N" and nothing more (owner, 19 December 2026), so
the item states the goal, the files, the limits and what to report, and `src/CLAUDE.md` applies to every item. The agent updates its item (state,
result, what is left) in the same commit as its work, and deletes it when the task is finished.

## Now

3. **Field steps** of stage 05 and the input stage until every judged row holds in the field: mask, battery-to-RF ≥ 50 % per channel, |Γ| ≤ 0.10 at
   RF_OUT, drive margin, 6 V gate rating, stability, 15 × 15 mm and the layout rules (PRD 05). State: field at geometry d80f09a1 (3.25 M
   unknowns, adaption not converged, gradient check 2.7e-5): 2f −38.4, 3f −58.0 dBc, battery-to-RF 49.8 / 49.1 / 50.1 %, |Γ| 0.36 / 0.32 / 0.39.
   Step re-planned from it under item 25 (calibrated models, design-point drive from the step's own operating point) and stored, geometry
   afbff976, not solved: predicts every judged row met, |Γ| 0.015 / 0.067 / 0.089, battery-to-RF 52.2 / 51.4 / 52.2 %, 2f −40.3, 3f −70.3,
   7f −55.3 dBc (0.3 dB margin, binding), drive margin +1.61 / +2.72 dB; C3 2.4, C4 1.8, C_BLK 39, C_BYP 36 pF (stock checks and
   cap0402_sheet.py for the changed values, item 22). The next solve waits for J1 in the field model (item 25).
5. **Mesh refinement stops at its unknowns cap** before its two-pass criterion (remaining error 0.8–1.3 tolerances at 3.3–3.6 M unknowns; the
   port-level goals of `field.py` behave the same, 0.95 at 3.34 M). Resolve before acceptance.
6. **Front-end KiCad layout: RF chain on one side, PLL and converter/bias reach the MCU without crossing it** (branch `frontend-layout`, worktree
   /home/ubuntu/tx915_frontend, `src/pcb/`). Owner (19 December 2026), on the picture of the open connections (`src/pcb/floorplan_owner.webp`,
   his sketch over it): "the floorplan fails: the big 8 V and PLL blocks against the MCU are crossing the RF chain; do the floorplan with the RF
   all on one side, to give way for the PLL and the converter/bias to reach the MCU". His sketch: the RF chain down the left side (VCO with its
   can at the top left, then the mixer and the IF/SAW filter, the PA block with J1 at the bottom left), the PLL in the bottom middle next to
   it, the 8.6 V converter (U9 and its chain) at the bottom right, the MCU and the +3.3 V converter at the top. Do: re-floorplan with the rigid
   units (keep their internal routing), keep the RF path short and continuous along the left, route the links between units and the bottom
   band; bridges 1206 or 0603/0805 where a crossing remains (stocked, parts-log row, screenshot, `src/CLAUDE.md` rule 11); L2 without tracks;
   dangling items are errors; DRC 0, ERC 0, parity 0; board as small as this allows, reported. Converter spacing (owner, 19 December 2026):
   no fixed distance; each converter's inductor and SW nodes face away from the PLL and VCO, only the filtered output runs toward them
   (PRD 06 §5, PRD 01 §3); report the inductor's distance to the PLL and the can. Post the placement picture with the open connections as
   black straight lines from pad to pad, then the routed result the same way.
   State (frontend-layout, this commit; README is the record): re-floorplan built, **52.0 × 59.8 mm**, 23 open connections, DRC 0 errors,
   ERC 0, parity 0. Left column: can turned a quarter clockwise, outline (0.6, 1.3)-(17.0, 28.1) (widened to enclose the VCO unit's
   +2V8_VCO copper, which ran 0.9 mm outside the planned can); LO straight down through C218 (now 0402: no crossing in its gap) into MX1
   pin 10, LO line 7.5 mm; mixer + IF chain east; SAWs under the mixer; PA block turned (centre (8.0, 52.1), DC pads and V_PA on its east
   edge, north to south +3.3 V, DRV_TRIM, VG_FINAL, V_PA). PLL below the MCU, east of the IF chain (box (24.6, 28.1)-(38.1, 45.5)), 4 mm
   below the MCU for the channel of the MCU lines. U9 bottom right, L601 on its east side: 8.8 mm from the PLL, 34.6 mm from the can (U2's
   L603 19.6 / 28.9 mm). RJ3, RJ5, the edge lanes, the channel keep-out and the 20 mm pass/fail removed; MCU pins reassigned (README).
   Pictures posted: `src/pcb/pictures/open_placement.png`, `open_routed.png`.
   VTUNE: only the clockwise turn puts the LO exit at the mixer end; it puts R204 at the can's north-west corner (far side), and the PLL does
   not fit against the can's east side (MCU unit to x 21.2 down to y 22.9, IF chain to x 23.3 below y 32). VTUNE drawn from R108 between
   RJ1's pads, up outside the can's east wall, along the top edge into R204: 57.7 mm. Anticlockwise turn: VTUNE about 5 mm but the LO exit at
   the can's top, LO line about 40 mm down past the can, crossing VTUNE: not built. Owner to decide: accept 57.7 mm, or VTUNE about 23 mm with
   the PLL between the can and the MCU (MCU and U2 about 9 mm east, U2 below J3 on the right: not the sketch).
   Crossings found (topology, not the router): VTUNE and RF_FB tie the PLL to the RF column, so the can and the IF/PLL/PA side get +3.3 V from
   U2 only across them: +3.3 V lane along the top edge above J5 and down beside the can into RJ1 (over VTUNE and RF_FB) and RJ2 (over RF_FB),
   RC1206JR-070RL (stock-checked; BOM and parts-log rows updated). Still open (README "Open connections"): (a) VRM lines on MCU pins 29-31 are
   trapped by the MCU unit's U5/C621/C622/R608 and the lane; VRM_PG routes 98 mm round the MCU and blocks the channel for the PLL lines,
   REF_MCU, DACs and sense lines; (b) REF_MCU (PH0 only) forces PLL_CLK to cross it; (c) STREAM (PA7 only) crosses the two DAC lines (PA4/PA5);
   (d) +5V0_VP to R102 crosses the MCU-PLL lines; (e) U14's +3.3 V crosses DRV_TRIM/VG_FINAL; (f) +3V3_VCO cannot reach U3 pin 1 inside the
   VCO unit's +2V8_VCO copper.
   Owner (20 December 2026), on R608: bad routing, learn from the example. R608 (VRM_PG pull-up) sits in the MCU unit with U5/C621/C622 and
   walls off MCU pins 29-31; VRM_PG, a low-priority status net, then took 98 mm round the MCU and blocked the channel, and the lines behind it
   came up open. Rule from now on: a low-priority net (pull-ups, status, enable, sense, slow control) never detours to block other nets; it
   takes a 0 Ω bridge (1206, 0805 or 0603) over what is in its way, one or two bridges if needed. Next round:
   1. R608: move it east of the MCU, out of the MCU unit, reached through one or two 0 Ω bridges, so pins 29-31 open downward.
   2. Find every similar case on the board: each open connection and each long detour (route length over about 2x the straight distance),
      name the low-priority net that blocks it, and fix it the same way (bridge it or move its part). List them in README, before and after.
   3. Bridges for (b)-(e), (f) from inside the can; then route to 0 open, DRC 0, ERC 0, parity 0; stock check of any new bridge part
      (rule 11); post the open-connection picture before and the routed picture after.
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

## Next

11. **V_PA backstop Zener:** a 5 %-low MMSZ5239B knees at 8.65 V, inside the window 8.54–8.75 V; choose a higher one (PRD 06 06-CHK-1).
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
24. **V_PA converter survey for efficiency** (owner, 19 December 2026). Today: TPS63070 buck-boost in forced PWM, 85.5–86.4 % at 3.0–4.2 V in, 9 V
   out (SLVSC58B Figure 14), about 140 mW of loss at about 0.86 W out (8.643 V, about 100 mA; PRD 06 §2). V_PA is always above the cell, so a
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
   Solve 2 at geometry 40d83d41 started 19 December 2026 (nice 19, background). Left: lengths.py (check of the step, next step) and
   analyse.py on that field, input_diagnosis.py and final_stage_drive.py after them, the next solve (≤ 1 more), stock checks and
   cap0402_sheet.py for C3 2.2 / C4 1.8 / 47 pF sites, `input_stage.py` with the calibrated gate model (redesigns copper) and its figures
   (INPUT_STAGE.md drive table, PRD 07 hot margin +1.38 dB, input_stage.json), `test_step.py` / `test_snap.py` over 45 s with the stored step.

26. **V_PA converter in power save (PFM) unless a real limit bites** (owner, 19 December 2026: "if the converter spur doesn't break the frequency
   mask and we can still receive it (MSK is phase modulation, the spur doesn't hurt the receiver's SNR), the −50 dBc should not exist; study what
   actually bites, if nothing, then PFM"). Owner decision: criterion 06-7's "≤ −50 dBc" converter-spur figure is removed; the judged limits are the
   FCC ones (15.247: 6 dB bandwidth ≥ 500 kHz, ≤ +30 dBm, PSD ≤ 8 dBm/3 kHz, 15.247(d) −20 dB outside 902–928 MHz, the restricted band from 960 MHz,
   the harmonic mask of PRD 05) and the reception of the signal (the receiver's chip or error-vector figure of PRD 00/07, whichever the documents
   judge by). Work in a worktree on a new branch `vpa-pfm` from `drain-connection` (the main tree is used by item 25; no FEM). Study, each with its
   source: (1) the TPS63070's power-save behaviour at 8.643 V out, 90–110 mA, 3.0–4.2 V in: burst rate and ripple from SLVSC58B (figures, typical
   application) or TI's transient model in ngspice/Xyce (06-SIM-2) with this design's inductor and capacitors and the drain feed's LC filter; the
   reference's −1/+3 % in power save: window 8.54–8.92 V with the 0.1 % divider. (2) What the ripple does to the carrier: AM through the saturated
   final (output follows V_PA), AM-to-PM of the final if the models give it, and V_PA ripple through the +5.0 V VP LDO into the PLL's charge pump;
   the resulting sidebands against each FCC limit above, and against reception (error vector or chip errors from `digital_if_chain.py`'s error
   vector model with the sidebands added). (3) The window's top: output power (≤ +30 dBm), the converter's 9 V output range with ripple, the
   EPC2038 rating; the bottom stays 8.54 V, so R_L and the +28.0 dBm guarantee are unchanged; the mask at nominal values (`src/CLAUDE.md` rule 4).
   (4) The gain: power-save efficiency from SLVSC58B Figure 13 (9 V, PFM) read at 100–110 mA as the Figure 14 reading was (overlay picture kept),
   and battery-to-RF per channel (`efficiency_budget.py`). If no judged limit bites: V_PA in power save in every place (PRD 00, 05, 06 §2.1 and
   criteria, 07: PS/SYNC tied high in hardware and the VRM_MODE line removed, `efficiency_budget.py` on Figure 13, BOM, READMEs, `run_all.sh`), 06-7
   rewritten to the judged limits; the chain run under `timeout 45`; merge into `drain-connection` after item 25's commits (rule 9: branch and
   worktree retired); add to item 6 that the MCU's VRM_MODE line goes. If a limit bites: say which, by how much, keep forced PWM. Update this item.
