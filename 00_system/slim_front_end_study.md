# Study: a smaller synthesizer and modulator

**Status: candidate, not adopted.** The design is the one of PRDs 01 to 04 and 07: zero-IF, two DACs, 90° hybrid, two mixers, Wilkinson. This study measures it for area and works out one alternative, a one-bit digital IF (§3). The owner decides; on adoption PRDs 00 to 04 and 07, the bill of materials and the READMEs are rewritten to the chosen one and this file is deleted.
**Program:** `src/prototypes/digital_if.py`, output `src/prototypes/results/digital_if.txt`. Every calculated value of §3 comes from it unless another source is named.

## 1. Area of the present design, top layer

No schematic, layout or field solution of stages 01 to 04 exists. The figures are engineering estimates (start values) from package sizes and the PRDs' clearances. **The package sizes of the hybrid and the mixers are from memory, not from their drawings** (03-DAT-1 reads them).

| Block | mm² | What sets it |
|---|---|---|
| TCXO, ADF4106, loop filter | 130 | TSSOP-16 and its passives |
| VCO, cascode, LO stage, shield can | 270 | Tank loop 4.27 mm square with 3 mm clear all round: 105 mm² alone |
| 90° hybrid with its lines | 150 | Package about 14 × 9 mm |
| Two mixers | 130 | Packages about 7.6 × 6.4 mm each |
| Lumped Wilkinson | 25 | Printed arms would take about 350 |
| Baseband filters and V-to-I | 80 | Op-amps not chosen |
| 50 Ω lines and spacing | 100 | 2.08 mm wide |
| Regulators: VCO, SYN, 5 V | 55 | |
| **Total** | **940** (750 to 1200) | About 31 × 31 mm |

Not counted: MCU, SAW, driver, final, switching converters, and the 20 mm between the converters and the VCO can and PLL. For scale, the final's output network has a 12 × 12 mm outline.

## 2. Options

| Option | Area saved, estimate | For | Against |
|---|---|---|---|
| **One-bit digital IF**, one mixer (§3) | About 285 mm²: hybrid 150, mixer 65, Wilkinson 25 and baseband 80 out; LC filter and second SAW, about 35, in | No DAC, no I/Q balance; VCO 25 MHz away from the final's output | Image rejection, drive level, bit source (§3.4) |
| Direct modulation of the VCO and PLL (half-sine O-QPSK is MSK: ±250 kHz at 1 Mchip/s) | 400 mm² or more | No mixer, no image; LO level can fall well below +13 dBm | The 100 kHz loop tracks out the data, so two-point modulation is needed, calibrated over Kvco 19 to 35 MHz/V; VCO stays on the final's frequency. Not simulated |
| Integrated I/Q modulator | Not estimated | One chip for hybrid, mixers and Wilkinson | Its supply current: the efficiency margin is 0.1 points at a 3.0 V cell (`efficiency_budget.py`). No part looked up |
| Same architecture, smaller PLL package and hybrid, tighter tank clearance | 150 to 250 mm² | Least change | Least gain |

## 3. One-bit digital IF

### 3.1 Chain and values

`100 Mbit/s stream → LC band-pass → one mixer → SAW → SAW → driver → final`

| Item | Value |
|---|---|
| IF | **25.000 MHz** = a quarter of the bit rate; the PLL selects the channel |
| Stream | 1 bit at 100 Mbit/s, 4th-order band-pass delta-sigma, zeros spread over ±1 chip rate, noise gain 1.5 outside the band, IF amplitude 0.6 of the bit level |
| LC filter | 2 resonators, Butterworth, designed for 4 MHz bandwidth between 50 Ω and 50 Ω |
| Series arm, from the stream | **2.7 µH in series with 15 pF** (exact: 2.81 µH, 14.4 pF); the capacitor also blocks DC |
| Shunt arm, across the mixer's IF port | **36 nH parallel to 1100 pF** (exact: 36.0 nH, 1125 pF) |
| Filter result with inductor Q 20 (start value) | Loss 3.7 dB; −3 dB at 23.2 and 27.5 MHz; rejection 29 / 15 / 11 / 21 dB at 15 / 20 / 30 / 35 MHz |
| LO | Below the carrier for 903 to 915 MHz (LO 878 to 890), above it for 916 to 927 MHz (LO 941 to 952) |
| Image | 50 MHz from the carrier, beyond the LO |

The LC parts are calculated values, not selected part numbers (00 §4.3 applies on adoption). The mixer's IF port is taken as 50 Ω; 03-DAT-1 reads it.

### 3.2 Result, 1 Mchip/s, SAW at its guaranteed attenuation, final as a hard limiter

Worst of 903, 915 and 927 MHz, with LO leakage included:

| Case | Error vector | Power in ±1.5 MHz | Highest 1 MHz from 960 MHz up |
|---|---|---|---|
| Limit | 10 % (SYS-7, whole system) | — | −69.2 dBc/MHz (−41.2 dBm/MHz EIRP at +28 dBm) |
| One SAW, no LC | 15.0 % | 24.4 % | −22.1, fails |
| LC and one SAW | 1.1 % | 99.5 % | −44.0, fails |
| **LC and two SAWs** | **1.1 %** | **99.5 %** | **−71.5, passes by 2.3 dB** |

- Next to the band edges (channels 903 and 927) the highest 100 kHz outside 902–928 MHz is 26 dB below the highest inside. The ideal waveform gives 25 dB: it is the MSK spectrum itself. It meets a −20 dBc limit and not a −30 dBc one; which applies depends on how power is measured (47 CFR 15.247(d)).
- 2 Mchip/s at 915 MHz, same filter: error vector 3.7 %, −80.2 dBc/MHz.

### 3.3 Why the SAW alone is not enough

- **Noise.** The stream is clean around the carrier (0.9 % before the final), but the SAW passes 26 of the 50 MHz between DC and half the bit rate. Shaping moves noise, it does not remove it: 6th and 8th order give the same output as 4th. Before the final, only about 35 % of the power behind the SAW is signal, and a saturated final turns the rest into phase noise and spectrum.
- **Image.** One SAW guarantees 35 dB at 857.5–882.5 and 970–1005 MHz. A saturated final mirrors an image on one side of the carrier to the other, 6 dB lower, so for channels above 910 MHz one of the two always falls above 960 MHz, in a restricted band, whichever side the LO is on.

### 3.4 What does not close

1. **Drive level.** A 2.8 V stream through this filter puts 4.9 mA peak into the mixer: −9.4 dBm at RF against −1.5 dBm in PRD 03. The driver then needs 25.5 dB with one SAW and 27.5 dB with two; about 20 dB is expected, so **7.5 dB are missing**. At 9 mA peak, the drive of PRD 03, 2.3 dB are still missing with two SAWs. Levers: a stronger or differential logic buffer, a larger IF amplitude, higher inductor Q, more driver gain.
2. **LO leakage.** +10 dBm at the mixer and 42 dB of isolation give −32 dBm, −22.6 dBc before the SAWs, and no offset trim can remove it. It is in the results of §3.2. The SAW attenuation at 890 and 941–952 MHz is interpolated, not guaranteed.
3. **VCO range.** 878 to 952 MHz, against a computed window of 881 to 962 MHz for a typical varactor (`vco_tank.py`): the tank must be re-centred and widened.
4. **Bit source.** The STM32G431 cannot supply 100 Mbit/s from its SPI; §3.5 gives what it can do.
5. **Not in the model:** clock jitter, mixer compression, SAW ripple and group delay, the real driver and final. A hard limiter probably overstates the mirrored image.

Pulling of the VCO by the final should fall greatly, because the two are 25 MHz apart; not calculated.

### 3.5 The stream from the STM32G431

SPI clock limits, ST DS12589 Rev 6, Table 83, 2.7 to 3.6 V, voltage range 1 (the rail is 2.8 V):

| SPI mode | Maximum clock |
|---|---|
| Slave, sending (transmitter or full duplex) | **41 MHz**, and only to a receiver with zero set-up time |
| Slave, receiving only | 50 MHz |
| Master, sending ("master transmitter" row, 1.71 to 3.6 V) | **50 MHz** |
| Master ("master mode" row) | 75 MHz; the table does not say that it holds for sending |

- **Master or slave.** The MCU would be the master: it only sends, and the mixer needs no clock. Slave mode would serve only to take the bit clock from a cleaner source, and it is the slower one.
- **Clock.** 75 MHz is the 150 MHz system clock divided by 2, made from the 26 MHz TCXO (26 / 13 × 75), so that the IF has the accuracy of the carrier. The datasheet gives 21 ps rms period jitter at 150 MHz, 0.14° at an 18.75 MHz IF; the jitter accumulated over longer times is not stated.
- **Computing.** At 75 Mbit/s there are 2 processor cycles per bit: the delta-sigma loop cannot run live. The MCU can only replay stored bits: eight one-chip segments, chosen by the phase and the next chip, sent by DMA. Their joints raise the error vector (last column).

Simulated with the LC filter of §3.1 re-centred, two SAWs, LO leakage, hard limiter, worst of 903, 915 and 927 MHz; limit −69.2 dBc/MHz:

| Bit rate | IF | LC, exact values | Error vector | From 960 MHz up | Error vector with stored segments, 915 MHz |
|---|---|---|---|---|---|
| 100 Mbit/s | 25 MHz | §3.1 | 1.1 % | −71.5, passes | 4.4 % |
| 75 Mbit/s | 18.75 MHz | 2.81 µH + 25.6 pF; 64.0 nH ∥ 1125 pF | 1.6 % | −66.6 at 927 MHz, fails by 2.6 dB; 903 and 915 MHz pass | 3.8 % |
| 50 Mbit/s | 12.5 MHz | 2.81 µH + 57.6 pF; 144 nH ∥ 1125 pF | 3.6 % | −67.1 at 927 MHz, fails by 2.1 dB; 903 and 915 MHz pass | 8.0 % |

At 75 Mbit/s the image of the 927 MHz channel is at 964.5 MHz, where the SAW attenuation is interpolated and not guaranteed.

To keep 100 Mbit/s: the MCU writes bytes at 12.5 MHz to a parallel-load shift register clocked at 100 MHz. One more logic part and a 100 MHz clock; no part looked up, and the DMA rate to the port is not checked.

## 4. Next

Decide between the digital IF and direct modulation: simulate direct modulation (error vector against the gain mismatch of the two modulation points), and close the gain and LO plan of §3.4.
