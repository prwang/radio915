# Backlog

One task at a time: the task under "Now" is worked on, the others wait in this order. A finished task is deleted here; its result is in the PRD it names.

## Now

- **B2. Harmonics and match of stage 05.** The 3f open is missing (\|Z(3f)\| 50 Ω against 240 Ω) because the drain connection shared by CH, LF and T1 is
  0.54 nH in the field solution and 0.20 nH in the network program (PRD 05 task 05-EM-2). Trace lengths and loop heights bring 2f from −26.9 to −69.2 dBc
  but not 3f, at 0.307 dB of loss (limit 0.25); that point is not adopted. The topology stays. Next: (a) wider neck, eight source vias, CH 0.3 mm nearer
  the die: 0.35 nH (variants on branch `drain-connection`); (b) re-design with that value, CH near 4.7 pF, part to be verified in stock; (c) confirm with
  `field.py`, `analyse.py` and `lengths.py`, with the loss and band-edge terms in the objective and the adaption's limit of 1.5 M unknowns raised.

## Next

- **F2. Front end: close the gain budget and the models of the digital IF modulator.** The driver's gain does not close (PRD 04 task 04-SIM-2): from
  the −5.60 dBm that the two SAWs give it, the GRF2013 on 3.3 V must reach 19.53–19.89 dB compressed on the three channels and gives 17.79–17.87 dB at
  24.1 mA; the current that would give the gain breaks SYS-3, and `output_network_printed.py` finds no feasible point. The owner decides how it is
  closed. Then, in this order: the MCA1-24LH+ datasheet (03-DAT-1); test the 78 Mbit/s stream on an STM32U545 board (07-BENCH-1); measure the switched ring (03-MEAS-1); bias Q2c for +6.3 dBm and size the
  PLL tap within the 0.3 dB line allowance (02-SIM-1, 01-EM-1); measure the varactor's C–V curve and Kvco and re-run `vco_tank.py` and
  `pll_loop_filter.py` with it (02-SIM-1, 02-MEAS-1): on the datasheet table the tank meets 02-1 and the loop meets 01-1 with 2.4 % and 3.7 % to
  the crossover limits, with the charge-pump current set per channel (02-SIM-2, 01-SIM-3); Q of the IF filter inductors at 15 MHz (03-DAT-2); patterns for 2 Mchip/s (03-SIM-2).
- **B1. Stage 05 result on the new mesh.** The refinement is done (4.9 times fewer unknowns at the same error, PRD 05 task 05-EM-2). The production solve with the
  26-frequency sweep, its report and mesh pictures wait for the decision that the solver is settled (B4).
- **B4. Solver speed.** Target set by the owner: 65 % of the peak. Peak measured: 16 flops per cycle at 3.26 GHz on 16 cores, 834 Gflop/s. Reached and merged: the
  factorisation 8.7 s, 524 Gflop/s (was 16.7 s, 305), 65.3 % of 803 Gflop/s (the peak at 3.14 GHz that the target was stated against), 62.8 % of the measured peak.
  On 16 busy cores this machine allows the kernel about 80 % of the peak (`src/em/profile/ANALYSIS.md`), so the factorisation reaches 77 % of what 16 cores can do.
  Left: run-to-run variation (up to 4 Gflop/s between runs of one build), barriers at the top of the tree, scaling, METIS ordering on one core (6.9 s per mesh).
- **B6. Cost of a refinement pass outside the factorisations.** One pass on the converged stage 05 mesh (1.79 M unknowns, three frequencies) takes 48.8 s
  (`src/em/stage05/ngsolve/pass_timing.py`, `results/pass_timing.txt`): solver 35.3 s (METIS 6.8 s on one core, three factorisations of 8.8 s, solutions),
  error indicators 9.2 s (integrands compiled to C++ by NGSolve), assembly 3.8 s (the matrices taken as NGSolve stores them, rows already in order), edge
  splits and the new mesh 0.8 s. Left outside the solver (`pass_profile.py`, `results/pass_profile.txt`): the 12 projections of the fields for the
  indicators, 3.5 s on 16 cores; numpy over the 150 M stored entries, 1.6 s on one core; writing the 5.5 GB of matrix files, 1.1 s.
- **B3. NGSolve worker threads poll while they wait** (`taskmanager.cpp`: `sched_yield` and short sleeps). Make them block, rebuild, add the patch to
  `src/env/`. `src/CLAUDE.md` rule 8.
- **B5. Remaining mesh error.** The 915 MHz impedance gains less from the refinement than the harmonics (3.2 against 4.9 times). Order 4 on stretched elements, or a
  closer look at which edges carry the rest.
- **B7. Adaptive frequency sweep.** Research on branch `worktree-agent-a29fb18aa3d23fb92` (not merged; `src/em/research/adaptive_sweep/README.md`):
  a Galerkin reduced model on the port solutions of the solved frequencies (the method of Palace's adaptive sweep; the surface impedance stays an exact
  scalar), the next frequency chosen by rational interpolation, stopped when the model predicts the next solution within tolerance; passive and
  reciprocal by construction. Estimate from a synthetic model and the stored 26 points: 7 to 10 solutions for 0.5–6.4 GHz instead of 26, 8 to 14 for
  0.5–10 GHz. Little wall time is saved now (about 260 s against 120–240 s; one ordering needs `mumps_ports.c` to stay alive between frequencies); the
  gains are a stated accuracy, Z at any frequency and the 0.5–10 GHz check. Unverified on our 3D model: the solve count, the memory of the basis
  (about 2.3 GB) and the cost of the projection.
