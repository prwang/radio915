# Backlog

One task at a time: the task under "Now" is worked on, the others wait in this order. A finished task is deleted here; its result is in the PRD it names.

## Now

- **B2. Harmonics and match of stage 05.** Two Gauss–Newton runs with exact adjoint shape gradients (`lengths.py`; five tuning lengths, then also the
  heights of the three loops; PRD 05 task 05-EM-2). Squared violations 230.6 → 5.25 (the second run's gain is inside its mesh error): 2f −26.9 → −69.2
  dBc, reflection 0.062 → 0.037, \|Z(2f)\| 21.2 → 5.2 Ω. Left: \|Z(3f)\| 50 Ω against 240 Ω. The drain land needs j12.5 Ω at 3f (±6 %) and sees j19.6 Ω;
  the circuit model has j13.5 Ω with the same topology. Shortening CH reaches it but detunes the 2f trap at the drain: the CH branch must do both, and
  a larger CH capacitance is the lever (no verified value between 3.9 and 13 pF). The loss is 0.307 dB (limit 0.25, more than half of the efficiency
  margin; not in the objective yet); T1 is at the 12 mm outline. Next: calibrate the drain neck and pad into the circuit model (05-EM-1 c) and re-design
  the network with it, then a topology change only if that cannot reach the 3f open; the loss and band-edge terms in the objective; the adaption's
  limit of 1.5 M unknowns stopped the last check at 3.1 tolerances.

## Next

- **F1. Smaller synthesizer and modulator** (branch `slim-synth-mod`, `00_system/slim_front_end_study.md`). The one-bit digital IF at 15 MHz, with
  8 stored patterns at 78 Mbit/s, an LC filter and two SAWs, meets the waveform and spectrum limits in simulation. It needs an STM32U545 (Q version, 2.8 V I/O) instead of the
  STM32G431. Design (owner's decision for this study): a 74LVC1G34
  switches the MCA1-24LH+ through 0805CS-222 + 47 pF, 0603CS-R10 ∥ 1000 pF, LO at +6 dBm (§3.10): all channels pass, gain budget +0.1 dB (−0.8 dB at the buffer's limits),
  battery-to-RF 51.1 % at 3.7 V (overhead 231 mW). Next: measure the switched ring, read the driver's gain, re-bias the LO stage, Q of the filter inductors at 15 MHz; then
  simulate direct modulation of the VCO for comparison, test the SPI on a U545 board, then the owner chooses.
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
