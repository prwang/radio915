# TX915 — stage PRDs and sizing programs for Claude Code

915 MHz O-QPSK transmitter, ≥ +28 dBm, > 50 % battery-to-RF efficiency, one Li-ion cell (3.0–4.2 V).
The final is one EPC2038 eGaN FET die (0.9 × 0.9 mm) in class F on an 8.28 V rail from a TI TPS63070 buck-boost VRM.
Every inductor of the final stage and of the VCO tank is a printed loop on layer 1; layer 2 is solid ground.

**Binding rules: `src/CLAUDE.md`.** Every run of a prototype or piloting program finishes inside 45 s; FEM runs and library builds are outside that limit. Every printed dimension is a continuous variable with automatic differentiation. The frequency mask is a design goal at nominal values. Every paragraph of every document describes the current design, and nothing else.

**State of the design**
- No vendor model or S-parameter file is used: the passives come from the load line, the datasheet charge figures and the die footprint (00 §4.2). The EPC2038's datasheet figures are digitized in `src/prototypes/data/epc2038_datasheet_curves.json`.
- Final (PRD 05): drive 25.7 mW and gain 14.1 dB at the design point, 12.9–14.9 dB over −20 to +60 °C and the VRM tolerance; drain efficiency 75.5 % (`final_stage_drive.py`). The datasheet gives typical curves only, so the part-to-part spread is unknown until samples are measured.
- Output network (PRD 05 §4.3): three printed loops, one printed trace and five C0G capacitors inside 11.90 × 9.71 mm; loss 0.210 dB; harmonic mask met at nominal values, also with the loops' stray capacitance 20 % off either way (`output_network_printed.py`). Tuning ranges against the device bounds: `output_network_tuning.py`.
- Driver (PRD 04): one GRF2013 gain block with no pre-driver; the LO runs at +13 dBm to give it enough input (PRDs 02, 03); the VCO and buffer transistor is the Mini-Circuits SAV-541+ (PRD 02 §2.1).
- Battery-to-RF efficiency (`efficiency_budget.py`): 50.9 % at a 3.7 V cell and 50.1 % at 3.0 V with the 0.25 dB allowance for the output network; 51.3 % and 50.5 % with its computed loss; 49.0 % with the board at 60 °C and the cell at 3.0 V.
- Parts: every part named in the bill of materials has been opened in a live browser and shown active and in stock; the log is `00_system/parts_live_check.md` and the list `00_system/BOM_verified.md`. Parts without a part number (op-amps, analog switch, Wilkinson inductors, generic passives) are listed there as not verified.
- 3D field solution: a first one exists for the stage 05 output network (PRD 05, task 05-EM-2). As drawn it misses the 2f limit and the loss allowance; the lengths are not re-tuned yet. No other stage has been simulated in 3D, and nothing has been measured.
- Candidate under study, not adopted: a smaller synthesizer and modulator with a one-bit digital IF at 25 MHz instead of the DACs, hybrid and second mixer (`00_system/slim_front_end_study.md`).

Read `00_system/PRD.md` first: stackup, open-source toolchain, repository layout, the adjoint FEM
tuning method, and the provenance rule (every calculated value names the program that produced it).

| Folder | Content | EM / simulation work |
|---|---|---|
| 00_system | System, stackup, toolchain, conventions, provenance rule, verified bill of materials | defines the method |
| 01_reference_pll | TCXO, ADF4106, loop filter | RFIN path check |
| 02_vco_buffer | Colpitts VCO with a printed tank loop, cascode, LO stage at +13 dBm (Mini-Circuits SAV-541+ ×4, MACOM MAVR-001350 varactor), shield can | loop-gain check first; tank tuning (adjoint), can modes, PA-to-VCO coupling |
| 03_iq_modulator | Hybrid, level-10 mixers, Wilkinson, baseband drive; −1.5 dBm out (`modulator_level.py`) | I/Q balance (adjoint) |
| 04_saw_driver | SAW, then one Guerrilla RF GRF2013 gain block as the driver on 3.0 V; no pre-driver | S-parameter check, stability; no transistor and no nonlinear model |
| 05_final_output_network | One EPC2038 in class F; printed output network (3 loops, 1 trace, 5 capacitors) for the load, the harmonic terminations and the low-pass; layout picture; tuning ranges for the device unknowns | footprint check, open-model harmonic balance, 3D model of the loops, adjoint optimisation (5 lengths and the loop dimensions) |
| 06_power_bias | TPS63070 VRM design, 3.0 V buck, 2.8 V LDOs, bias, turn-on order | power tree, V_PA transients, spur budget |
| 07_baseband_firmware | Packet input from a separate video MCU, O-QPSK half-sine I/Q, scrambler, PLL control, sequencing, calibration | none |
| src/prototypes | The sizing programs behind every calculated value, with stored outputs and a README | starting point for `src/circuit/` |

Suggested order: 05 (05-DAT-1 first: footprint) → 06 → 04 → 02 → 03 → 01 → 07.
