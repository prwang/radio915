# Backlog

One task at a time: the task under "Now" is worked on, the others wait in this order. A finished task is deleted here; its result is in the PRD it names.

## Now

- **B4. Solver speed: 95 % of the theoretical peak.** Target: the MUMPS factorisation at 95 % of the theoretical floating-point peak of all cores
  (about 800 Gflop/s). Now 258 Gflop/s (32 %) at 950 k unknowns. Analysis and three patches, none run yet, on branch `worktree-agent-a00d49978d7c9cc5f`
  (`src/em/profile/ANALYSIS.md`): its estimate with all fixes is 440 Gflop/s (55 %), and about 65 % is its ceiling for a matrix of this size, so the target needs a
  decision. Run its seven experiments one by one, alone on the machine: own `zgemm` kernel first (largest share), then pivot search inside the block.
  Also METIS ordering on one core.
- **B7. Two spinning waits in the solver** (`src/CLAUDE.md` rule 8): the global lock of `GOMP_atomic_start` in MUMPS (3.6 % of the cycles; `KEEP(399)` = 1 avoids
  it) and OpenBLAS polling outside parallel regions (`openblas_set_num_threads(1)`). Experiments 5 and 6 of the same analysis.
- **B1. Stage 05 result on the new mesh.** The refinement is done (4.9 times fewer unknowns at the same error, PRD 05 task 05-EM-2). The production solve with the
  26-frequency sweep, its report and mesh pictures wait until B4 and B7 are settled.

## Next

- **B2. Second harmonic of stage 05.** 2f at the load is −25 dBc against −70 dBc in the field solution; the capacitor branches resonate too high.
  First estimate: C2 +0.67 mm, C4 +0.62 mm, CH +0.47 mm, C3 −0.09 mm. Tune the five lengths, then the loops if needed, with exact shape
  gradients (`lengths.py`) on one moving mesh plus a fixed correction from a fine mesh. PRD 05 tasks 05-EM-2 and 05-OPT.
- **B3. NGSolve worker threads poll while they wait** (`taskmanager.cpp`: `sched_yield` and short sleeps). Make them block, rebuild, add the patch to
  `src/env/`. `src/CLAUDE.md` rule 8.
- **B5. Remaining mesh error.** The 915 MHz impedance gains less from the refinement than the harmonics (3.2 against 4.9 times). Order 4 on stretched elements, or a
  closer look at which edges carry the rest.
