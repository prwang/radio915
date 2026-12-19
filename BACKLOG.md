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
   Item 26: the MCU's VRM_MODE and VRM_TRIM lines go (PS/SYNC of U9 tied high, no V_PA set-point trim, PRD 06 §2.1, PRD 07 §1): remove them
   from the schematic and the board.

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
   and the steps improve them, at most three field solves, posting each step picture before its solve. Output port (owner, 19 December 2026: one design, "the next field solve has the output port modeled as a U.FL + vias + same-plane ports"): the load port P2 is J1 itself in the field model, the KiCad footprint the layout uses (`Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical`, KiCad's standard library, pad sizes and positions read from that file) with its ground pads tied to L2 by vias, and the port a same-plane lumped port from the centre pad to its ground pads (the 50 Ω reference of the connector), in place of the present load port; J1 inside the 15 × 15 mm outline, the output trace from the network to J1's centre pad a stated unknown or fixed length; the field key changes with it, so the next solve is at that geometry (post its picture first). Commit each step; update this item and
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
   stays and the d80f09a1 field stays usable. (3) Done: stored design back to d80f09a1 (56 / 68 pF), step re-planned and stored (item 3: geometry
   afbff976). Z_in at RF_OUT, design case (passive + feedback = Z_in): 915 MHz field 31.6 − j20.6 + (−4.9 + j4.9) = 26.7 − j15.7 Ω (|Γ| 0.359) →
   step 55.2 + j13.3 + (−6.1 − j14.5) = 49.1 − j1.2 Ω (0.015); 902 MHz 29.4 − j16.3 → 51.9 + j6.6 Ω (0.067); 928 MHz 24.4 − j14.9 → 44.7 − j6.6 Ω
   (0.089). Carried at 915 MHz (each unknown alone, passive / feedback): L_D height −1.08 mm +11.6 + j6.3 / −4.0 − j2.5 Ω, C_BYP 68→36 pF
   +8.8 + j5.2 / −3.7 − j2.8, C_BLK 56→39 pF +8.3 − j2.8 / −2.3 + j0.1, the output network's unknowns below 1 Ω each, and together beyond the sum
   −5.0 + j25.2 / +9.5 − j13.5 (the match is resonant). The 0.51 nH of the ground return at RF_OUT (diagnosis 3) has no unknown: the step
   compensates it with L_D and the capacitors. Match loss (information) 0.90 / 0.94 / 0.87 dB. (4) Blocked by J1 (below): no solve started;
   pictures at the step: `results/lengths_step.png`, `results/final_stage_em_3d.png`. J1 inside 15 × 15 mm does not fit at the step: both stages
   are 14.96 × 11.91 mm (x from −4.51 to 10.45, the outline counts node C + 0.3 mm; the 50 Ω line beyond it is outside both outlines today).
   J1 (pads x −2.05 … +1.10, y ±2.0 mm about its origin) with its centre pad at node C's end makes both stages about 16.8 mm wide; at the end of a
   trace of length l, 17.8 + l mm. Below L3 (centre pad up, both stages 13.98 mm high) its feed has 0.35 mm between L3 and the outline edge for
   about 3.3 mm (about 2.5 nH in series), and J1's upper ground pad blocks that side; the empty region above the output network (x 2.4–8.8,
   y 2.4–7.0) holds J1 without growth, but its feed would cross the C4 stub. These are estimates, not yet a drawn layout check. Asked the owner
   which placement (coordinator, 19 December 2026). Left: that
   decision, J1 in `final_stage.py` (pads, ground vias, same-plane port P2, laminate past J1, field.motion's +x ramps), its picture, the solves
   (≤ 3), `input_stage.py` with the calibrated gate model (it redesigns the copper the field holds: waits for the field-step design), and with it the
   figures it produces: INPUT_STAGE.md's drive table, PRD 07's hot margin +1.38 dB, `results/input_stage.json` / `.txt` (PRD 04 / 05 / 06 drive
   tables and `efficiency_budget.py` are rerun with 0.164 nH), `test_step.py` over 45 s at the stored step (24 s at d80f09a1; at the step its first try fails the layout check and the SLSQP after the
   ranges are drawn in does not end inside the limit, cause not found). Control of the item-4 scratch run: with L_S 0.25 nH the same copy gives the
   committed FAIL (928 MHz −0.16 dB).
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
   State (branch `vpa-pfm`, worktree /home/ubuntu/tx915_vpa_pfm; `src/prototypes/vpa_pfm.py`, 12 s, RESULT PASS): no judged limit bites, so
   V_PA is in power save in every place (PRD 00, 04, 05, 06 §2.1 and §2.1.1, 06-2/4/7, 07 without VRM_MODE and VRM_TRIM, BOM, both READMEs,
   INPUT_STAGE.md, `efficiency_budget.py` on Figure 13, `epc2038_sizing.py` window -1/+3 %, `vrm_spec.py`, `run_all.sh`); items 4, 6, 11, 24
   and 27 updated. Bursts: SLVSC58B Figures 32 / 34 (the only PFM ripple figures, 5 / 12 V in; none at 3.0-4.2 V): 0.58 A in a burst, TI's
   board 10-13 uF. The loop stepped in time (comparator, burst current into C_OUT, the 1 uH + 22 uF post-filter, the final's load) over
   3.0-4.2 V, 90-110 mA, 14-66 uF and 20 / 50 mohm DCR: bursts 9-104 kHz, 50-55 mV p-p at the converter, 3.6-47.9 mV peak at the feed (the
   filter, resonant at 34 kHz, rings with the bursts), -52.9 dBc per sideband at most (AM 9.4 %/V, AM-to-PM 0.21 deg/V, stored network).
   Error vector 3.4 % (as with a constant supply; SYS-7 10 %); outside 902-928 MHz -28.2 dB and from 960 MHz -71.3 dBc/MHz unchanged;
   switching inside a burst -138 dBc; harmonic mask met at 8.643 and at the typical 8.730 V (the stored network sits on its active rows at the
   set-point, +0.003 dB inside output_network_printed.py's -0.004 dB; at 8.730 V they move by -0.37 / -0.74 dB; the stray x1.2 rows of the
   harmonic balance exceed the mask at the set-point already, a pre-existing state the program judges on its current-ratio model). Window
   8.541-8.918 V; crest 8.975 V at the converter (9.0 V); output at most +28.81 dBm; PSD +5.7 dBm / 3 kHz. Efficiency (Figure 13, 110 mA)
   86.6 / 88.1 / 89.1 % against 85.5 / 86.0 / 86.4 %: battery-to-RF on the stored network +0.5 / +0.9 / +1.3 points at 3.0 / 3.7 / 4.2 V at
   the set-point, +0.2 / +0.6-0.7 / +0.9 at the typical 8.730 V (902 MHz: 50.3 / 50.6 / 50.8 % -> 50.5 / 51.2 / 51.6 %); design point of the
   budget 50.6 / 51.3 / 51.8 %. Requirements that are not computed: VP-to-VTUNE rejection >= 32 dB (LDO, ADF4106, loop) and gate-bias buffer
   + LDO supply rejection >= 32 dB at 9-104 kHz (06-CHK-1, 06-MEAS-1, open question 7). Decisions for the owner: item 27.
   Left: merge into `drain-connection`. Not done: item 25's field solve (field.py at ff03deac) is running in the main tree; merge when it has
   ended and item 25 has committed: merge drain-connection into `vpa-pfm` again, re-run the chain under `timeout 45` (without storing a moved
   network), `git merge --ff-only vpa-pfm` in the main tree, retire the branch and worktree, delete this item. The field keys do not depend on
   drain_hb or the budget (field.py), so no field solve is recomputed; the field rows of items 3 and 25 (battery-to-RF) use `hb.ETA_VRM` and
   move by about +0.9 point with the merge, to be refreshed by readout (`analyse.py`), not by scaling.