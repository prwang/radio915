# Backlog

Open tasks, numbered. "Now" is being worked on; "Decisions" wait for the owner; "Next" waits in this order. A finished task is deleted here;
its result is in the PRD it names. Numbers are not reused.

Each item is the complete brief of its task: an agent is started with "Do the backlog issue #N" and nothing more (owner, 19 December 2026), so
the item states the goal, the files, the limits and what to report, and `src/CLAUDE.md` applies to every item. The agent updates its item (state,
result, what is left) in the same commit as its work, and deletes it when the task is finished.

## Now

1. **Layered field solver** (branch `layered-field`, agent running). The field solve depends only on the copper: its checkpoint key is a
   canonical geometry hash (copper polygons, vias, port sheets at 1 nm, stackup) plus the solver code, never a design program or result
   (`em.model_code()` today lists `drain_hb.py`, `input_stage.py`, drive and part results). Output stored per geometry: the 21-port Z over the
   sweep, dZ/dp of every copper unknown at the 21 step frequencies (adjoint, `fem.shape_gradient`), the moved-mesh gradient check, mesh history.
   Mesh refined for port-level goals with fixed per-port-type tolerances (no part values), within about 1.3 times today's unknowns; report the
   trade if not. Part models (capacitor sites) keyed by site geometry. Post-processing on stored results, seconds, 45 s rule: terminations, die,
   `drain_hb`, driver, efficiency, masks, stability, acceptance (`analyse.py`) and the step (linear model of Z in the copper unknowns, circuit
   and balance exact on top, no Hessian). Old coupled paths and `dry_step.py` removed (rule 9). Tests: the ported stage-05 tests; a decoupling
   test (part value, driver level, `drain_hb` parameter leave the key; a printed length changes it); a toy FEM store-and-read test. Docs: PRD 05
   05-EM-2. Report the commands for the field solve, acceptance, step and re-solve, with memory and time.
2. **Copper field solve of the current geometry** with the layered solver (task 1), then acceptance as post-processing. Last solve (809771a, the
   corrected geometry, old coupled solver): 2f −38.4 dBc, 3f −58.0 dBc (|Z(3f)| 122 Ω against 204 Ω in the circuit model, probably the T1 fold),
   battery-to-RF 49.4 / 50.0 / 50.3 % at 902 / 915 / 928 MHz, |Γ| at RF_OUT 0.32–0.39 (limit 0.10); 4f–7f, drive margin, stability, layout met.
3. **Field steps** of stage 05 and the input stage until every judged row holds in the field: mask, battery-to-RF ≥ 50 % per channel, |Γ| ≤ 0.10 at
   RF_OUT, drive margin, 6 V gate rating, stability, 15 × 15 mm and the layout rules (PRD 05).
4. **Driver gain closure** (branch `lo-driver-opt`, WIP 86e51bc; PRD 04 task 04-SIM-2). The LO level at the mixer (+6 to +10 dBm) and the GRF2013
   current are design variables of `output_network_printed.py` with the network. Least shortfall so far: LO +9.9 dBm, 24.4 mA, 928 MHz 0.26 dB short
   of compressed gain, 902 MHz battery-to-RF 49.997 %. Left: gate swing per channel as a variable with +28.0 dBm as a condition (the balance has no
   root at some trial points); a maximum-shortfall stage that reports the shortfall per channel; convergence on tolerance, not on the wall clock (two
   identical runs); documents.
5. **Mesh refinement stops at its unknowns cap** before its two-pass criterion (remaining error 0.8–1.3 tolerances at 3.3–3.6 M unknowns). Resolve
   before acceptance (with task 1's goals).
6. **Front-end KiCad layout, between-stage routing** (branch `frontend-layout`, worktree /home/ubuntu/tx915_frontend, `src/pcb/`). State
   (19 December 2026): inside each stage 0 open connections, no dangling copper, DRC 0, parity 0, ERC 0; between stages **11 open** (was 17).
   Done: stage 03's +3.3 V fed from U4 through the mixer body, C11/L11 1.1 mm south; PLL_LE, PLL_DATA, PLL_CLK, REF_MCU drawn in fixed
   order, no bridge (R105 now a 0603 whose gap carries +2V8_SYN); MUXOUT U6-U1 and U11-U6 through one 1206 bridge RJ7 (RC1206JR-070RL,
   stock-checked, parts-log row and screenshot), MUXOUT moved to PA2 (pin 12). Left (README "Open connections", with the crossings each
   needs): 01/06 +5V0_VP to R102; 03/07 STREAM; 06/07 VG_TRIM, DRV_TRIM, IDQ_SENSE, VRM_EN, VRM_TRIM, VCELL_SENSE; 07/tr VPA_SENSE;
   05/06 DRV_TRIM_G and VG_FINAL wait for the PA block. Not done: the re-placement of the stage 06/07 control parts (U11-U15, U14/R611,
   VCELL divider): every placement tried leaves U11's inputs and output across the MCU's south lines and U10 (STREAM) south-west of
   the others, so it needs U11, the PA-bias column and the MCU pin map moved together (floor plan). Next: either that, or bridges:
   one 1206 each in PA_EN and MUXOUT over the pin-15..18 lines, then about one to two 0603/1206 per remaining line (about 12).
   Unchanged rules: floorplan, SAW / driver / LO-stage parts, L2 without tracks, dangling items set to error. Then the field-solved
   PA block in place of its keep-out (later item).

## Decisions (owner)

7. **SYS-5** in PRD 00 reads ≤ −69 dBc for 2f–7f; the design mask is 2f −40, 3f–6f −70, 7f −55 dBc. Rewrite SYS-5 to the mask?
8. **02-4, LO stage current ≤ 3.5 mA.** With the SAV-541+ drain held to its 5 V rating on +3.3 V RF the stage runs at about 24 %: 5.3 mA at +6 dBm,
   13.4 mA at +10 dBm; 3.5 mA gives +4.2 dBm. Raise the limit, or another LO-stage part.
10. **R_L sized for the typical part** instead of the RDS(on)-maximum part at the lowest V_PA (`src/CLAUDE.md` rule 4: no design on tolerance corners
    before samples). Reported effect: R_L 62.7 Ω, drain efficiency 80.9 % against 77.9 %, drive +0.6 dB; no help to the driver's gain.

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
