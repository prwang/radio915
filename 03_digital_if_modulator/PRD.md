# PRD 03 — Digital IF modulator: stored one-bit patterns, 74LVC1G34 buffer, LC filter, MCA1-24LH+ diode mixer

**Read first:** `00_system/PRD.md`.
**Prototype programs** (in `src/prototypes/`, outputs in `src/prototypes/results/`): `if_filter.py` (the IF filter and the buffer), `digital_if_table.py` (the 8 stored patterns, `results/digital_if_table.json`), `diode_ring.py` (the ring switched by the IF, ngspice), `digital_if_chain.py` (level, the driver's gain budget, masks, supply of the buffer; `results/digital_if_chain.json`), `digital_if.py` (the chain model they share).
Modulation: O-QPSK with half-sine chips (constant envelope), 1 Mchip/s. The synthesizer generates the LO only; all modulation happens here, and all of it is computed offline.

## 0. How it works, and why

`8 stored patterns → SPI of the STM32U545, 78 Mbit/s → 74LVC1G34 on +3.3 V RF → 0805CS-222 + 47 pF in series, 0603CS-R10 ∥ 1000 pF across → MCA1-24LH+ IF port; LO +6 dBm at the LO port → RF port → two SAWs (PRD 04)`

- **Eight patterns are all the waveforms there are.** Half-sine O-QPSK is MSK: in one chip the phase turns by +90° or −90°. Four start phases times two directions give eight one-chip waveforms. The IF of 15 MHz makes a whole number of cycles in a chip, and 78 bits per chip at 78 Mbit/s is 3 × the 26 MHz reference, so the bit clock and the IF are locked to the reference of the LO.
- **No history is needed.** The stream is the sum of its one-chip pieces, so its error spectrum is the sum of theirs: a pattern whose own error is small in the band is good next to any neighbour.
- **The patterns are searched, not modulated.** For each, the 78 bits that minimise the error energy behind the LC filter, weighted 100 times more inside ±1.5 MHz of the IF (`digital_if_table.py`). No modulator runs in the loop, so there is no stability limit and the IF amplitude is the full bit level.
- **The IF switches the diodes.** The buffer drives the LC filter hard enough that the filtered IF current, not the LO, switches the ring: the ring passes the LO with its sign set by the IF, and the output follows the LO level. The mixer is passive and amplifies nothing, so the level at the driver comes from the LO and the IF current together (§2.3).
- **One mixer and a one-bit stream:** no analog baseband, nothing to balance, no offset to trim, and the VCO runs 15 MHz away from the transmitted frequency.
- **IF 15 MHz, LO side per channel.** The image is 30 MHz from the carrier. A saturated final mirrors the image to the other side of the carrier, so the LO is below the carrier for 903–920 MHz (LO 888–905 MHz) and above it for 921–927 MHz (LO 936–942 MHz): the image and its mirror then stay below 960 MHz, where the restricted band begins.
- **LC filter and two SAWs.** The stream carries quantisation noise up to half the bit rate. The LC filter removes it away from the IF; the SAWs remove what is left near the carrier and the image. A saturated final turns any noise that reaches it into phase error and spectrum. With one SAW, channels 920 to 927 MHz miss the limit from 960 MHz up (§2.4), so the chain has two.

## 1. Function and interfaces

| Port | Description | Level |
|---|---|---|
| `STREAM` | From stage 07: SPI data pin of the STM32U545 (PA7 or PB5), master, transmit only → U10 input | One bit per 12.8 ns (78 Mbit/s), 2.8 V logic; U10's input switches high from 2.0 V |
| `RP_03_LO` | From stage 02 `LO_OUT`, 50 Ω, to the MX1 LO port | +6 dBm in the stored design (+6.3 dBm at `RP_02_LO` less 0.3 dB of line and PLL tap); a design variable of `output_network_printed.py` from +6 dBm to the mixer's level, +10 dBm; 888–905 and 936–942 MHz |
| `RP_03_RF` | MX1 RF port → stage 04 SAW FL1, 50 Ω | −1.6 dBm typical, −2.3 dBm with the buffer at its data-sheet output limits (`digital_if_chain.py`) |
| Rail | +3.3 V RF (stage 06) → U10 | 37.8 mW, 11.5 mA (33.0 mA peak of IF current, with the switching term) |

## 2. Circuit

| Ref | Part | Value / notes |
|---|---|---|
| U10 | **Nexperia 74LVC1G34GW,125**, single buffer, TSSOP5, on +3.3 V RF | Straight into the filter, no series resistor. Output resistance from data sheet Rev. 7, Table 7, the VCC 3.0 V row, taken for 3.3 V (task 03-DAT-3): VOH 2.62 V typical, 2.3 V minimum at −24 mA; VOL 0.33 V typical, 0.55 V maximum at 24 mA (14.8 Ω typical, 26.0 Ω at the limits, `if_filter.py`); 15 MHz fundamental 1.55 V from the 3.3 V swing; tpd 2.0 ns typical, 4.1 ns maximum, inside the 12.8 ns bit; output current limit ±50 mA; CPD 15 pF |
| L10 | **Coilcraft 0805CS-222XGRC**, 2.2 µH ±2 % | Series arm. Q at least 16 at 25 MHz, self-resonance 105 MHz typical, DC resistance 4.0 Ω maximum, 140 mA (0805CS data sheet) |
| C10 | **Murata GRM1555C1H470JA01D**, 47 pF ±5 %, C0G, 50 V, 0402 | Series arm; also blocks DC |
| L11 | **Coilcraft 0603CS-R10XGRW**, 100 nH ±2 % | Shunt arm across the MX1 IF port. Q at least 34 at 250 MHz, self-resonance at least 1.4 GHz, DC resistance 0.58 Ω maximum, 400 mA (Coilcraft product page) |
| C11 | **Murata GRM1555C1H102JA01D**, 1000 pF ±5 %, C0G, 50 V, 0402 | Shunt arm |
| MX1 | **Mini-Circuits MCA1-24LH+** (level 10, LO/RF 300–2400 MHz, IF DC–700 MHz; conversion loss 7.26 dB and L–R isolation 42.42 dB at 901 MHz; RF input at 1 dB compression +5 dBm; IF current 40 mA maximum; RF power 50 mW maximum). Mouser: 255 in stock, thin. The datasheet names the MAC-24LH+ as its recommended replacement, same footprint and figures (7.13 dB at 900 MHz): layout takes either | One per unit. IF port from the filter; LO port from `RP_03_LO`; RF port to FL1 |

### 2.1 The stored patterns
`digital_if_table.py` writes the 8 patterns of 78 bits to `results/digital_if_table.json` (first bit first, hexadecimal and bits; start phase 0°, 90°, 180°, 270° × direction ±). Each has a correlation of 0.69–0.71 with its ideal IF waveform. The firmware stores them as they are (PRD 07 §2): 8 × 78 bits, 6 SPI frames of 13 bits per chip.

### 2.2 IF filter (`if_filter.py`)
- Series arm resonant at 15.65 MHz, shunt arm at 15.92 MHz. Driven from the buffer's 14.8 Ω into 50 Ω the response peaks at 15.4 MHz, 0.07 dB above 15 MHz, −3 dB at 13.7 and 18.0 MHz (2.80 dB rms from a 4 MHz wide Butterworth over 6–30 MHz, wider on the upper skirt).
- Inductors modelled from their data sheets, loss scaled with √f: Q 12.1 (0805CS-222) and 8.3 (0603CS-R10) at 15 MHz; the 0805CS-222 adds 17.4 Ω of loss.
- The 0805CS-222 carries 25.7 mA peak, 18.2 mA rms into 50 Ω against its 140 mA rating; 5.8 mW of loss in it.

### 2.3 Level (`diode_ring.py`, `digital_if_chain.py`)
At 15 MHz the buffer and the filter give the mixer 1.14 V open circuit from 26 Ω; the ring takes 27.1 mA peak at +6 dBm of LO (68 % of the mixer's 40 mA IF limit; 27.5 mA at +10 dBm), as a port of about 16 Ω, and the buffer gives 33.0 mA peak (its levels are specified at 24 mA; its limit is ±50 mA).

Output of the generic ring model (Broadcom's published HSMS-282x parameters) at 915 MHz against the LO at the mixer. The ring runs once per level, in parallel; the design range +6 to +10 dBm in 0.5 dB steps (`results/diode_ring.txt`), shown here in 1 dB steps:

| LO at the mixer, dBm | −6 | −3 | 0 | +3 | +6 | +7 | +8 | +9 | +10 |
|---|---|---|---|---|---|---|---|---|---|
| Output, dBm, generic ring | −11.78 | −8.80 | −5.85 | −2.97 | −0.29 | +0.46 | +1.06 | +1.49 | +1.82 |
| 3-IF product, dBc | −14.0 | −14.1 | −14.5 | −15.4 | −18.2 | −20.2 | −22.4 | −24.5 | −26.3 |

Below about +3 dBm the output is the LO less 6 dB; above it the IF current can no longer switch the larger LO current and the output compresses: 0.79 dB per dB of LO between +6 and +6.5 dBm, 0.31 dB per dB between +9.5 and +10 dBm. `diode_ring.curve` makes each column a smooth monotone function of the LO level (cubic Hermite pieces with PCHIP slopes, in JAX); `digital_if_chain.py` and, through `efficiency_budget.p_drv_in_dbm`, the optimiser of `output_network_printed.py` use that one function. As an ordinary mixer the same ring gives 5.95 dB of conversion loss where the MCA1-24LH+ datasheet gives 7.26 dB, so 1.31 dB is taken off its outputs.

| Item | Value |
|---|---|
| LO at the mixer | **+6 dBm** (stored design; design variable from +6 to +10 dBm) |
| Output at `RP_03_RF` | −1.6 dBm with the buffer typical, −2.3 dBm at its data-sheet output limits (26 Ω; the ring then takes 20.9 mA); −5.60 dBm after the two SAWs at 2.0 dB, the driver's input (`results/digital_if_chain.json`) |
| Level the mixer must give for the driver at the top of its current range | −1.7 dBm (`results/diode_ring.json`: drive +13.85 dBm at the design point of the idealised network, the GRF2013's compressed gain 19.55 dB at 56 mA, two SAWs at 2.0 dB); with the stage-05 network and SYS-3 the driver's gain does not close (PRD 04, task 04-SIM-2) |
| Driver input after the two SAWs against the LO at the mixer | −5.60 / −4.84 / −4.25 / −3.81 / −3.48 dBm at +6 / +7 / +8 / +9 / +10 dBm (`results/digital_if_chain.json`, `drv_in_table`) |
| LO through the mixer | −34.4 dBc against the signal (L–R isolation 42 dB) |
| 3-IF product | −18.2 dBc at the mixer; in the masks of §2.4 |

The MCA1-24LH+ in its ordinary mode is switched by a +10 dBm LO, about 20 mA peak, and +5 dBm of signal is its 1 dB compression. Here the IF switches it with 27 mA peak, harder than that LO, and the LO port carries +6 dBm (12.6 mA peak): just past that +5 dBm, which agrees with the model's saturation above +3 dBm.

### 2.4 Masks (`digital_if_chain.py`)
IF port as a soft limiter fitted to the ring's 3-IF product at the design's LO level (read from `results/output_network_printed.json`), LO leakage, SAWs at their guaranteed attenuation, final as a hard limiter (the worst case for the mirrored image), after the final; the program ends with RESULT: PASS when every mask holds. At the stored LO of +6 dBm:

| Channel, MHz | 903 | 909 | 915 | 920 | 921 | 924 | 927 |
|---|---|---|---|---|---|---|---|
| From 960 MHz up, dBc/MHz (limit −69.2) | −81.5 | −105.1 | −105.4 | −83.2 | −90.2 | −82.0 | −71.3 |
| Outside 902–928 MHz, dB (limit −20) | −28.2 | −32.7 | −42.0 | −33.8 | −32.7 | −27.8 | −28.2 |
| Error vector (system limit 10 %, SYS-7) | 3.4 % | 3.4 % | 3.4 % | 3.4 % | 3.4 % | 3.4 % | 3.4 % |

At +10 dBm, the top of the LO range, the 3-IF product falls to −26.3 dBc and the LO through the mixer rises to −32.5 dBc; the worst row from 960 MHz is −77.7 dBc/MHz at 927 MHz, outside 902–928 MHz −27.8 dB, error vector 3.4 %: the masks do not bound the LO level. With one SAW, from 960 MHz up: −53.1, −60.6 and −67.7 dBc/MHz at 920, 924 and 927 MHz, all above the limit. The SAW attenuation between 882.5 and 902 MHz and between 928 and 970 MHz is interpolated, not guaranteed; the images of most channels fall there.

## 3. Sub-layouts

- **IF loop.** U10, L10, C10, L11, C11 and the MX1 IF pin in one tight group, the ground returns of U10 and of the shunt arm to the same via cluster: 33 mA peak at 15 MHz flows around this loop. U10 decoupled with 100 nF + 10 pF at its VCC pin (start value).
- **Stream trace.** From the MCU's SPI data pin to U10 as short as the placement allows, guarded by ground on both sides; at least 5 mm from the LO and RF lines and the VCO can, crossing them only at 90°. The SPI clock is not routed to a pin (PRD 07 §2).
- **LO and RF.** `RP_03_LO` and `RP_03_RF` as 50 Ω microstrip (2.08 mm, tapered to the pins). Mixer land pattern from its datasheet, taking the MAC-24LH+ as well.
- **Task 03-EM-1:** EM of the LO line from `RP_02_LO` (with the PLL tap of PRD 01 §3.3) to the MX1 LO pin and of the RF line to FL1, with the mixer lands, cascaded in scikit-rf. Confirm 0.3 dB or less from `RP_02_LO` to the LO pin across 888–942 MHz (`LINE_DB` of `digital_if_chain.py`); otherwise put the computed loss into `LINE_DB` and re-run `digital_if_chain.py` and `efficiency_budget.py`.

## 4. Tasks

1. **03-DAT-1 (first):** read the MCA1-24LH+ datasheet in full and record, with page references: conversion loss against LO power, L–R isolation over 888–942 MHz, IF port impedance and DC resistance, land pattern; the same for the MAC-24LH+. Re-run `digital_if_chain.py` with them. Re-confirm both mixers by a live page with a screenshot (00 §4.3), because the stock is thin.
2. **03-DAT-3:** read the Nexperia 74LVC1G34 data sheet at VCC 3.3 V: supply range, output levels at 24 mA (Table 7) and V_IH for the 2.8 V stream from the MCU; it could not be opened from this machine. TI's SN74LVC1G34 (SCES519O) gives 1.65–5.5 V, output rows at 3 V and 4.5 V only and V_IH 2.0 V at 3–3.6 V. Put the output resistance into `if_filter.py` and re-run the chain.
3. **03-DAT-2:** Q of the 0805CS-222 and the 0603CS-R10 at 15 MHz. The model scales their data-sheet Q (given at 25 and 250 MHz) with √f; read Coilcraft's Q curves or measure, put the values into `if_filter.py` and re-run the chain.
4. **03-MEAS-1 (first board, prepared by the agent):** measure the switched ring on the MCA1-24LH+: output at 915 MHz and the 3-IF product against LO level from −3 to +10 dBm, with U10 and the filter driving its IF port from the stored stream. The design rests on a generic diode model; the measured curve replaces `diode_ring.py`'s table in `digital_if_chain.py`.
5. **03-SIM-1:** add to `digital_if.py` what the chain model leaves out, and re-check the masks and the error vector: clock jitter of the stream (STM32U545: 35 ps rms period jitter, 160 ps long-term, typical, PLL at 544 MHz: about 0.9° at 15 MHz, PRD 07), unequal rise and fall of U10, SAW ripple and group delay (PRD 04), the AM-PM of the real driver and final (05-HB-1). The hard limiter probably overstates the mirrored image.
6. **03-SIM-2:** patterns for 2 Mchip/s. A chip then has 39 bits and 7.5 IF cycles, so the start phase of the IF alternates from chip to chip and the 8 patterns of 1 Mchip/s do not apply. Search the table for 2 Mchip/s in `digital_if_table.py` and check its masks in `digital_if_chain.py`; until then the transmitter runs at 1 Mchip/s only.

## 5. Acceptance criteria

| ID | Criterion | Target |
|---|---|---|
| 03-1 | Output at `RP_03_RF`, 915 MHz, LO +6 dBm at the mixer, stored stream | ≥ −1.6 dBm (`results/digital_if_chain.json`; the driver's gain from there is PRD 04 task 04-SIM-2) |
| 03-2 | Masks of the chain after the final, every channel 903–927 MHz (simulated with the measured ring, then measured at the antenna) | From 960 MHz ≤ −69.2 dBc/MHz; outside 902–928 MHz ≤ −20 dB; error vector within the system's 10 % (SYS-7) |
| 03-3 | U10 output current, peak | ≤ 50 mA (its limit); IF current into MX1 ≤ 40 mA |
| 03-4 | LO at the MX1 LO pin, 888–942 MHz | +6 ± 0.5 dBm |
| 03-5 | Stream without gaps (PRD 07, 07-6) | 78 Mbit/s for 10 minutes, no early end of transfer, IF phase locked to the reference |

## 6. Deliverables

`src/params/stage03.yaml`; `src/circuit/stage03_chain.py` (promoted from `digital_if_chain.py`, with the measured ring); `src/tests/test_stage03.py`; KiCad sub-sheet; `docs/stage03/REPORT.md`.
