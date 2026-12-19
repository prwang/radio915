# PRD 00 — System, stackup, toolchain and conventions

**Product:** 915 MHz transmit-only O-QPSK radio, ≥ +28.0 dBm at the antenna port, battery-to-RF efficiency > 50 % with every converter included, one Li-ion cell (3.0–4.2 V).
**Audience:** Claude Code agents implementing stages 01–07. Read this file first; every stage PRD depends on it.
**Source of truth for the circuit:** the design doc "915 MHz O-QPSK transmitter design". If a PRD and the doc disagree, raise it as an open question; do not silently pick one.
**Source of every calculated value:** the programs in `src/prototypes/` (§4.1). A stage PRD cites the program next to each value it took from one.

---

## 1. System summary

| Item | Value | Source |
|---|---|---|
| Band / channels | 902–928 MHz ISM; channels 903–927 MHz in 1 MHz steps; default 915.000 MHz | requirement |
| Frequency accuracy | Stratum 4 or better (±32 ppm); ≈ ±8 ppm after 10 years (26 MHz TCXO ±2.5 ppm) | requirement |
| Modulation | O-QPSK, half-sine pulses (constant envelope = MSK), 1 Mchip/s default, 2 Mchip/s option | requirement |
| Payload | Packets from a separate video MCU over SPI (PRD 07 §1.1). Video capture, codec and the video MCU are outside this package | requirement |
| Supply | One Li-ion cell, 3.0–4.2 V. A TI TPS63070 buck-boost in power save, set to 8.643 V by a 100 kΩ / 10.2 kΩ 0.1 % divider (8.541–8.918 V with tolerance, typically 8.730 V; crest with its burst ripple 8.970 V, 30 mV below the 9 V end of its output range), feeds the final (V_PA). A second TPS63070, also in power save, makes +3.3 V RF (3.328 V) for the driver, the LO stage, the IF buffer and the three 2.8 V LDOs | requirement; `epc2038_sizing.py`, `vrm_spec.py` |
| Output | +28.0 dBm at the design drive, set per unit (stage 07). The load (R_L = 56.5 Ω) gives +28.0 dBm at 8.54 V with the maximum RDS(on). At 8.64 V the harmonic balance gives +28.88 dBm at ±2.8 V of gate swing; the output across the V_PA window with the driver at its highest current is task 06-SIM-4 | `epc2038_sizing.py`, `final_stage_drive.py` |
| Efficiency target | Battery-to-RF ≥ 50 % (SYS-3), MCU excluded: the judged figure of the design, held on each channel by the output network design together with the driver's conditions. **Open (PRD 04, task 04-SIM-2):** at the stored design (driver 24.1 mA, LO +6 dBm) the GRF2013 does not reach the gain it needs. With the LO at the mixer (+6 to +10 dBm) and the driver's current free, the V_PA converter in power save and the field's source inductance, `output_network_printed.py` meets every condition at LO +9.35 dBm and 20.0 mA (battery-to-RF 52.3 / 51.3 / 52.7 %) with the stage as drawn 12.04 mm wide, outside 12 × 12 mm; nothing is stored until the owner decides how the gain is closed (BACKLOG item 4). Budget at the design point with the driver at 24.1 mA and the LO at +6 dBm (EPC2038 typical curves into an idealised network, output-network allowance 0.25 dB): 51.3 % at a 3.7 V cell and 50.6 % at 3.0 V, with overhead 256 mW (the LO stage's drain swing held to its 5 V rating, PRD 02), drain efficiency 77.9 % and the V_PA converter at 88.1 / 86.6 % (power save, read from TI's curve); it needs η_d × η_VRM ≥ 66.4 %. Overhead 241–370 mW over the driver's 20–56 mA, 256–285 mW over the LO's +6 to +10 dBm | `efficiency_budget.py`, `final_stage_drive.py`, `digital_if_chain.py`, `output_network_printed.py` |
| Regulatory | FCC 15.247 (DTS): 6 dB BW ≥ 500 kHz, ≤ +30 dBm, PSD ≤ 8 dBm/3 kHz; harmonics ≤ −41 dBm EIRP; outside 902–928 MHz ≤ −20 dB against the highest 100 kHz in the band (15.247(d)); in the restricted band from 960 MHz ≤ −41.2 dBm/MHz EIRP, −69.2 dBc/MHz at +28 dBm | `fcc_psd.py`, `digital_if_chain.py` |
| Frequency plan | Digital IF at 15 MHz. LO 15 MHz below the carrier for channels 903–920 MHz (LO 888–905 MHz), 15 MHz above it for 921–927 MHz (LO 936–942 MHz), so the image (30 MHz from the carrier) and its mirror stay below 960 MHz. The one-bit stream runs at 78 Mbit/s = 3 × the 26 MHz TCXO: 78 bits and 15 IF cycles per chip at 1 Mchip/s | PRD 03; `digital_if_chain.py`, `pll_loop_filter.py` |

### Signal chain and level plan (dBm)

| Stage | PRD | In | Out | Rail |
|---|---|---|---|---|
| TCXO + ADF4106 PLL + loop filter; the TCXO also clocks the MCU | 01 | — | — | +2.8 V SYN; charge pump on +5.0 V VP (LDO from V_PA) |
| Colpitts VCO + cascode buffer + LO stage (Mini-Circuits SAV-541+ ×4; varactor MACOM MAVR-001350), 888–942 MHz | 02 | — | +6.3 (LO), −7 (PLL tap) | +2.8 V VCO, +3.3 V RF |
| Digital IF modulator: 8 stored one-bit patterns streamed by the MCU at 78 Mbit/s → Nexperia 74LVC1G34 buffer → LC band-pass at 15 MHz → Mini-Circuits MCA1-24LH+ diode mixer, whose diodes the IF switches | 03 | +6.0 LO (design variable, +6 to +10) | −1.6 | +3.3 V RF (buffer) |
| Two SAWs in series → driver (one Guerrilla RF GRF2013 gain block, no pre-driver; its current is task 04-SIM-2) | 04 | −1.6 (−5.6 after the SAWs) | +14.0 at 915 MHz (+13.9 to +14.3 over the channels); up to +15.6 at a 60 °C board and the lowest V_PA | +3.3 V RF |
| Final: one EPC2038 eGaN FET die (0.9 mm), class F; output network of three printed loops, one folded printed trace and five C0G 0402 capacitors (no wound or chip inductor), inside 12 × 12 mm | 05 | +14.0 (+13.9 to +15.6) | +28.0 at antenna (set by the drive) | V_PA |
| Two TPS63070 converters in power save (V_PA and +3.3 V RF), LDOs, bias | 06 | — | — | — |
| STM32U545CET6Q firmware: packet input from the video MCU, stored-pattern stream over SPI at 78 Mbit/s, scrambler, PLL, sequencing, bias and drive calibration | 07 | — | — | +2.8 V DIG (core from its internal step-down converter) |

Efficiency is the priority. Every decision in stages 04 and 05 is judged by the power drawn from the cell for +28.0 dBm (battery-to-RF efficiency, SYS-3), and the V_PA converter carries only the final's drain current (plus about 1 mA for the charge-pump supply).

**Modulator (PRD 03).** Half-sine O-QPSK has a constant envelope (it is MSK), and over one chip its phase turns by +90° or −90°: with 4 start phases there are 8 one-chip waveforms. They are stored as 8 bit patterns of 78 bits, searched offline; the MCU streams them over SPI at 78 Mbit/s, a logic buffer and a two-resonator LC filter turn the stream into a 15 MHz IF current, and that current switches the diodes of one mixer, so the output follows the LO level. All the modulation is offline: there is no analog baseband and nothing to balance or trim, and the VCO runs 15 MHz away from the transmitted frequency, which lowers its pulling by the final. The LC filter removes the stream's quantisation noise away from the IF; two SAWs are needed because with one the image and the noise that the saturated final mixes above 960 MHz miss the restricted-band limit for 920–927 MHz (`digital_if_chain.py`).

**MCU (PRD 07).** ST STM32U545CET6Q: Cortex-M33 at 160 MHz, LQFP-48, with its internal step-down converter for the core, supply and I/O on +2.8 V DIG. Its SPI sends at up to 80 MHz as master at 2.7 V or more, and its PLL makes exactly 78 MHz from the 26 MHz TCXO (26 / 2 × 24 = 312 MHz, / 2 = 156 MHz system clock, / 2 = 78 MHz), so the bit clock, and with it the IF, is locked to the same reference as the LO.

---

## 2. Stackup (fixed — do not change without approval)

| Layer | Material | Thickness | Notes |
|---|---|---|---|
| L1 (top) | Cu | 35 µm | All RF, components |
| Dielectric | Laminate with Dk = 2.65, Df = 0.003 (user-specified) | 0.762 mm | Use Df = 0.003 in every simulation |
| L2 (bottom) | Cu | 35 µm | Solid RF ground; no routing under RF stages |

Microstrip reference values at 915 MHz. Source: `src/prototypes/microstrip.py` (Hammerstad–Jensen; output in `results/microstrip.txt`). EM must confirm.

| Z0 | Width | εeff | λg | Loss |
|---|---|---|---|---|
| 30 Ω | 4.26 mm | 2.304 | 215.9 mm | 0.88 dB/m |
| 50 Ω | 2.08 mm | 2.190 | 221.4 mm | 0.98 dB/m |
| 70.7 Ω | 1.17 mm | 2.109 | 225.6 mm | 1.13 dB/m |
| 100 Ω | 0.58 mm | 2.032 | 229.8 mm | 1.48 dB/m |
| 120 Ω | 0.36 mm | 1.998 | 231.8 mm | 1.86 dB/m |

Narrow traces used as printed inductors and tuning traces (same source):

| Width | Z0 | εeff | Inductance | Q at 915 MHz |
|---|---|---|---|---|
| 0.30 mm | 128.4 Ω | 1.987 | 0.604 nH/mm | 57 |
| 0.40 mm | 115.8 Ω | 2.004 | 0.547 nH/mm | 67 |
| 0.60 mm | 98.3 Ω | 2.035 | 0.468 nH/mm | 82 |
| 1.00 mm | 77.0 Ω | 2.089 | 0.371 nH/mm | 101 |

Ground stitching: via fence along every RF line edge and around each stage, pitch ≤ 3 mm. Via drill 0.3 mm, pad 0.6 mm unless the stage PRD says otherwise.

---

## 3. Toolchain (open source only)

| Role | Tool | Use |
|---|---|---|
| Sizing prototypes | Python + numpy/scipy, `src/prototypes/` | Starting values for every stage; regression reference |
| Schematic / layout | KiCad 10, driven by the agent through the KiCad MCP server | The agent draws the schematic and does the board layout: placement, routing, zones, DRC. The layout is open. RF geometry is **generated**, never hand-drawn (§4) |
| Firmware | ST vendor package for the STM32U5 series (STM32U545), to be installed under the home directory by the owner (none is installed on the design machine yet) | Compiler, programmer and debugger of stage 07 |
| Parametric geometry | Python 3.14 + OpenCASCADE 7.9 via Netgen's `netgen.occ` | One generator per stage builds the 3D model from `params.yaml` |
| 3D FEM with adjoint (tuning loop) | **NGSolve / Netgen**, complex time-harmonic Maxwell, H(curl) Nédélec elements of order ≥ 2; built from source with one patch (`src/env/build-ngsolve.sh`, `src/env/ngsolve-simd-conj.patch`) so that the integrands of the error indicators compile to C++ (through ccache) | Forward and adjoint solves; shape derivative via NGSolve's automated shape differentiation, projected onto parameter velocity fields (§5) |
| Sparse direct solver of the FEM | **MUMPS** 5.8.2 from source with one patch (`src/env/mumps-arrowheads.patch`: matrix entries into the fronts in one parallel pass), OpenMP threads, no MPI, with METIS, OpenBLAS and our own matrix-product kernel: `src/env/install-mumps.sh`, then `src/env/build-mumps.sh`; `src/em/mumps_ports.c` | One factorisation per frequency serves all ports; waiting threads sleep (`src/CLAUDE.md` rule 8) |
| Adjoint alternative | Firedrake (complex build) + pyadjoint + Fireshape (ROL optimisers) | Only if NGSolve's shape-derivative path blocks progress |
| Independent 3D FEM verification | **Palace** (awslabs/palace), driven solver, lumped and wave ports, Gmsh mesh | Re-solve the final tuned geometry; acceptance numbers come from Palace |
| Optional FDTD cross-check | openEMS (+ gerber2ems from the KiCad Gerbers) | Post-layout broadband check up to 7 GHz |
| Network algebra | scikit-rf | Touchstone I/O, de-embedding, cascading EM blocks with vendor S-parameters |
| Large-signal circuit | **Xyce** harmonic balance; ngspice transient as a cross-check | Stage 05 class F check with an open model built from datasheet data (no vendor model exists or is needed); stage 03 diode ring switched by the IF (ngspice, `diode_ring.py`); stage 04 driver; stage 06 supply transients |
| Optimiser | SciPy (`L-BFGS-B`, `SLSQP`, `least_squares` with user Jacobian) | Gradient-based, bounded |
| Tests | pytest | Every acceptance criterion is a test that reads Touchstone or JSON results |

Pin all versions in `environment.yml`. Record versions in each results file.

---

## 4. Repository layout and data flow

```
tx915/
  src/CLAUDE.md               # binding rules
  src/env/                    # build scripts of the tools (build-ngsolve.sh)
  src/prototypes/             # sizing programs; results/*.txt = last outputs
  src/params/                 # one YAML per stage
  src/geometry/<stage>.py     # params -> OCC solid model + KiCad footprint/zone export
  src/em/<stage>/ngsolve/     # forward + adjoint scripts, results/*.s2p, results/*.json, pictures; cache/ (meshes, fields) is not committed
  src/em/<stage>/palace/      # Palace JSON configs, results
  src/circuit/                # scikit-rf cascades, Xyce decks, models/ (plain-text models only: built from datasheet or own measured data, or ported open vendor netlists)
  src/fw/, src/sim/           # firmware project of stage 07 and its reference models
  src/tests/test_<stage>.py   # acceptance tests
  kicad/                      # project; RF footprints imported from src/geometry/ exports
  docs/<stage>/REPORT.md      # what was done, final numbers, plots, deviations
```

All code relevant to the design is under `src/` and version controlled; every turn of work ends with a commit (`src/CLAUDE.md` rule 7).

Rules:
- `src/params/<stage>.yaml` is the only place a length lives. The geometry generator writes both the EM model and the KiCad copper, so EM and layout cannot drift apart.
- Every EM run writes Touchstone (`.sNp`, 50 Ω reference) plus a JSON with: params hash, mesh stats, solver version, frequencies, objective value, gradient.
- Units: mm, GHz, Ω, dBm. Reference planes named in each PRD as `RP_<stage>_<name>`.

### 4.1 Provenance rule

- A calculated value in a PRD, a YAML file or a report names the program that produced it (`src/prototypes/<name>.py`, later `src/circuit/<name>.py`) and, for results, the stored output file.
- When an input changes (a placeholder is replaced, a part is chosen), re-run the program and commit the refreshed `results/<name>.txt` with the change. Never edit a derived number by hand.
- `src/prototypes/README.md` lists every program, its method, the placeholders inside it and the task that replaces each.
- Values that are datasheet facts cite the datasheet. Values that are engineering estimates are marked "start value".

---

### 4.2 No closed models

User requirement. No stage may depend on an encrypted or licence-bound device model, or on a commercial simulator. Passive values must follow from open data: load line, datasheet capacitance and charge figures, package geometry, and our own linear measurements. A nonlinear simulation is a check, run with a plain-text model. If a nonlinear model would move a passive by more than its tuning range, the design is wrong: raise it instead of buying a licence.

### 4.3 Parts must be sourceable

User requirement. **A part may be named in any PRD or in the design document only if its product page, opened in a live browser, shows it Active and in stock, and a screenshot of that page is kept.** Search-result snippets and fetched page text do not count as evidence of status or stock. A part that fails is NO GO and is replaced before anything else is done with it. The log is `00_system/parts_live_check.md`; the resulting bill of materials is `00_system/BOM_verified.md`. Every task that selects a part (including the op-amps and generic passives that have no part number yet) repeats the check and adds a row. How the agent makes the check: `src/CLAUDE.md` rule 11. Where the only page that opens from this machine shows no lifecycle status (a findchips.com listing), the row says so and the part is flagged in `BOM_verified.md`.

Background: A part that is end-of-life, in a last-buy window or not recommended for new designs does not qualify. Discrete RF bipolar transistors are being discontinued across vendors (NXP BFU5xx: end of life; Infineon BFP and BFR series: last order May 2027; several onsemi NSVF types: obsolete or in final buy). The driver is therefore one MMIC gain block (GRF2013 in stage 04), and the level it needs comes from the diode mixer of stage 03, whose diodes are switched by the IF current of a logic buffer. The one discrete RF transistor type left is the VCO and buffer transistor (stage 02), to be covered by a lifetime buy.

## 5. Adjoint tuning method (shared by stages 02–05)

All RF geometry tuning in this project is **local gradient-based optimisation from a good starting point**, with gradients from the adjoint method. Finite-difference sweeps over parameters are not allowed except for the gradient verification test.

1. **Starting point.** From the stage's prototype program plus closed-form discontinuity models (open-end extension, T-junction, step, via inductance). It must be within a few per cent of target before any 3D run.
2. **Parameter map.** Each design parameter p_i (a line length, stub length, width or pad gap) gets a smooth **velocity field** V_i on the mesh: the displacement of the mesh per unit change of p_i. It moves the controlled edge and decays to zero within one line width. Parameters that do not change topology only.
3. **Objective.** A scalar J built from port quantities at a small set of frequencies (each stage defines it). Typical form: `J = Σ_k w_k |q_k(p) − q_k*|²`.
4. **Gradient.** For each frequency: one forward solve, plus one adjoint solve with the right-hand side ∂J/∂E. The shape derivative dJ[V] comes from NGSolve's automated shape differentiation; then dJ/dp_i = dJ[V_i]. Cost per gradient = 2 × (number of frequencies) solves, **independent of the number of parameters**.
5. **Gradient check (mandatory, first run).** A Taylor test: J(p + h·d) − J(p) − h·∇J·d must fall as h² for h = 10⁻¹…10⁻⁴ mm in a random direction d. Agreement with a central finite difference within 2 % on 3 parameters. Record it in the report.
6. **Optimiser.** L-BFGS-B or SLSQP with bounds from the stage PRD, or Gauss–Newton when J is a sum of squares. Stop when the relative change of J < 10⁻⁴ or all targets pass, max 25 iterations. Remesh only when element quality falls below 0.3; otherwise morph.
7. **Verification.** Export the final geometry. Re-solve in Palace on an independent Gmsh mesh with p-refinement, and check agreement with NGSolve within the stage tolerance. Then run openEMS on the KiCad Gerbers as a layout-extraction check.

Mesh and physics defaults:
- **Copper:** PEC sheets with surface impedance for copper (σ = 5.8 × 10⁷ S/m). Add a roughness factor of 1.2 for final verification.
- **Dielectric:** εr = 2.65 with tanδ = 0.003 (complex permittivity).
- **Air box and boundary:** air above the board ≥ 8 h, laterally ≥ 5 w_max beyond the copper. First-order absorbing boundary, or PML ≥ λ0/8 at the lowest frequency.
- **Ports:** lumped ports at SMD pads (width = pad width), or wave ports on 50 Ω feeds. De-embed the feed lines to the stated reference planes.
- **Lumped parts:** chip capacitors and chip inductors are lumped RLC boundaries, with vendor S-parameters cascaded in scikit-rf where available.
- **Printed loops (stage 05 output network, stage 02 tank):** meshed as 3D copper with their leads, pads and vias, because their coupling to each other and to the ground plane is part of the circuit. Start geometry and its field solution: `meander_inductor.py`; PRD 05 §4.4.
- **Convergence:** the estimated remaining error of the target quantity must be < 1 %: extrapolated over the last refinement passes, or from a p-refinement. A change below 1 % in one pass is not enough, because slow sequences add up.

---

## 6. Global acceptance criteria (integration)

| ID | Criterion | Target |
|---|---|---|
| SYS-1 | Output at the antenna port, V_PA at its minimum (8.54 V), 915 MHz | ≥ +28.0 dBm |
| SYS-2 | Output at V_PA maximum (8.92 V), typical curves, driver at 40 mA (its hot setting) | Open: the figure and its limit come from task 06-SIM-4 |
| SYS-3 | Battery-to-RF efficiency, all converters included, cell 3.0–4.2 V | ≥ 50 % |
| SYS-4 | Carrier accuracy at 25 °C | ≤ ±3 ppm |
| SYS-5 | Harmonics 2f–7f conducted | ≤ −69 dBc |
| SYS-6 | PSD | ≤ 8 dBm / 3 kHz |
| SYS-7 | O-QPSK EVM with a reference receiver | ≤ 10 % |
| SYS-8 | V_PA at any time, including turn-off overshoot | ≤ 9.0 V |

## 7. Definition of done for each stage

1. `src/params/<stage>.yaml` frozen, with a git tag; every derived value traceable per §4.1.
2. All stage acceptance tests pass in `src/tests/test_<stage>.py` on Palace (and, for stages 04–05, Xyce) results.
3. KiCad footprint/zone exported from the generator and placed; DRC clean.
4. `docs/<stage>/REPORT.md` contains: Taylor-test plot, optimisation history, NGSolve-vs-Palace comparison table, final S-parameter plots, and a list of deviations from this PRD.
