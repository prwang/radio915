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
- **B6. Cost of a refinement pass outside the factorisations.** One pass on the converged stage 05 mesh (1.79 M unknowns, three frequencies) takes 48.8 s
  (`src/em/stage05/ngsolve/pass_timing.py`, `results/pass_timing.txt`): solver 35.3 s (METIS 6.8 s on one core, three factorisations of 8.8 s, solutions),
  error indicators 9.2 s (integrands compiled to C++ by NGSolve), assembly 3.8 s (the matrices taken as NGSolve stores them, rows already in order), edge
  splits and the new mesh 0.8 s. Left outside the solver (`pass_profile.py`, `results/pass_profile.txt`): the 12 projections of the fields for the
  indicators, 3.5 s on 16 cores; numpy over the 150 M stored entries, 1.6 s on one core; writing the 5.5 GB of matrix files, 1.1 s.
- **B2. Second harmonic of stage 05.** 2f at the load is −25 dBc against −70 dBc in the field solution; the capacitor branches resonate too high.
  First estimate: C2 +0.67 mm, C4 +0.62 mm, CH +0.47 mm, C3 −0.09 mm. Tune the five lengths, then the loops if needed, with exact shape
  gradients (`lengths.py`) on one moving mesh plus a fixed correction from a fine mesh. PRD 05 tasks 05-EM-2 and 05-OPT.
- **B3. NGSolve worker threads poll while they wait** (`taskmanager.cpp`: `sched_yield` and short sleeps). Make them block, rebuild, add the patch to
  `src/env/`. `src/CLAUDE.md` rule 8.
- **B5. Remaining mesh error.** The 915 MHz impedance gains less from the refinement than the harmonics (3.2 against 4.9 times). Order 4 on stretched elements, or a
  closer look at which edges carry the rest.
