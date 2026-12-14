# Backlog

One task at a time: the task under "Now" is worked on, the others wait in this order. A finished task is deleted here; its result is in the PRD it names.

## Now

- **B1. Goal-oriented mesh refinement (stage 05 field model).** Refine at 915, 1830 and 2745 MHz for the drain impedance and the transfer to the
  load with the capacitors attached. Target: 4 times fewer unknowns than the port-by-port indicator at the same error. Done when both are compared
  against a better reference solution. PRD 05 task 05-EM-2.

## Next

- **B2. Second harmonic of stage 05.** 2f at the load is −25 dBc against −70 dBc in the field solution; the capacitor branches resonate too high.
  First estimate: C2 +0.67 mm, C4 +0.62 mm, CH +0.47 mm, C3 −0.09 mm. Tune the five lengths, then the loops if needed, with exact shape
  gradients (`lengths.py`) on one moving mesh plus a fixed correction from a fine mesh. PRD 05 tasks 05-EM-2 and 05-OPT.
- **B3. NGSolve worker threads poll while they wait** (`taskmanager.cpp`: `sched_yield` and short sleeps). Make them block, rebuild, add the patch to
  `src/env/`. `src/CLAUDE.md` rule 8.
- **B4. Solver speed: 95 % of the theoretical peak.** Target: the MUMPS factorisation at 95 % of the theoretical floating-point peak of all cores (now about
  300 to 320 Gflop/s; `zgemm` alone on 16 cores reaches 465). Find why the arithmetic units are not filled as in `zgemm`, from the profile in
  `src/em/profile/`, then fix in order of gain. METIS ordering on one core (19 s at 2.4 M unknowns) is part of it. Analysis is done offline in a separate
  worktree and does not run heavy jobs beside the field solutions.
- **B5. Edge-graded elements along the copper** (`hpref`, `RefineHP` after the adaption): trial only, compare the error at equal unknowns.
- **B6. KiCad MCP server does not connect.** Needed for the board layout.
