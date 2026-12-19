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
   Step 1 adopted (`lengths.py`, 42 s): predicts every judged row met, |Γ| 0.016 / 0.095 / 0.092, battery-to-RF 52.1 / 51.2 / 52.1 %, 2f −40.3,
   3f −70.3 dBc; match loss (information) rises to 1.0–1.2 dB; C_BLK 39 pF and C_BYP 33 pF need stock checks. Next: `field.py` at geometry
   a7f41e9b (about 45–55 min), then `lengths.py` (check of the step) and `analyse.py`.
5. **Mesh refinement stops at its unknowns cap** before its two-pass criterion (remaining error 0.8–1.3 tolerances at 3.3–3.6 M unknowns; the
   port-level goals of `field.py` behave the same, 0.95 at 3.34 M). Resolve before acceptance.
6. **Front-end KiCad layout: narrower floorplan, then the between-stage routing** (after item 23; branch `frontend-layout`, worktree
   /home/ubuntu/tx915_frontend, `src/pcb/`). Owner (19 December 2026), marked on `src/pcb/floorplan_owner.webp` (the board picture with the new
   outline in blue): the board becomes as narrow as the blue box, about 57 % of today's width, same height. Inside it, left column top to bottom:
   the VCO block (stage 02 with its shield can) rotated −90°, then the PLL (stage 01, U1 and its loop filter) rotated −90°, with the PLL tap and
   LO path running to the mixer MX1 (green stroke). Top right: the +3.3 V RF converter U2 and its parts stay where they are ("keep 3.3 here
   only"). The V_PA converter U9 and its parts (today right of U2, crossed out) move to the bottom middle ("+8.6 supply"). The PA block moves
   left into the bottom right of the box, J1 brought to it. U11/U13/U15 are gone (item 23). MCU, mixer, SAWs and the IF filter stay roughly where
   they are. Then route: 0 open connections inside stages, as few between stages as reachable; bridges 1206 (several tracks in one pad gap) or
   0603/0805, each a stocked part with a parts-log row and screenshot (`src/CLAUDE.md` rule 11); L2 without tracks; dangling items are errors;
   DRC 0, ERC 0, parity 0. DRV_TRIM_G / VG_FINAL wait for the PA block. Report the board size and the open connections by stage pair; post the
   top-copper picture on the desktop (`DISPLAY=:10`, `src/env/post.py`, detached: it stays open); commit on the branch; update this item.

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
23. **Enable logic moves into the MCU** (owner, 19 December 2026: "MCU control logic or DAC should do the work, most of this logic out"; PRDs 04,
   06 §3 and 07 §§1–3 already rewritten in `drain-connection`, merge them first). In `src/pcb/design.py` (branch `frontend-layout`) remove U11 (AND
   gate), U13 and U15 (analog switches), C623, C626, C627 and the nets PA_EN, PA_EN_G, VRM_PG_G; the DACs are the enables: `VG_TRIM` 0 V and
   `DRV_TRIM` 0 V are off. Gate path: DAC pin with a 100 kΩ pull-down → U12 ×1.25 buffer (R616/R617 kept) → R618 1 kΩ / C625 1 nF filter →
   `VG_FINAL` with R619 100 kΩ pull-down (was 10 kΩ / 100 nF and 10 kΩ, which halved the bias and made a 1 ms ramp). `DRV_TRIM_G` becomes
   `DRV_TRIM` straight to R_EN / VENABLE. MUXOUT and VRM_PG go to MCU pins only (MUXOUT on an EXTI-capable pin). Regenerate schematic and board,
   ERC/DRC 0, parity 0, update `src/pcb/README.md`; then continue item 6 with the freed area and the removed crossings.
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
   **State (19 December 2026, branch `vpa-survey`, worktree /home/ubuntu/tx915_vpa_survey): survey done, owner decides.** No part has a published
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
