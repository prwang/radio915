# PRD 07 — Baseband and firmware: O-QPSK half-sine I/Q, scrambler, PLL control, sequencing, power calibration

**Read first:** `00_system/PRD.md`. No EM work. MCU: **ST STM32N657** (Cortex-M55, no internal program flash: code is stored in an external serial NOR flash and loaded by the boot ROM). **The STM32N657 has no DAC peripheral** (ST CMSIS header `stm32n657xx.h`), so every analog output of this stage comes from an external converter: a dual I/Q DAC (two channels, ≥ 10-bit, ≥ 8 Msps each) and a multi-channel low-speed trim DAC for `VRM_TRIM`, `VG_TRIM`, `DRV_TRIM`, `TRIM_I` and `TRIM_Q`. The on-chip 12-bit ADCs, SPI and timers serve the remaining signals. **Open point, task 07-DAT-1 (first):** choose the STM32N657 package and ordering code, the I/Q DAC and its interface to the MCU, the trim DAC and the serial NOR flash, each with a live check (00 §4.3); from the datasheet and reference manual fix the supply rails (I/O, core SMPS, analog), their sequence and the supply current at the chosen clock, and confirm the load on the +2.8 V DIG rail (PRD 06 §2). **Toolchain:** the vendor package from ST, installed under the home directory by the owner. Build, flash and debug use its compiler, programmer and debug server only; no compiler or debug tool from the Linux distribution is used.
**Prototype program:** `src/prototypes/fcc_psd.py` (MSK spectrum, PSD in 3 kHz, 6 dB bandwidth; output in `src/prototypes/results/fcc_psd.txt`).

## 1. Interfaces

| Signal | Direction | Notes |
|---|---|---|
| DAC_I, DAC_Q | external I/Q DAC, driven by the MCU → stage 03 filters | 8 samples/chip; 1 Mchip/s → 8 Msps per channel (2 Mchip/s → 16 Msps) |
| SPI (CLK, DATA, LE) | out → ADF4106 | R, N, function and initialisation latches |
| MUXOUT | in ← ADF4106 | Digital lock detect |
| VRM_EN | out → VRM enable | V_PA on; needed before the PLL can lock (charge pump runs from V_PA) |
| VRM_PG | in ← TPS63070 PG (open drain, pull-up to +2.8 V DIG) | High when V_PA is above 96 % of its set-point; drops at 92 % |
| VRM_MODE | out → TPS63070 PS/SYNC | Low = forced PWM (default in TX); high = power save; or a 2.1–2.8 MHz clock from a timer to place the switching spur |
| VRM_TRIM | out (trim DAC) → 1.2 MΩ → VRM feedback node, optional | Trims the V_PA set-point for power calibration: +125 / −312 mV. Firmware keeps V_PA ≤ 8.8 V |
| VG_TRIM | out (trim DAC, 0–2.8 V) → ×1.25 buffer in stage 06 → `VG_FINAL` (0–3.5 V) | Gate bias of the EPC2038, set per unit for 10 mA of quiescent current: 2.33 V on the typical curve, 1.4–3.2 V over the threshold spread |
| DRV_TRIM | out (trim DAC) → series resistor → VENABLE of the stage-04 driver (GRF2013) | Driver quiescent current, 15–40 mA (25 mA at the design point). It sets the output power: a per-unit value plus a temperature term |
| IDQ_SENSE | in (ADC) ← stage 06 sense amplifier | Quiescent drain current of the final during bias calibration |
| PA_EN | out → final gate-bias switch; VENABLE of the driver | Active high; gated in hardware by MUXOUT and VRM_PG. Low = final gate at 0 V and the driver off |
| VPA_SENSE, VCELL_SENSE | in (ADC) ← dividers | V_PA 0–10 V and V_CELL 3.0–4.2 V scaled to 0–2.5 V |
| TRIM_I, TRIM_Q | out (trim DAC) → V-to-I offset trims | LO-leakage null |

## 2. Signal processing

1. **Framing:** packet = preamble + SFD + PHR + payload. Default to the IEEE 802.15.4 O-QPSK PHY structure; bit-to-chip spreading optional (`spreading: none | 802154`).
2. **Scrambler (always on in TX, including idle fill):** x⁷ + x⁴ + 1 additive, seed per packet. Required for the FCC PSD limit: `fcc_psd.py` gives +4.9 dBm/3 kHz at +28 dBm and +5.9 dBm at +29 dBm for scrambled data at 1 Mchip/s; unscrambled idle patterns produce lines above 8 dBm.
3. **O-QPSK half-sine mapping:** even chips → I, odd chips → Q. Q is delayed by Tc, and each chip is a half-sine of duration 2Tc. Lookup table, 8 samples per chip, 10-bit, with continuous-phase checks.
4. **Ramp:** bias ramp ≈ 10 µs from the `PA_EN` RC; no hard RF switching while the carrier is on.

## 3. Control sequences

```
Wake:       assert VRM_EN -> wait for VRM_PG (TPS63070 power good, about 1 ms; time out at 5 ms) -> check VPA_SENSE in 8.05..8.68 V
TX request: program ADF4106 (R=26, P=8, N for channel) -> wait MUXOUT lock (timeout 200 us)
            assert PA_EN (bias ramp ~10 us) -> start DAC I/Q stream (preamble first) -> ... payload ...
TX end:     stop data (I = Q = 0 trims only) -> deassert PA_EN
Sleep:      deassert VRM_EN (optional between packets; mandatory in sleep). V_PA then decays through its loads: the TPS63070 has no output discharge.
            Do not assert VRM_EN when VCELL_SENSE < 3.0 V: the TPS63070 needs 3.0 V to start.
Faults:     lock lost during TX -> deassert PA_EN within 2 us (hardware gate), abort, log.
            VPA_SENSE > 9.0 V, VPA_SENSE < 7.8 V or VRM_PG low during TX -> deassert PA_EN, deassert VRM_EN, log.
```

**Gate-bias calibration (production, before the power calibration):** with the VRM on, no RF drive and the sense resistor in circuit, step VG_TRIM up from 0 V until IDQ_SENSE reads 10 mA; store the code; short the sense resistor. Abort if 10 mA is not reached by 3.3 V at the gate (the datasheet threshold maximum puts it at 3.2 V).

**Drive and power calibration (production, after the gate bias):** with CW into a load and V_PA at its set-point, step DRV_TRIM up from its minimum until the output reads +28.2 dBm; store the code. The final is not driven into hard saturation: at the design point the output follows the drive (`final_stage_drive.py`: +28.0 dBm at 25.7 mW, 0.1 dB per 1.25 mW). With a fixed drive the output would fall to +27.6 dBm at a 60 °C board and rise to +28.4 dBm at −20 °C, so firmware adds a temperature term to DRV_TRIM from the MCU's temperature sensor: about +0.8 dB of drive from 25 to 60 °C on the model, to be replaced by the measured slope (05-MEAS-1). DRV_TRIM is limited to 40 mA.

**V_PA trim (optional):** VRM_TRIM centres V_PA at 8.28 V before the drive calibration; the drive calibration absorbs what is left of the TPS63070's tolerance (+27.8 to +28.3 dBm across the window at a fixed drive). The trim is a 1.2 MΩ resistor from the DAC into the VRM's feedback node: DAC 0 V raises V_PA by 133 mV, DAC 2.8 V lowers it by 333 mV, and a DAC at 0.8 V leaves it unchanged. There is no drive back-off and no cell-voltage power table: the VRM holds V_PA constant over the discharge.

**LO-leakage trim (production):** with I = Q = 0, step TRIM_I/TRIM_Q to minimise the carrier; store in the external NOR flash.

## 4. Verification tasks

1. **07-SIM-1:** Python reference model generating I/Q sample streams; bit-exact unit tests against the firmware LUT output.
2. **07-SIM-2:** promote `src/prototypes/fcc_psd.py` to `sim/`. Add the DAC and reconstruction-filter model, then check: 6 dB bandwidth ≥ 500 kHz (820 kHz ideal), PSD ≤ 8 dBm/3 kHz at +29 dBm, and no spectral lines with an all-zeros payload.
3. **07-SIM-3:** EVM of the ideal generator + stage-03 impairment model ≤ 5 %.
4. **07-HIL:** UART commands for CW, modulated-continuous, channel set, VRM trim read and write, I/Q trim read and write.

## 5. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 07-1 | Lock-to-RF-on time (VRM already on) | ≤ 150 µs including the lock wait |
| 07-2 | PA disabled on lock loss | ≤ 2 µs |
| 07-3 | PSD with worst-case payload (all zeros, scrambler on) | ≤ 8 dBm / 3 kHz at +29 dBm |
| 07-4 | Output across V_CELL 3.0–4.2 V | +28.0 to +29.1 dBm untrimmed; +28.0 to +28.4 dBm with VRM_TRIM |
| 07-5 | Unit-test coverage of the modulator and scrambler | 100 % of LUT / state paths |

## 6. Deliverables

`fw/` (STM32N657 project, built with the vendor toolchain), `sim/oqpsk_ref.py`, `sim/fcc_psd.py`, `tests/test_stage07.py`, `docs/stage07/REPORT.md` including the calibration procedures.
