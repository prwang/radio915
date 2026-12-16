# Study: a smaller synthesizer and modulator

**Status: candidate, not adopted.** The design is the one of PRDs 01 to 04 and 07: zero-IF, two DACs, 90° hybrid, two mixers, Wilkinson. This study measures it for area and works out one alternative, a one-bit digital IF (§3). The owner decides; on adoption PRDs 00 to 04 and 07, the bill of materials and the READMEs are rewritten to the chosen one and this file is deleted.
**Programs:** `src/prototypes/digital_if_table.py` (the candidate: stored patterns, its LC filter, levels) and `src/prototypes/digital_if.py` (the chain model, and a modulator running live, for §3.4); outputs in `src/prototypes/results/`. Every calculated value of §3 comes from them unless another source is named.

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
| **One-bit digital IF**, one mixer (§3) | About 285 mm²: hybrid 150, mixer 65, Wilkinson 25 and baseband 80 out; LC filter and second SAW, about 35, in | No DAC, no I/Q balance; VCO 15 MHz away from the final's output | Two SAWs, drive level, SPI rate (§3.5) |
| Direct modulation of the VCO and PLL (half-sine O-QPSK is MSK: ±250 kHz at 1 Mchip/s) | 400 mm² or more | No mixer, no image; LO level can fall well below +13 dBm | The 100 kHz loop tracks out the data, so two-point modulation is needed, calibrated over Kvco 19 to 35 MHz/V; VCO stays on the final's frequency. Not simulated |
| Integrated I/Q modulator | Not estimated | One chip for hybrid, mixers and Wilkinson | Its supply current: the efficiency margin is 0.1 points at a 3.0 V cell (`efficiency_budget.py`). No part looked up |
| Same architecture, smaller PLL package and hybrid, tighter tank clearance | 150 to 250 mm² | Least change | Least gain |

## 3. One-bit digital IF

### 3.1 Chain and values

`8 stored patterns → SPI, 75 Mbit/s → LC band-pass → one mixer → SAW → SAW → driver → final`

| Item | Value |
|---|---|
| IF | **15 MHz**, a whole number of cycles per chip. The image is 30 MHz from the carrier, so the image and its mirror stay below 960 MHz for every channel |
| Stream | 1 bit at 75 Mbit/s, 75 bits per chip at 1 Mchip/s; IF amplitude 1.0 of the bit level |
| Series arm of the LC filter, from the stream | **2.4 µH in series with 47 pF**; the capacitor also blocks DC |
| Shunt arm, across the mixer's IF port | **100 nH parallel to 1100 pF** |
| Filter design | 2 resonators, Butterworth, 4 MHz, 50 Ω both sides (exact: 2.81 µH, 40.0 pF, 100.0 nH, 1125 pF). With inductor Q 20 (start value): loss 2.1 dB, −3 dB at 13.1 and 17.5 MHz |
| LO | Below the carrier for 903 to 920 MHz (LO 888 to 905), above it for 921 to 927 MHz (LO 936 to 942) |

The LC parts are calculated values, not selected part numbers (00 §4.3 applies on adoption). The mixer's IF port is taken as 50 Ω; 03-DAT-1 reads it.

### 3.2 The stored patterns: all the modulation is offline

- **Eight patterns are enough.** Half-sine O-QPSK is MSK: in one chip the phase turns by +90° or −90°. Four start phases times two directions are all the waveforms there are.
- **No history is needed.** The stream is the sum of its one-chip pieces, so its error spectrum is the sum of theirs. A pattern whose own error is small in the band is good next to any neighbour.
- **History does not help a table cut from a delta-sigma modulator.** With 0, 1, 2 and 3 chips of history (8, 16, 32 and 64 patterns, amplitude 0.6) the error vector before the final is 6.6, 7.7, 7.7 and 9.6 %, after it 3.4, 5.5, 5.5 and 7.1 %. The state of a one-bit modulator depends on its whole past, so the pieces never join exactly.
- **The patterns are searched instead.** For each, the 75 bits that minimise the error energy behind the LC filter, weighted 100 times more inside ±1.5 MHz. No modulator and no stability limit, so the amplitude can be 1.0 instead of 0.6: 4.4 dB more drive and less noise. Error vector before the final 3.4 / 2.4 / 2.5 % at amplitude 0.6 / 0.8 / 1.0. The bits are in `results/digital_if_table.txt`.
- **Live work.** Per chip: the next chip and the 2-bit phase select one of eight patterns; five 15-bit SPI frames go out by DMA (the SPI takes frames of 4 to 16 bits). The table is 80 bytes; a packet can also be expanded into memory beforehand at 10 bytes per chip.

### 3.3 Result, 1 Mchip/s, SAW at its guaranteed attenuation, final as a hard limiter, LO leakage included

Worst of 903, 915, 920, 921 and 927 MHz, after the final:

| Case | Error vector | Highest 1 MHz from 960 MHz up | Highest 100 kHz outside 902–928 MHz, against the highest inside |
|---|---|---|---|
| Limit | 10 % (SYS-7, whole system) | −69.2 dBc/MHz (−41.2 dBm/MHz EIRP at +28 dBm) | −20 dB, or −30 dB if the power is measured as an average (47 CFR 15.247(d)) |
| 75 Mbit/s, one SAW | 2.3 % | −56.2, fails for 920 to 927 MHz; 903 and 915 MHz pass | −23.8 |
| **75 Mbit/s, two SAWs** | **2.3 %** | **−79.7, passes by 10 dB** | **−24.1** |
| 50 Mbit/s, two SAWs, same LC | 3.8 % | −76.9, passes by 7 dB | −19.9, misses −20 by 0.1 dB |

- The figure next to the band edges comes from channels 903 and 927. The ideal MSK waveform itself gives −25 dB there, so no modulator meets −30 dB on these two channels. With a linear final the 75 Mbit/s figure is −19.7 dB.
- The SAW attenuation between 882.5 and 902 MHz and between 928 and 970 MHz is interpolated, not guaranteed; the images of most channels fall there.
- 2 Mchip/s has no table yet: 75 Mbit/s is not a whole number of bits per chip.

### 3.4 Why the LC filter and the SAWs are both needed

Shown with a 4th-order modulator running live at 100 Mbit/s on a 25 MHz IF (`digital_if.py`; LC 2.7 µH + 15 pF, 36 nH ∥ 1100 pF, loss 3.7 dB), worst of 903, 915 and 927 MHz:

| Case | Error vector | Power in ±1.5 MHz | From 960 MHz up |
|---|---|---|---|
| One SAW, no LC | 15.0 % | 24.4 % | −22.1 dBc/MHz |
| LC and one SAW | 1.1 % | 99.5 % | −44.0 |
| LC and two SAWs | 1.1 % | 99.5 % | −71.5 |

- **Noise.** The SAW passes 26 of the 50 MHz between DC and half the bit rate, and the quantisation noise lies there. Shaping moves noise, it does not remove it: 6th and 8th order give the same output as 4th. A saturated final turns the noise into phase error and spectrum.
- **Image.** A saturated final mirrors an image to the other side of the carrier, 6 dB lower. With a 25 MHz IF one of the two falls above 960 MHz, in a restricted band, for every channel above 910 MHz. With 75 and 50 Mbit/s and an IF of a quarter of the bit rate (18.75 and 12.5 MHz) the 927 MHz channel still misses the limit, by 2.6 and 2.1 dB. This is why §3.1 uses 15 MHz.

### 3.5 What is open

1. **Bit rate of the STM32G431.** ST DS12589 Rev 6, Table 83, at 2.7 to 3.6 V (the rail is 2.8 V):

   | SPI mode | Maximum clock |
   |---|---|
   | Slave, sending (transmitter or full duplex) | 41 MHz, and only to a receiver with zero set-up time |
   | Slave, receiving only | 50 MHz |
   | Master, sending ("master transmitter" row, 1.71 to 3.6 V) | **50 MHz** |
   | Master ("master mode" row) | **75 MHz**; the table does not say that it holds for sending |

   The MCU is the master: it only sends, and the mixer needs no clock. 75 Mbit/s needs a bench test, also that frames follow each other without a gap. 75 MHz is the 150 MHz system clock divided by 2, made from the 26 MHz TCXO (26 / 13 × 75), so the IF has the accuracy of the carrier. Period jitter 21 ps rms at 150 MHz, 0.12° at 15 MHz; the jitter accumulated over longer times is not stated. If 75 Mbit/s fails, 50 Mbit/s is guaranteed and misses one limit by 0.1 dB; a shift register clocked at 100 MHz and loaded with bytes at 12.5 MHz is the other way (no part looked up, DMA rate not checked).
2. **Drive level.** 2.8 V from a 50 Ω source puts 10.3 mA peak into the mixer, 0.8 dB below its 1 dB compression at 11.2 mA: −3.1 dBm at RF. The driver then needs 21.2 dB with two SAWs against about 20 dB expected: **1.2 dB missing** (1.9 dB at 50 Mbit/s). With one SAW there would be 0.8 dB to spare. The source resistance of the pin at this current is not checked.
3. **LO leakage.** +10 dBm at the mixer and 42 dB of isolation give −32 dBm, −28.9 dBc before the SAWs; no offset trim can remove it. It is in the results of §3.3.
4. **VCO range.** 888 to 942 MHz, inside the 881 to 962 MHz of a typical varactor (`vco_tank.py`); at the varactor limits (876–949 and 888–976 MHz) the lower end has no margin.
5. **Not in the model:** clock jitter, unequal edges of the stream, mixer compression, SAW ripple and group delay, the real driver and final. A hard limiter probably overstates the mirrored image.

Pulling of the VCO by the final should fall, because the two are 15 MHz apart; not calculated.

## 4. Next

Decide between the digital IF and direct modulation: simulate direct modulation (error vector against the gain mismatch of the two modulation points), and test 75 Mbit/s from the SPI on a bench board and close the 1.2 dB of §3.5.
