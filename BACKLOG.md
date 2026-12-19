# Backlog

Open tasks, numbered. "Now" is being worked on; "Decisions" wait for the owner; "Next" waits in this order. A finished task is deleted here;
its result is in the PRD it names. Numbers are not reused.

Each item is the complete brief of its task: an agent is started with "Do the backlog issue #N" and nothing more (owner, 19 December 2026), so
the item states the goal, the files, the limits and what to report, and `src/CLAUDE.md` applies to every item. The agent updates its item (state,
result, what is left) in the same commit as its work, and deletes it when the task is finished.

## Now

2. **Copper field solve of the current geometry:** `nice -n 19 python3 field.py` in `src/em/stage05/ngsolve` (layered: key = geometry + solver code; about 45–55 min, peak 40–45 GB), then `analyse.py` (post-processing, 45 s rule). Last solve (809771a, the
   corrected geometry, old coupled solver): 2f −38.4 dBc, 3f −58.0 dBc (|Z(3f)| 122 Ω against 204 Ω in the circuit model, probably the T1 fold),
   battery-to-RF 49.4 / 50.0 / 50.3 % at 902 / 915 / 928 MHz, |Γ| at RF_OUT 0.32–0.39 (limit 0.10); 4f–7f, drive margin, stability, layout met.
3. **Field steps** of stage 05 and the input stage until every judged row holds in the field: mask, battery-to-RF ≥ 50 % per channel, |Γ| ≤ 0.10 at
   RF_OUT, drive margin, 6 V gate rating, stability, 15 × 15 mm and the layout rules (PRD 05).
5. **Mesh refinement stops at its unknowns cap** before its two-pass criterion (remaining error 0.8–1.3 tolerances at 3.3–3.6 M unknowns; the
   port-level goals of `field.py` behave the same, 0.95 at 3.34 M). Resolve before acceptance.
6. **Front-end KiCad layout: narrower floorplan, then the between-stage routing** (branch `frontend-layout`, worktree
   /home/ubuntu/tx915_frontend, `src/pcb/`). Owner (19 December 2026, `src/pcb/floorplan_owner.webp`): board as narrow as the blue box,
   VCO can and PLL turned into the left column, U2 stays top right, V_PA converter bottom middle, PA block left with J1 brought to it.
   **Done (19 Dec):** board 52.0 x 53.0 mm (2756 mm², was 4770); placement legal and committed: can turned a quarter clockwise with the
   LO line along its bottom (C218, R213, RJ1 now 1206) into the mixer; PLL turned a quarter anticlockwise below it; MCU, U2, mixer, SAWs,
   IF modulator in place; PA block at (43.0, 37.4) with its DC pads moved to its top edge and V_PA to its bottom edge, J1 below its
   output; the cell pads J3 moved to the free top-right corner; the V_PA converter, filter, shunt, sense and VP LDO in the bottom band.
   RJ2, RJ4, RJ7 removed; RJ3 and RJ5 became 1206 crossings (RJ3 over the SAW-to-SAW line, RJ5 over the cell line). MCU pins
   re-assigned for the new crossing directions (README table). Router reworked for the geometry (edge lanes for V_CELL and the +3.3 V
   trunk round the can, can feed, rotated tank keep-out, channel under the can reserved for the PLL lines). Placement picture and the
   routed top copper posted. **State:** 34 open connections (11 inside stages, mostly the crowded bottom band), DRC 3 clearance errors
   (drawn +2V8_SYN loop next to RJ5, VG_BUF at R622), parity 0, ERC 0, L2 without tracks, no dangling copper. U9 is 0.5 mm from the
   PLL parts and 13.7 mm from the can: the 20 mm of PRD 01 §3.2 / PRD 06 §5 is not met in this floor plan (owner to note).
   **Left:** draw the MCU-PLL lines (pins 2-4 through RJ1 to U1 11-13), REF/MUXOUT and the converter control and sense lines through the
   mixer body; draw the bottom-band power path (V_PA_RAW bus, V_PA_F, V_PA to the block's bottom pad); bridges still needed (README
   "Open connections"): V_CELL over VRM_EN/PG/TRIM at U9, one in each DAC line (VG_TRIM, DRV_TRIM) over STREAM / U10 supply / VPA_SENSE,
   +5V0_VP over the PLL lines to R102; each a stocked 1206/0603 (RC1206JR-070RL, RC0603JR-070RL checked), parts-log row and screenshot.
   DRV_TRIM / VG_FINAL wait for the PA block. Then report board size and open connections by stage pair, post, commit, update this item.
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
