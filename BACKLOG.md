# Backlog

One task at a time: the task under "Now" is worked on, the others wait in this order. A finished task is deleted here; its result is in the PRD it names.

## Now

- **B1. Stage 05 result on the new mesh.** The refinement is done (4.9 times fewer unknowns at the same error, PRD 05 task 05-EM-2). The production solve with the
  26-frequency sweep, its report and mesh pictures wait for the decision that the solver is settled (B4).

## Next

- **B4. Solver speed.** Target set by the owner: 65 % of the peak. Peak measured: 16 flops per cycle at 3.26 GHz on 16 cores, 834 Gflop/s. Reached and merged: the
  factorisation 8.7 s, 524 Gflop/s (was 16.7 s, 305), 65.3 % of 803 Gflop/s (the peak at 3.14 GHz that the target was stated against), 62.8 % of the measured peak.
  On 16 busy cores this machine allows the kernel about 80 % of the peak (`src/em/profile/ANALYSIS.md`), so the factorisation reaches 77 % of what 16 cores can do.
  Left: run-to-run variation (up to 4 Gflop/s between runs of one build), barriers at the top of the tree, scaling, METIS ordering on one core (6.9 s per mesh).
- **B6. Cost of a refinement pass outside the factorisations.** One pass on the converged stage 05 mesh (1.79 M unknowns, three frequencies) takes 72 s
  (`src/em/stage05/ngsolve/pass_timing.py`, `results/pass_timing.txt`): solver 35.6 s (METIS 6.8 s on one core, three factorisations of 8.8 s, solutions),
  error indicators 27.4 s, assembly 8.7 s, edge splits and the new mesh together 0.8 s. Where the time goes (`pass_profile.py`, `results/pass_profile.txt`):
  - Assembly: 2.4 cores. NGSolve's own assembly is 0.9 s on 12 cores; the other 7.8 s is numpy on one core (conversion to coordinates, sorting 76 M keys,
    matching the four patterns, files). Use the matrices as NGSolve stores them, already in row order on one pattern: about 2 s, a margin of about 6.5 s.
  - Indicators: 16 cores, 60 integrals and 12 projections over the mesh. Per field (six fields) on the start mesh: the gradient tensor 45 % (nine separate
    integrals, each evaluating the same gradients again), the jumps on the faces 30 %, the projections 15 %, the volume residual 10 %. One evaluation of all
    nine tensor entries per field, at the points of the integration rule, would cut the tensor to about a ninth: a margin of about 10 s. Compiled integrands
    fail in this NGSolve build (`Compile()`: "cannot GetIndirect"; `realcompile`: `ngscxx` not on the path), so that route is not counted.
  - Together a pass of about 55 s instead of 72 s; the three factorisations and METIS (33 s) stay.
- **B2. Second harmonic of stage 05.** 2f at the load is −25 dBc against −70 dBc in the field solution; the capacitor branches resonate too high.
  First estimate: C2 +0.67 mm, C4 +0.62 mm, CH +0.47 mm, C3 −0.09 mm. Tune the five lengths, then the loops if needed, with exact shape
  gradients (`lengths.py`) on one moving mesh plus a fixed correction from a fine mesh. PRD 05 tasks 05-EM-2 and 05-OPT.
- **B3. NGSolve worker threads poll while they wait** (`taskmanager.cpp`: `sched_yield` and short sleeps). Make them block, rebuild, add the patch to
  `src/env/`. `src/CLAUDE.md` rule 8.
- **B5. Remaining mesh error.** The 915 MHz impedance gains less from the refinement than the harmonics (3.2 against 4.9 times). Order 4 on stretched elements, or a
  closer look at which edges carry the rest.
