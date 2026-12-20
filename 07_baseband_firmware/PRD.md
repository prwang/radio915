# PRD 07 — Baseband and firmware: stored-pattern stream, scrambler, PLL control, sequencing, power calibration

**Read first:** `00_system/PRD.md` and PRD 03 (the modulator this firmware drives). No EM work.
**MCU:** **ST STM32U545CET6Q** (Cortex-M33 at 160 MHz, 512 KB flash, 274 KB RAM, LQFP-48; the Q version has an internal step-down converter for the core). Supply and I/O on +2.8 V DIG; the core runs at 1.2 V from the converter (voltage range 1, needed above 110 MHz). Stock on findchips.com, 18 December 2026: Newark 64, Avnet 36 with a 30-week lead time (`00_system/parts_live_check.md`). It runs the radio only.
**Why this MCU** (ST DS14216 Rev 5, RM0456 Rev 7, errata ES0587): its SPI sends at up to 80 MHz as master at 2.7 V or more, so it can send the 78 Mbit/s stream; its PLL makes exactly 78 MHz from the 26 MHz TCXO in whole numbers (26 / 2 × 24 = 312 MHz, / 2 = 156 MHz system clock, / 2 = 78 MHz), so the bit clock and with it the IF are locked to the LO's reference; it has three SPI ports (video MCU, ADF4106, stream) and two 12-bit DAC channels (`VG_TRIM`, `DRV_TRIM`); its RAM holds a whole packet expanded into its stream before transmission.
**Clock:** the 26 MHz TCXO of stage 01 into the HSE input in bypass mode (`REF_MCU`, PRD 01 §1). Clock jitter (typical, DS14216, PLL at 544 MHz): 35 ps rms period, 160 ps long-term; 160 ps is 0.9° at 15 MHz (PRD 03 task 03-SIM-1).
**Toolchain:** the ST vendor package for the STM32U5 series, to be installed under the home directory by the owner (none is installed on the design machine yet). Build, flash and debug use its compiler, programmer and debug server only; no compiler or debug tool from the Linux distribution is used.
**Open point, task 07-DAT-1 (first):** from the datasheet and reference manual, assign every signal of §1 to a pin of the LQFP-48 Q package (which gives up pins to the converter) without conflicts; the stream's data pin is PA7 or PB5 (PA12 and PB15 are slow); confirm that the flash and RAM hold the firmware, the pattern table and the expanded packet buffers; state the supply current at the chosen clock with the converter and with the linear regulator; confirm the HSE bypass input against the TCXO's output (PRD 01, 01-DAT-1); confirm that the vendor package supports the STM32U545.
**Prototype programs:** `src/prototypes/fcc_psd.py` (MSK spectrum, PSD in 3 kHz, 6 dB bandwidth), `src/prototypes/digital_if_table.py` (the 8 patterns, `results/digital_if_table.json`) and `src/prototypes/digital_if_chain.py` (masks and error vector of the chain); outputs in `src/prototypes/results/`.

## 1. Interfaces

| Signal | Direction | Notes |
|---|---|---|
| VID_SPI (CLK, MOSI, MISO, CS) | in ← video MCU; the STM32U545 is the SPI slave | Payload packets and status, §1.1 |
| VID_READY | out → video MCU | High when a full packet buffer is free |
| STREAM | out (SPI1 or SPI2 MOSI, master, transmit only, PA7 or PB5) → stage 03 buffer U10 | The stored-pattern stream, 78 Mbit/s, 13-bit frames, six per chip at 1 Mchip/s. The SPI clock is not routed to a pin |
| REF_MCU | in (HSE, bypass) ← TCXO of stage 01 | 26 MHz; system clock 156 MHz, SPI clock 78 MHz |
| SPI (CLK, DATA, LE) | out → ADF4106 | R, N, function and initialisation latches |
| MUXOUT | in (external interrupt) ← ADF4106 | Digital lock detect; a falling edge during transmission sets both bias DACs to 0 V in its interrupt |
| VRM_EN | out → VRM enable | V_PA on; needed before the PLL can lock (charge pump runs from V_PA) |
| VRM_PG | in ← TPS63070 PG (open drain, pull-up to +2.8 V DIG) | High when V_PA is above 96 % of its set-point; drops at 92 % |
| VRM_MODE | out → PS/SYNC of the V_PA converter (TPS63070) | Held low whenever V_PA is on: forced PWM, the one mode of the V_PA converter. The +3.3 V RF converter's PS/SYNC is tied high in hardware (PRD 06 §2.2) |
| VRM_TRIM | out (timer PWM with RC filter, 0–2.8 V) → 620 kΩ → V_PA converter feedback node, optional | Trims the V_PA set-point for power calibration: +129 / −323 mV (8.22–8.87 V over the window). Firmware keeps V_PA ≤ 8.8 V |
| VG_TRIM | out (DAC1 channel 1, 0–2.8 V) → ×1.25 buffer in stage 06 → `VG_FINAL` (0–3.5 V) | Gate bias of the EPC2038, set per unit for 10 mA of quiescent current: 2.33 V on the typical curve, 1.4–3.2 V over the threshold spread. It is also the final's enable: 0 V = off |
| DRV_TRIM | out (DAC1 channel 2) → series resistor → VENABLE of the stage-04 driver (GRF2013) | Driver quiescent current, range 20–56 mA (the driver model's range): 24.1 mA at the design point, 40 mA hot; PRD 04 task 04-SIM-2 (open) sets them again. It sets the output power: a per-unit value plus a temperature term. It is also the driver's enable: 0 V = off |
| IDQ_SENSE | in (ADC) ← stage 06 sense amplifier | Quiescent drain current of the final during bias calibration |
| VPA_SENSE, VCELL_SENSE | in (ADC) ← dividers | V_PA 0–10 V and V_CELL 3.0–4.2 V scaled to 0–2.5 V |

### 1.1 Packet interface from the video MCU

The only contract with the video MCU. The payload is opaque bytes: this firmware does not parse it.

- **Transfer:** SPI slave with DMA. One chip-select frame carries one packet: length (1 byte), payload (1–127 bytes, the IEEE 802.15.4 maximum), CRC-16. While it receives, the STM32U545 returns a status word on MISO: free buffers, last packet accepted or rejected, transmitter state, fault flags.
- **Flow control:** the video MCU sends only while `VID_READY` is high. `VID_READY` falls when no full buffer is free. A packet with a bad length or CRC is dropped, counted and reported in the status word.
- **Rate:** the radio takes at most 1 Mbit/s at 1 Mchip/s without spreading, before preamble, header and any error correction. SPI clock start value 8 MHz; the STM32U545 sends as a slave at up to 35.5 MHz at 2.7 V or more (DS14216).
- **Underrun:** with no packet waiting, the firmware ends the transmission with the TX-end sequence of §3. It never repeats old payload.
- **Isolation:** nothing the video MCU sends can change the power, bias, frequency or PA state. Faults of §3 act without it.

## 2. Signal processing

1. **Framing:** packet = preamble + SFD + PHR + payload. Default to the IEEE 802.15.4 O-QPSK PHY structure; bit-to-chip spreading optional (`spreading: none | 802154`).
2. **Scrambler (always on in TX, including idle fill):** x⁷ + x⁴ + 1 additive, seed per packet. Required for the FCC PSD limit: `fcc_psd.py` gives +4.9 dBm/3 kHz at +28 dBm and +5.9 dBm at +29 dBm for scrambled data at 1 Mchip/s; unscrambled idle patterns produce lines above 8 dBm.
3. **Chips to patterns.** O-QPSK with half-sine chips (even chips on I, odd chips on Q delayed by one chip) is MSK: each chip turns the carrier phase by +90° or −90°, the direction following from the chip and the one before it (the O-QPSK to MSK precoding). The firmware keeps the start phase of the next chip (2 bits) and selects one of the 8 stored patterns of `results/digital_if_table.json` (start phase × direction; 78 bits, first bit first). The table is 96 bytes.
4. **LO side per channel.** For channels 903–920 MHz the LO is 15 MHz below the carrier and the patterns are used as stored. For 921–927 MHz the LO is above the carrier and the mixer mirrors the IF spectrum, so the firmware sends the mirrored sequence: start phase −q and direction −d in place of q and d.
5. **Expansion before transmission.** Nothing is computed while sending. The packet is expanded into RAM first, 12 bytes per chip (six 13-bit frames, each in a 16-bit half-word): 13 KB for 127 bytes of payload with 6 bytes of header at one chip per bit; with 802.15.4 spreading (32 chips per 4 bits) a frame of 133 bytes takes 102 KB of the 274 KB of RAM.
6. **Chip rate:** 1 Mchip/s. 2 Mchip/s needs its own table (39 bits and 7.5 IF cycles per chip, PRD 03 task 03-SIM-2) and is not offered until it exists.
7. **Ramp:** the bias DACs ramp `VG_TRIM` and `DRV_TRIM` from 0 V to the unit's values in about 10 µs (DMA from a table) and back at the end; no hard RF switching while the carrier is on.

### 2.1 The stream without gaps

A missing bit clock shifts the IF by 69° (15 / 78 of a cycle) and every later chip by one bit, so one gap loses the packet. The stream is sent by an SPI master, whose clock runs without a pause between frames ("SCK flow is continuous when MIDI[3:0] = 0", RM0456 Figure 853); it stops only when the FIFO runs empty. A slave with an external clock is not used: it sends at 35.5 MHz at most, and with an empty FIFO it sends wrong bits instead of pausing, which loses the packet just the same. The risk is an empty FIFO, and that is a matter of DMA:

- **Port:** SPI1 or SPI2 (SPI3 takes only 8- and 16-bit frames). Settings: frame 13 bits, MIDI = 0, MSSI = 0, transfer size 0 (unlimited), RDY not used, transmit only.
- **Margin:** the 16-byte FIFO holds 8 frames of 13 bits, 1.33 µs. The DMA refills 4 frames at a time with two 32-bit writes; from the request it has the other 4 frames, 667 ns or 104 clock cycles, before the FIFO is empty.
- **Load:** 3 million 32-bit transfers per second, one in 52 clock cycles. One DMA block at the highest priority, no interrupt in the path.
- **Detection:** the master has no underrun flag; the transmission-complete flag rises when the FIFO and the shifter run empty. If it rises before the end of the packet, firmware drops the packet and counts it.
- **Errata:** the nine SPI errata listed in ES0587 Rev 6 concern CRC, mode faults, the RDY pin, autonomous mode, the slave side and the end of a transfer; none is about gaps between the frames of a master.

## 3. Control sequences

```
Wake:       assert VRM_EN -> wait for VRM_PG (TPS63070 power good, about 1 ms; time out at 5 ms) -> check VPA_SENSE in 8.54..8.75 V
TX request: program ADF4106 (R=26, P=8, N = LO in MHz: channel - 15 for 903..920 MHz, channel + 15 for 921..927 MHz;
            function latch with the channel's charge-pump setting, then the N latch; after power-up the data sheet's
            initialization-latch sequence: initialization, function, R, N latch) -> wait MUXOUT lock (timeout 200 us)
            ramp VG_TRIM and DRV_TRIM up (~10 us) -> start the stream from the expanded buffer (preamble first) -> ... payload ...
TX end:     the stream ends after the last chip -> ramp VG_TRIM and DRV_TRIM to 0 V
Sleep:      deassert VRM_EN (optional between packets; mandatory in sleep). V_PA then decays through its loads: the TPS63070 has no output discharge.
            Do not assert VRM_EN when VCELL_SENSE < 3.0 V: the TPS63070 needs 3.0 V to start.
Faults:     lock lost during TX (MUXOUT interrupt) -> VG_TRIM and DRV_TRIM to 0 V within 2 us, abort, log.
            VPA_SENSE > 9.0 V, VPA_SENSE < 7.8 V or VRM_PG low during TX -> VG_TRIM and DRV_TRIM to 0 V, deassert VRM_EN, log.
            transmission-complete flag before the end of the packet -> VG_TRIM and DRV_TRIM to 0 V, drop and count the packet.
```

**Charge-pump setting per channel (requirement, PRD 01 §2):** the firmware stores the ADF4106's Current Setting 1 (CPI3–CPI1, function latch DB17–DB15) per channel and writes it in the function latch before the N latch, with fastlock off (F4 = 0, CP gain 0):

| Channels (MHz) | LO (MHz) | CPI3–CPI1 | I_CP |
|---|---|---|---|
| 903 | 888 | 111 | 5.0 mA |
| 904–912 | 889–897 | 110 | 4.375 mA |
| 913–920 | 898–905 | 101 | 3.75 mA |
| 921–927 | 936–942 | 101 | 3.75 mA |

The values come from `src/prototypes/results/pll_loop_filter.json` and change when the loop is re-run with the measured Kvco (PRD 01 task 01-SIM-3).

**Core supply while transmitting:** the core runs from the step-down converter. If its ripple shows on the carrier (PRD 06 task 06-SIM-3), firmware switches the core to the linear regulator for the duration of a transmission, at 5.6 mA more.

**Gate-bias calibration (production, before the power calibration):** with the VRM on, no RF drive and the sense resistor in circuit, step VG_TRIM up from 0 V until IDQ_SENSE reads 10 mA; store the code; short the sense resistor. Abort if 10 mA is not reached by 3.3 V at the gate (the datasheet threshold maximum puts it at 3.2 V).

**Drive and power calibration (production, after the gate bias):** with CW into a load (§4, 07-HIL) and V_PA at its set-point, step DRV_TRIM up from its minimum until the output reads +28.2 dBm; store the code. The final is not driven into hard saturation: at the design point the output follows the drive (`final_stage_drive.py`: +28.0 dBm at 21.3 mW at 8.64 V and 25 °C). The final needs more drive hot (26.0 mW at a 60 °C board, +0.9 dB on the model), so firmware adds a temperature term to DRV_TRIM from the MCU's temperature sensor: the driver runs at 40 mA hot, where its OP1dB is 16.21 dBm (`input_stage.py`: drive margin +1.38 dB at a 60 °C board and V_PA 8.54 V). The slope is replaced by the measured one (05-MEAS-1). DRV_TRIM is limited to 56 mA, the top of the driver model's range; PRD 04 task 04-SIM-2 may move both currents.

**V_PA trim (optional):** VRM_TRIM centres V_PA at 8.64 V before the drive calibration; the drive calibration absorbs what is left of the TPS63070's tolerance (the output across the window at a fixed drive is task 06-SIM-4). The trim is a 620 kΩ resistor from the filtered PWM output into the V_PA converter's feedback node: 0 V raises V_PA by 129 mV, 2.8 V lowers it by 323 mV (`vrm_spec.py`), and 0.8 V leaves it unchanged. There is no drive back-off and no cell-voltage power table: the converter holds V_PA constant over the discharge.

## 4. Verification tasks

1. **07-SIM-1:** Python reference model that turns chips into the stream (precoding, start-phase tracking, LO side per channel, patterns from `results/digital_if_table.json`); bit-exact unit tests against the firmware's expanded buffer.
2. **07-SIM-2:** promote `src/prototypes/fcc_psd.py` to `src/sim/`. Add the stream and the chain model of `digital_if.py`, then check: 6 dB bandwidth ≥ 500 kHz (820 kHz ideal at 1 Mchip/s), PSD ≤ 8 dBm/3 kHz at +29 dBm, and no spectral lines with an all-zeros payload.
3. **07-BENCH-1 (on an STM32U545 board, before layout):** 78 Mbit/s from SPI1 or SPI2 for 10 minutes with the video SPI busy; no early transmission-complete flag; IF phase checked against the reference; clock jitter measured with the converter on and off.
4. **07-IF:** packet interface against a test host in place of the video MCU: sustained rate, flow control, bad length, bad CRC, underrun.
5. **07-HIL:** UART commands for CW (every chip turns the phase the same way: a tone 250 kHz above the channel centre, at full power), modulated-continuous, channel set, VRM trim read and write.

## 5. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 07-1 | Lock-to-RF-on time (VRM already on) | ≤ 150 µs including the lock wait |
| 07-2 | PA disabled on lock loss | ≤ 2 µs |
| 07-3 | PSD with worst-case payload (all zeros, scrambler on) | ≤ 8 dBm / 3 kHz at +29 dBm |
| 07-4 | Output across V_CELL 3.0–4.2 V, after the drive calibration | ≥ +28.0 dBm, untrimmed and with VRM_TRIM; the range across the V_PA window and its upper limit: task 06-SIM-4 (open) |
| 07-5 | Unit-test coverage of the pattern selection and scrambler | 100 % of table and state paths |
| 07-6 | Packet interface at the full radio rate, 10 minutes, 1 Mchip/s | no lost or corrupted packet; every injected bad packet rejected |
| 07-7 | Stream at 78 Mbit/s, 10 minutes, video SPI busy (07-BENCH-1) | no early transmission-complete flag; IF phase locked to the reference |

## 6. Deliverables

`src/fw/` (STM32U545 project, built with the vendor toolchain), `src/sim/oqpsk_ref.py`, `src/sim/fcc_psd.py`, `src/tests/test_stage07.py`, `docs/stage07/REPORT.md` including the calibration procedures.
