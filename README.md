# TX915 — stage PRDs and sizing programs for Claude Code

915 MHz O-QPSK transmitter, ≥ +28 dBm, > 50 % battery-to-RF efficiency, one Li-ion cell (3.0–4.2 V).
The final is one EPC2038 eGaN FET die (0.9 × 0.9 mm) in class F on an 8.643 V rail (V_PA) from a TI TPS63070 buck-boost in forced PWM; a second TPS63070, in power-save mode, makes the +3.3 V RF rail for the driver, the LO stage, the IF buffer and the 2.8 V LDOs.
Every inductor of the final stage and of the VCO tank is a printed loop on layer 1; layer 2 is solid ground.

**Binding rules: `src/CLAUDE.md`.** Every run of a prototype or piloting program finishes inside 45 s; FEM runs and library builds are outside that limit. Every printed dimension is a continuous variable with automatic differentiation. The frequency mask is a design goal at nominal values. Every paragraph of every document describes the current design, and nothing else.

**State of the design**
- No vendor model or S-parameter file is used: the passives come from the load line, the datasheet charge figures and the die footprint (00 §4.2). The EPC2038's datasheet figures are digitized in `src/prototypes/data/epc2038_datasheet_curves.json`.
- Final (PRD 05): load R_L = 56.5 Ω, sized for +28.0 dBm at 8.54 V with the maximum RDS(on) (`epc2038_sizing.py`). With the output network as designed: drain efficiency 80.81 / 78.63 / 81.63 % and drive 24.9 / 24.7 / 26.9 mW at 915 / 902 / 928 MHz, gate swing set for +28.0 dBm on each channel (`output_network_printed.py`). The datasheet gives typical curves only, so the part-to-part spread is unknown until samples are measured.
- Output network (PRD 05 §4.3): three printed loops, one folded printed trace (T1) and five C0G capacitors inside 11.68 × 10.49 mm; harmonic mask (2f −40, 3f–6f −70, 7f −55 dBc) met at nominal values, also with the loops' stray capacitance 20 % off either way; loss 0.270 dB, reported (`results/output_network_printed.json`). Tuning ranges against the device bounds: `output_network_tuning.py`. Input network of the final (driver output straight to the gate, |Γ| ≤ 0.10 at the driver): `input_stage.py`, `src/prototypes/INPUT_STAGE.md`; both stages 14.65 × 10.73 mm.
- Modulator (PRD 03): a one-bit digital IF at 15 MHz. The STM32U545 streams 8 stored patterns at 78 Mbit/s; a 74LVC1G34 buffer on +3.3 V RF and an LC filter (0805CS-222 + 47 pF, 0603CS-R10 ∥ 1000 pF) switch the MCA1-24LH+ diode mixer, LO +6 dBm in the stored design (a design variable from +6 to +10 dBm), LO below the carrier for 903–920 MHz and above it for 921–927 MHz; −1.6 dBm out, two SAWs. All channels meet the masks in simulation, error vector 3.4 % (`digital_if_chain.py`); the switched ring is a generic diode model until measured.
- Driver (PRD 04): one GRF2013 gain block on +3.3 V RF with no pre-driver, its quiescent current and the LO level at the mixer chosen by `output_network_printed.py` together with the output network; the VCO and buffer transistor is the Mini-Circuits SAV-541+ (PRD 02 §2.1). **Open (task 04-SIM-2): the driver's gain does not close.** At the stored design (24.1 mA, LO +6 dBm, −5.60 dBm from the SAWs) it needs 19.53–19.89 dB compressed on the three channels and gives 17.79–17.87 dB. With the current and the LO (up to the mixer's +10 dBm, −3.48 dBm at the driver) free, `output_network_printed.py` finds no feasible point: 928 MHz stays 0.16 dB short at LO +9.70 dBm and 25.9 mA, SYS-3 at 902 MHz holding both. The owner decides.
- Battery-to-RF efficiency (SYS-3, ≥ 50 %, the judged figure): the budget (`efficiency_budget.py`, idealised network, 0.25 dB allowance, driver at 24.1 mA, LO +6 dBm) gives 50.3 % at a 3.7 V cell and 50.1 % at 3.0 V, with 256 mW of overhead; the figure of the design follows from task 04-SIM-2.
- Parts: every part with a part number in the bill of materials has been checked on a live page and shown in stock, with its status where the page showed one; the log is `00_system/parts_live_check.md` and the list `00_system/BOM_verified.md`. Values chosen without a live check yet (2.7 pF, 1.5 pF, 56 pF and 68 pF C0G capacitors, the converters' inductor) and parts without a part number (op-amps, analog switch, the MCU's converter inductor, generic passives) are listed there as open.
- 3D field solution: the field model of both stages (input network and stage 05) is built (`src/geometry/final_stage.py`, `src/em/stage05/ngsolve/`); its full-wave solution at the current layout is open (PRD 05, task 05-EM-2). No other stage has been simulated in 3D, and nothing has been measured.

Read `00_system/PRD.md` first: stackup, open-source toolchain, repository layout, the adjoint FEM
tuning method, and the provenance rule (every calculated value names the program that produced it).

| Folder | Content | EM / simulation work |
|---|---|---|
| 00_system | System, stackup, toolchain, conventions, provenance rule, verified bill of materials | defines the method |
| 01_reference_pll | TCXO (also the MCU's clock), ADF4106, loop filter; LO 888–905 and 936–942 MHz | RFIN path check |
| 02_vco_buffer | Colpitts VCO with a printed tank loop, cascode, LO stage at +6.3 dBm on +3.3 V RF (Mini-Circuits SAV-541+ ×4, MACOM MAVR-001350 varactor), shield can | loop-gain check first; tank tuning (adjoint), can modes, PA-to-VCO coupling |
| 03_digital_if_modulator | 8 stored one-bit patterns at 78 Mbit/s, 74LVC1G34 buffer on +3.3 V RF, LC filter at 15 MHz, MCA1-24LH+ diode mixer switched by the IF; −1.6 dBm out (`digital_if_chain.py`) | LO and RF lines; ring to be measured |
| 04_saw_driver | Two SAWs in series, then one Guerrilla RF GRF2013 gain block as the driver on 3.3 V; no pre-driver; its gain is the open task 04-SIM-2 | S-parameter check of the two SAWs, stability; no transistor and no nonlinear model |
| 05_final_output_network | One EPC2038 in class F; input network from the driver to the gate; printed output network (3 loops, 1 folded trace, 5 capacitors) for the load, the harmonic terminations and the low-pass; layout picture; tuning ranges for the device unknowns | footprint check, open-model harmonic balance, full-wave model of both stages, adjoint field step (lengths, loop heights, T1 fold, capacitors) |
| 06_power_bias | Two TPS63070 converters (V_PA in forced PWM, +3.3 V RF in power save), 2.8 V LDOs, bias, turn-on order | power tree, transients, spur budget |
| 07_baseband_firmware | STM32U545: packet input from a separate video MCU, the stored-pattern stream over SPI at 78 Mbit/s, scrambler, PLL control, sequencing, bias and drive calibration | none; stream bench test |
| src/prototypes | The sizing programs behind every calculated value, with stored outputs and a README | starting point for `src/circuit/` |

Suggested order: 05 (05-DAT-1 first: footprint) → 06 → 04 → 02 → 03 → 01 → 07.
