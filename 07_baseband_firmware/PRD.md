# PRD 07 — Baseband and firmware: O-QPSK half-sine I/Q, scrambler, PLL control, sequencing, power calibration

**Read first:** `00_system/PRD.md`. No EM work. MCU: **ST STM32G431C6T6** (Cortex-M4 at 170 MHz, 32 KB flash, LQFP-48, 1.71–3.6 V; Mouser: 10,966 in stock, Active). It runs the radio only.
**Scope:** this firmware starts at the packet interface of §1.1. It takes payload data from a separate video MCU and transmits it. Video capture, the video codec, the video MCU and its firmware are outside this package.
**I/Q output:** DAC3 holds two 12-bit converters of up to 15 Msps each. Channel 1 leaves through OPAMP1 on pin PA2 (I) and channel 2 through OPAMP3 on pin PB1 (Q), both op-amps as followers in high-speed mode. PB1 needs the 48-pin package or larger. One DMA word per sample carries I and Q (`DAC_DHR12RD`) and one timer triggers both channels, so they update together. Sources: ST datasheet DS12589 Rev 6, Tables 12, 70 and 74; ST driver `stm32g4xx_hal_opamp.h`.
**Toolchain:** the ST vendor package for the STM32G431, installed under the home directory by the owner. Build, flash and debug use its compiler, programmer and debug server only; no compiler or debug tool from the Linux distribution is used.
**Open point, task 07-DAT-1 (first):** from the datasheet and reference manual, assign every signal of §1 to a pin of the LQFP-48 without conflicts; confirm that 32 KB of flash and the RAM hold the firmware, the sample tables and the packet buffers; confirm that timer, DMA and CPU sustain 8 Msps (about 21 CPU cycles per sample); confirm that VDDA stays above 2.7 V on the 2.8 V rail, the condition of the DAC settling figures; and state the supply current at the chosen clock.
**Prototype programs:** `src/prototypes/fcc_psd.py` (MSK spectrum, PSD in 3 kHz, 6 dB bandwidth) and `src/prototypes/dac_sample_rate.py` (DAC images and error vector against sample rate and filter corner); outputs in `src/prototypes/results/`.

## 1. Interfaces

| Signal | Direction | Notes |
|---|---|---|
| VID_SPI (CLK, MOSI, MISO, CS) | in ← video MCU; the STM32G431 is the SPI slave | Payload packets and status, §1.1 |
| VID_READY | out → video MCU | High when a full packet buffer is free |
| DAC_I, DAC_Q | out (DAC3 through OPAMP1 and OPAMP3) → stage 03 filters | 8 Msps per channel at both chip rates: 8 samples/chip at 1 Mchip/s, 4 at 2 Mchip/s |
| SPI (CLK, DATA, LE) | out → ADF4106 | R, N, function and initialisation latches |
| MUXOUT | in ← ADF4106 | Digital lock detect |
| VRM_EN | out → VRM enable | V_PA on; needed before the PLL can lock (charge pump runs from V_PA) |
| VRM_PG | in ← TPS63070 PG (open drain, pull-up to +2.8 V DIG) | High when V_PA is above 96 % of its set-point; drops at 92 % |
| VRM_MODE | out → PS/SYNC of the V_PA converter (TPS63070) | Held low whenever V_PA is on: forced PWM, the one mode of the V_PA converter. The +3.3 V RF converter's PS/SYNC is tied high in hardware (PRD 06 §2.2) |
| VRM_TRIM | out (timer PWM with RC filter, 0–2.8 V) → 620 kΩ → V_PA converter feedback node, optional | Trims the V_PA set-point for power calibration: +129 / −323 mV (8.22–8.87 V over the window). Firmware keeps V_PA ≤ 8.8 V |
| VG_TRIM | out (DAC1 channel 1, 0–2.8 V) → ×1.25 buffer in stage 06 → `VG_FINAL` (0–3.5 V) | Gate bias of the EPC2038, set per unit for 10 mA of quiescent current: 2.33 V on the typical curve, 1.4–3.2 V over the threshold spread |
| DRV_TRIM | out (DAC1 channel 2) → series resistor → VENABLE of the stage-04 driver (GRF2013) | Driver quiescent current: 24.1 mA at the design point, 40 mA hot, limited to 40 mA (the driver model covers 20–56 mA). It sets the output power: a per-unit value plus a temperature term |
| IDQ_SENSE | in (ADC) ← stage 06 sense amplifier | Quiescent drain current of the final during bias calibration |
| PA_EN | out → final gate-bias switch; VENABLE of the driver | Active high; gated in hardware by MUXOUT and VRM_PG. Low = final gate at 0 V and the driver off |
| VPA_SENSE, VCELL_SENSE | in (ADC) ← dividers | V_PA 0–10 V and V_CELL 3.0–4.2 V scaled to 0–2.5 V |
| TRIM_I, TRIM_Q | out (timer PWM with RC filter) → V-to-I offset trims | LO-leakage null |

### 1.1 Packet interface from the video MCU

The only contract with the video MCU. The payload is opaque bytes: this firmware does not parse it.

- **Transfer:** SPI slave with DMA. One chip-select frame carries one packet: length (1 byte), payload (1–127 bytes, the IEEE 802.15.4 maximum), CRC-16. While it receives, the STM32G431 returns a status word on MISO: free buffers, last packet accepted or rejected, transmitter state, fault flags.
- **Flow control:** the video MCU sends only while `VID_READY` is high. `VID_READY` falls when no full buffer is free. A packet with a bad length or CRC is dropped, counted and reported in the status word.
- **Rate:** the radio takes at most 1 Mbit/s at 1 Mchip/s and 2 Mbit/s at 2 Mchip/s without spreading, before preamble, header and any error correction. SPI clock start value 8 MHz.
- **Underrun:** with no packet waiting, the firmware ends the transmission with the TX-end sequence of §3. It never repeats old payload.
- **Isolation:** nothing the video MCU sends can change the power, bias, frequency or PA state. Faults of §3 act without it.

## 2. Signal processing

1. **Framing:** packet = preamble + SFD + PHR + payload. Default to the IEEE 802.15.4 O-QPSK PHY structure; bit-to-chip spreading optional (`spreading: none | 802154`).
2. **Scrambler (always on in TX, including idle fill):** x⁷ + x⁴ + 1 additive, seed per packet. Required for the FCC PSD limit: `fcc_psd.py` gives +4.9 dBm/3 kHz at +28 dBm and +5.9 dBm at +29 dBm for scrambled data at 1 Mchip/s (+1.9 and +2.9 dBm at 2 Mchip/s); unscrambled idle patterns produce lines above 8 dBm.
3. **O-QPSK half-sine mapping:** even chips → I, odd chips → Q. Q is delayed by Tc, and each chip is a half-sine of duration 2Tc. Lookup table of 12-bit samples at 8 Msps per channel (8 samples per chip at 1 Mchip/s, 4 at 2 Mchip/s), with continuous-phase checks. `dac_sample_rate.py`, with the 3.0 MHz filter of stage 03: error vector 0.9 % and worst DAC image −51.7 dBc at 1 Mchip/s; 3.5 % and −44.2 dBc at 2 Mchip/s. One sample lasts 125 ns, equal to the DAC's maximum full-scale settling time through the op-amp. A 2 V peak-to-peak output needs 3.1 V/µs at 2 Mchip/s, which is why the op-amps run in high-speed mode (18 V/µs minimum; normal mode 2.5 V/µs).
4. **Ramp:** bias ramp ≈ 10 µs from the `PA_EN` RC; no hard RF switching while the carrier is on.

## 3. Control sequences

```
Wake:       assert VRM_EN -> wait for VRM_PG (TPS63070 power good, about 1 ms; time out at 5 ms) -> check VPA_SENSE in 8.54..8.75 V
TX request: program ADF4106 (R=26, P=8, N for channel) -> wait MUXOUT lock (timeout 200 us)
            assert PA_EN (bias ramp ~10 us) -> start DAC I/Q stream (preamble first) -> ... payload ...
TX end:     stop data (I = Q = 0 trims only) -> deassert PA_EN
Sleep:      deassert VRM_EN (optional between packets; mandatory in sleep). V_PA then decays through its loads: the TPS63070 has no output discharge.
            Do not assert VRM_EN when VCELL_SENSE < 3.0 V: the TPS63070 needs 3.0 V to start.
Faults:     lock lost during TX -> deassert PA_EN within 2 us (hardware gate), abort, log.
            VPA_SENSE > 9.0 V, VPA_SENSE < 7.8 V or VRM_PG low during TX -> deassert PA_EN, deassert VRM_EN, log.
```

**Gate-bias calibration (production, before the power calibration):** with the VRM on, no RF drive and the sense resistor in circuit, step VG_TRIM up from 0 V until IDQ_SENSE reads 10 mA; store the code; short the sense resistor. Abort if 10 mA is not reached by 3.3 V at the gate (the datasheet threshold maximum puts it at 3.2 V).

**Drive and power calibration (production, after the gate bias):** with CW into a load and V_PA at its set-point, step DRV_TRIM up from its minimum until the output reads +28.2 dBm; store the code. The final is not driven into hard saturation: at the design point the output follows the drive (`final_stage_drive.py`: +28.0 dBm at 24.3 mW at 8.64 V and 25 °C). The final needs more drive hot (29.4 mW at a 60 °C board, +0.8 dB on the model), so firmware adds a temperature term to DRV_TRIM from the MCU's temperature sensor: the driver runs at 40 mA hot, where its OP1dB is 16.21 dBm (`input_stage.py`: drive margin +1.38 dB at a 60 °C board and V_PA 8.54 V). The slope is replaced by the measured one (05-MEAS-1). DRV_TRIM is limited to 40 mA.

**V_PA trim (optional):** VRM_TRIM centres V_PA at 8.64 V before the drive calibration; the drive calibration absorbs what is left of the TPS63070's tolerance (the output across the window at a fixed drive is task 06-SIM-4). The trim is a 620 kΩ resistor from the filtered PWM output into the V_PA converter's feedback node: 0 V raises V_PA by 129 mV, 2.8 V lowers it by 323 mV (`vrm_spec.py`), and 0.8 V leaves it unchanged. There is no drive back-off and no cell-voltage power table: the converter holds V_PA constant over the discharge.

**LO-leakage trim (production):** with I = Q = 0, step TRIM_I/TRIM_Q to minimise the carrier; store in flash.

## 4. Verification tasks

1. **07-SIM-1:** Python reference model generating I/Q sample streams; bit-exact unit tests against the firmware LUT output.
2. **07-SIM-2:** promote `src/prototypes/fcc_psd.py` to `src/sim/`. Add the DAC and reconstruction-filter model, then check: 6 dB bandwidth ≥ 500 kHz (820 kHz ideal at 1 Mchip/s, 1639 kHz at 2 Mchip/s), PSD ≤ 8 dBm/3 kHz at +29 dBm, and no spectral lines with an all-zeros payload.
3. **07-SIM-3:** EVM of the sampled generator and filter (`dac_sample_rate.py`) + stage-03 impairment model ≤ 5 %, at both chip rates. Adding the 4.0 % of `iq_combiner.py` as a root sum of squares gives 4.1 % at 1 Mchip/s and 5.3 % at 2 Mchip/s, so 2 Mchip/s does not meet the limit yet: shape the sample table to pre-compensate the DAC hold and the filter, and show the result.
4. **07-IF:** packet interface against a test host in place of the video MCU: sustained rate, flow control, bad length, bad CRC, underrun.
5. **07-HIL:** UART commands for CW, modulated-continuous, channel set, VRM trim read and write, I/Q trim read and write.

## 5. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 07-1 | Lock-to-RF-on time (VRM already on) | ≤ 150 µs including the lock wait |
| 07-2 | PA disabled on lock loss | ≤ 2 µs |
| 07-3 | PSD with worst-case payload (all zeros, scrambler on) | ≤ 8 dBm / 3 kHz at +29 dBm |
| 07-4 | Output across V_CELL 3.0–4.2 V, after the drive calibration | ≥ +28.0 dBm and ≤ +30 dBm, untrimmed and with VRM_TRIM (the computed range across the V_PA window is task 06-SIM-4) |
| 07-5 | Unit-test coverage of the modulator and scrambler | 100 % of LUT / state paths |
| 07-6 | Packet interface at the full radio rate, 10 minutes, both chip rates | no lost or corrupted packet; every injected bad packet rejected |

## 6. Deliverables

`src/fw/` (STM32G431 project, built with the vendor toolchain), `src/sim/oqpsk_ref.py`, `src/sim/fcc_psd.py`, `src/tests/test_stage07.py`, `docs/stage07/REPORT.md` including the calibration procedures.
