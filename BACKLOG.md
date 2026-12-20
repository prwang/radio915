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
   /home/ubuntu/tx915_frontend, `src/pcb/`). State fe58b0c: 52.0 × 53.0 mm, rigid routed units (`units.py`, internal routing kept under rotation
   and translation, 46 nets checked), J1 inside the PA block, 32 open connections, DRC/ERC/parity 0. Owner (19 December 2026), on the picture of
   the open connections (`src/pcb/floorplan_owner.webp`, his sketch over it): "the floorplan fails: the big 8 V and PLL blocks against the MCU are
   crossing the RF chain; do the floorplan with the RF all on one side, to give way for the PLL and the converter/bias to reach the MCU". His
   sketch: the RF chain down the left side (VCO with its can at the top left, then the mixer and the IF/SAW filter, the PA block with J1 at the
   bottom left), the PLL in the bottom middle next to it, the 8.6 V converter (U9 and its chain) at the bottom right, the MCU and the +3.3 V
   converter at the top; the MCU's lines to the PLL, the converter, the bias DACs and the sense lines then run down the middle and right without
   crossing the RF path. Do: re-floorplan with the rigid units (rotate and move as needed, keep their internal routing), keep the RF path short and
   continuous along the left (LO from the can to the mixer, mixer to the SAWs to the PA block input; the PLL tap from the LO line to the PLL),
   then route the links between units and the bottom band; bridges 1206 or 0603/0805 where a crossing remains (stocked, parts-log row, screenshot,
   `src/CLAUDE.md` rule 11); L2 without tracks; dangling items are errors; DRC 0, ERC 0, parity 0. Board size: as small as this allows, report it.
   Plan from the last run (frontend-layout 727c7d7, board not yet changed; README "Open connections" and this item are the record): the left
   column needs about 58–59 mm (can 26.8, C218 vertical 4.6, mixer 8.7, SAWs 2.5, PA block 15.2), so the board grows to about 52 × 59.5 mm,
   accepted ("as small as this allows"). Rigid units with `units.py`: VCO quarter turn clockwise, (x, y) → (22.0 − y, x − 9.6), can at x 1.0–16.0,
   y 1.0–27.8; mixer + IF chain translated (−35.66, +1.9), MX1 at (7.34, 36.1), the IF chain running east (U10 about (21.8, 37.5)); MCU and U2 stay.
   LO: L204 pad 2 (4.8, 25.8) straight down to C218 at (4.8, 30.0) rotated 270, on to MX1 pin 10; tap R213 at about (6.6, 31.9). SAWs both rotated
   180 under the mixer, FL1 (11.5, 42.6), FL2 (7.5, 42.6): MX1 pin 5 → FL1 → FL2 → PA input. PA block quarter turn clockwise, centre (8.0, 51.8);
   its placeholder pads: RF in on the top edge toward the SAWs, the DC pads and V_PA on the right edge, J1 inside. U9 and its chain at the bottom
   right with J3 and the cell divider beside it (no cell lane). RJ1, RJ3, RJ5, the edge lanes and the channel keep-out lose their purpose: remove
   them (rule 9). VTUNE: keep it short and guarded, as in the first layout (about 20 mm, inside the can's boundary at the can end): place the PLL
   unit in the middle column against the can's east side and turn it so its VTUNE and RF_FB pins face the can and its digital pins face the MCU;
   if the can's turn puts the varactor feed R204 on the far side, report the VTUNE length of each can orientation and take the shorter; the
   tank's 3 mm keep-clear stays. Every MCU line (PLL, converter, bias DACs, sense) comes down the middle and right.
   Converter spacing (owner, 19 December 2026: "mirror the 8.6 V layout if you don't like that inductor; the final 8.6 V trace is well filtered"):
   no fixed distance; U9's layout may be mirrored so its inductor and SW nodes face away from the PLL and VCO, and only the filtered V_PA runs
   toward them (PRD 06 §5, PRD 01 §3); report the inductor's distance to the PLL and the can. Post first the placement
   picture with the open connections as black straight lines from pad to pad (as `/tmp/.../fe_open.png` was drawn: DRC unconnected items resolved
   to their pads or track ends, board coordinates, no crop offset), then the routed result the same way; commit on the branch; update this item.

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
   Solve 2 (geometry 40d83d41, 52.2 min, 47 GB peak; 3.64 M unknowns, adaption not converged, remaining 1.35; gradient check 1.8e-5):
   every electrical row met in the field: 2f −40.6, 3f −70.9, 4f −84.9, 5f −85.6, 6f −83.1, 7f −61.0 dBc; battery-to-RF 51.6 / 51.0 / 51.5 %;
   |Γ| at RF_OUT 0.065 / 0.092 / 0.092; drive margin +2.20 / +2.67 dB; loop 0.73, GRF2013 |Γ_in| 0.94; stage 05 11.91 mm; clearance 0;
   MISSED: both stages with J1 17.66 mm wide (15). Match loss 0.61 dB (information). The step from it (T1 fold to the end of its range,
   +0.366 mm; C2 1.8, C_BLK 33, C_BYP 33 pF) narrows to 16.93 mm predicted, every electrical row still met; stored, geometry 77207927,
   solve 3 started 19 December 2026. The width cannot reach 15 mm by the step (T1 fold and gate trace only): about 1.9 mm stays over.
   Owner (20 December 2026): "that 17 mm is not important; on the system board the PA sits rotated −90° with FL1 and FL2 above it, the room is
   loose". The 15 × 15 mm limit for both stages is dropped (owner's change of limit; stage 05 keeps 12 × 12 mm); the board placement governs.
   Solve 3 (77207927) only pulled the width, so it is moot: stopped. Do: design of record is solve 2, geometry 40d83d41 (every electrical
   row met). Revert the step of a640130 (inputs back to 40d83d41, C_BLK/C_BYP as solved there, within {33, 47} pF), remove the width
   condition from `lengths.py`, `analyse.py` and the PRD 05 rows (§1 line "together fit in 15 × 15 mm", the conditions list, the extent row:
   report the width as information), confirm `field.load()` finds 40d83d41 and `analyse.py` ends PASS, update `input_stage.py`/INPUT_STAGE.md
   and the prototypes README to the same, commit, then do item 26 (merge vpa-pfm) and tell the layout (item 6) the block outline
   17.66 × 11.91 mm.
   Left: lengths.py (check of the step, next step) and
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
