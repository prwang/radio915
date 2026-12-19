# Study: a smaller synthesizer and modulator

**Status: candidate, not adopted.** The design is the one of PRDs 01 to 04 and 07: zero-IF, two DACs, 90° hybrid, two mixers, Wilkinson. This study measures it for area and works out one alternative, a one-bit digital IF (§3). The owner decides; on adoption PRDs 00 to 04 and 07, the bill of materials and the READMEs are rewritten to the chosen one and this file is deleted.
**Programs:** `src/prototypes/digital_if_table.py` (the candidate: stored patterns, its LC filter, levels), `src/prototypes/digital_if_switch.py` (an RF switch as the modulator, §3.8), `src/prototypes/digital_if_active.py` (the active mixer, §3.9) and `src/prototypes/digital_if.py` (the chain model, and a modulator running live, for §3.4); outputs in `src/prototypes/results/`. Every calculated value of §3 comes from them unless another source is named.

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
| **One-bit digital IF**, one mixer (§3) | About 285 mm²: hybrid 150, mixer 65, Wilkinson 25 and baseband 80 out; LC filter and second SAW, about 35, in | No DAC, no I/Q balance; VCO 15 MHz away from the final's output | Two SAWs, another MCU; with the diode mixer the drive level (§3.5), without it the top channels and a fast switch (§3.8) |
| Direct modulation of the VCO and PLL (half-sine O-QPSK is MSK: ±250 kHz at 1 Mchip/s) | 400 mm² or more | No mixer, no image; LO level can fall well below +13 dBm | The 100 kHz loop tracks out the data, so two-point modulation is needed, calibrated over Kvco 19 to 35 MHz/V; VCO stays on the final's frequency. Not simulated |
| Integrated I/Q modulator | Not estimated | One chip for hybrid, mixers and Wilkinson | Its supply current: the efficiency margin is 0.1 points at a 3.0 V cell (`efficiency_budget.py`). No part looked up |
| Same architecture, smaller PLL package and hybrid, tighter tank clearance | 150 to 250 mm² | Least change | Least gain |

## 3. One-bit digital IF

### 3.1 Chain and values

`8 stored patterns → SPI of an STM32U545, 78 Mbit/s → 74LVC1G34 → LC band-pass → MCA1-24LH+ → SAW → SAW → driver → final`

| Item | Value |
|---|---|
| IF | **15 MHz**, a whole number of cycles per chip. The image is 30 MHz from the carrier, so the image and its mirror stay below 960 MHz for every channel |
| Stream | 1 bit at 78 Mbit/s = 3 × the 26 MHz reference, 78 bits per chip at 1 Mchip/s; IF amplitude 1.0 of the bit level |
| Series arm of the LC filter, from the stream | **Coilcraft 0805CS-222 (2.2 µH) in series with 47 pF**; the capacitor also blocks DC |
| Shunt arm, across the mixer's IF port | **Coilcraft 0603CS-R10 (100 nH) parallel to 1000 pF** |
| Filter design | 2 resonators, parts chosen by the owner (18 December 2026), evaluated in `if_filter.py`: series arm resonant at 15.65 MHz, shunt arm at 15.92 MHz; driven from the 74LVC1G34's 14.8 Ω into the mixer's 50 Ω port the response peaks at 15.4 MHz, 0.07 dB above 15 MHz, −3 dB at 13.7 and 18.0 MHz (2.8 dB rms from a 4 MHz Butterworth over 6–30 MHz, wider on the upper skirt). Inductors from their data sheets: 0805CS-222 Q 16 at 25 MHz, self-resonance 105 MHz; 0603CS-R10 Q 34 at 250 MHz, self-resonance at least 1.4 GHz (Coilcraft's product pages); loss scaled with √f, so Q 12 and 8 at 15 MHz. No series resistor |
| LO | Below the carrier for 903 to 920 MHz (LO 888 to 905), above it for 921 to 927 MHz (LO 936 to 942) |

Part numbers, checked in stock on 18 December 2026 (`parts_live_check.md`): Coilcraft 0805CS-222XGRC and 0603CS-R10XGRW (both ±2 %), Murata GRM1555C1H470JA01D (47 pF) and GRM1555C1H102JA01D (1000 pF), C0G, 50 V, 0402. The mixer's IF port is taken as 50 Ω for this evaluation; §3.10 drives the real ring.

### 3.2 The stored patterns: all the modulation is offline

- **Eight patterns are enough.** Half-sine O-QPSK is MSK: in one chip the phase turns by +90° or −90°. Four start phases times two directions are all the waveforms there are.
- **No history is needed.** The stream is the sum of its one-chip pieces, so its error spectrum is the sum of theirs. A pattern whose own error is small in the band is good next to any neighbour.
- **History does not help a table cut from a delta-sigma modulator.** With 0, 1, 2 and 3 chips of history (8, 16, 32 and 64 patterns, amplitude 0.6) the error vector before the final is 7.7, 8.9, 7.4 and 8.8 %, after it 6.9, 6.8, 3.8 and 7.3 %: scatter, no trend. The state of a one-bit modulator depends on its whole past, so the pieces never join exactly.
- **The patterns are searched instead.** For each, the 78 bits that minimise the error energy behind the LC filter, weighted 100 times more inside ±1.5 MHz. No modulator and no stability limit, so the amplitude can be 1.0 instead of 0.6: 4.4 dB more drive and less noise. Error vector before the final 3.8 / 3.0 / 2.6 % at amplitude 0.6 / 0.8 / 1.0. The bits are in `results/digital_if_table.txt`.
- **Live work.** Per chip: the next chip and the 2-bit phase select one of eight patterns; six 13-bit SPI frames go out by DMA. The table is 96 bytes; a packet can also be expanded into memory beforehand at 12 bytes per chip.

### 3.3 Result, 1 Mchip/s, SAW at its guaranteed attenuation, final as a hard limiter, LO leakage included

Worst of 903, 915, 920, 921 and 927 MHz, after the final:

| Case | Error vector | Highest 1 MHz from 960 MHz up | Highest 100 kHz outside 902–928 MHz, against the highest inside |
|---|---|---|---|
| Limit | 10 % (SYS-7, whole system) | −69.2 dBc/MHz (−41.2 dBm/MHz EIRP at +28 dBm) | −20 dB, or −30 dB if the power is measured as an average (47 CFR 15.247(d)) |
| One SAW | 1.9 % | −56.1, fails for 920 to 927 MHz; 903 and 915 MHz pass | −25.2 |
| **Two SAWs** | **1.9 %** | **−78.3, passes by 9.1 dB** | **−25.8** |

- The figure next to the band edges comes from channels 903 and 927. The ideal MSK waveform itself gives −25 dB there, so no modulator meets −30 dB on these two channels.
- The SAW attenuation between 882.5 and 902 MHz and between 928 and 970 MHz is interpolated, not guaranteed; the images of most channels fall there.
- 2 Mchip/s would have 39 bits per chip and an IF of 7.5 cycles per chip; no table has been made for it.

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

1. **MCU.** The STM32G431 of PRD 07 cannot send this stream; §3.6 proposes another.
2. **Drive level.** 2.8 V from a 50 Ω source puts 10.3 mA peak into the mixer, 0.7 dB below its 1 dB compression at 11.2 mA: −3.0 dBm at RF. The driver then needs 21.1 dB with two SAWs against about 20 dB expected: **1.1 dB missing**. With one SAW there would be 0.9 dB to spare. A larger swing cannot close it, because the mixer compresses.
   - **Why the level is so high.** The diode mixer is passive and amplifies nothing. The driver needs −5.9 dBm for +14.1 dBm out; two SAWs add 4 dB and the mixer loses 7.3 dB, so its IF port needs +5.4 dBm, 11.7 mA peak. That is above its 1 dB compression, +5 dBm. The LO is +10 dBm at the mixer because the LO, not the signal, must switch the diodes.
   - **The MCU pin supplies that power.** It gives about 13 mA peak into the filter, 10.3 mA of which reach the mixer. Table 96 guarantees a drop of 0.4 V at 8 mA and 1.3 V at 20 mA, and 20 mA is the absolute maximum of a pin (Table 31). It is inside the rating, but the level then depends on the output resistance of a logic pin (50 Ω assumed, which is the 8 mA limit), and unequal high and low sides distort the stream. **A logic buffer between the pin and the filter is needed**; none is selected.
3. **LO leakage.** +10 dBm at the mixer and 42 dB of isolation give −32 dBm, −29.0 dBc before the SAWs; no offset trim can remove it. It is in the results of §3.3.
4. **VCO range.** 888 to 942 MHz, inside the 881 to 962 MHz of a typical varactor (`vco_tank.py`); at the varactor limits (876–949 and 888–976 MHz) the lower end has no margin.
5. **Not in the model:** clock jitter, unequal edges of the stream, mixer compression, SAW ripple and group delay, the real driver and final. A hard limiter probably overstates the mirrored image.

Pulling of the VCO by the final should fall, because the two are 15 MHz apart; not calculated.

### 3.6 MCU: STM32U545 instead of the STM32G431

**If the digital IF is adopted: STM32U545, 48 pins, version with the internal step-down converter (suffix Q), with its supply and I/O on the +2.8 V DIG rail** (owner's decision, 16 December 2026: I/O stays at 2.8 V, the core runs from the converter). The STM32G431 was chosen for its two 15 Msps DACs with op-amps, which this option does not use.

Sources: ST DS12589 Rev 6 (Tables 45, 70, 83) and ST DS14216 Rev 5 (Tables 23, 40, 87, 96, 115, 136), ST RM0456 Rev 7 (chapters 10 and 68), ST errata ES0587.

| | STM32G431 | STM32U545 |
|---|---|---|
| SPI clock, master sending, 2.7 to 3.6 V | 50 MHz ("master transmitter" row; the "master mode" row says 75 MHz) | **80 MHz** |
| The same at 1.71 to 2.7 V | 50 MHz | 75 MHz; 50 MHz when the clock pin is PA5, PA9, PC10, PB3 or PB13 |
| SPI clock, slave sending | 41 MHz | 35.5 MHz at 2.7 V or more, 37 MHz below |
| 78 MHz from the 26 MHz TCXO | No: above its SPI limit. 75 MHz neither: the PLL input must be 2.66 MHz or more, and 26 / 13 is 2 MHz | Yes: 26 / 2 × 24 = 312 MHz in the PLL, / 2 = 156 MHz system clock, / 2 = 78 MHz, all in whole numbers |
| Clock jitter | 21 ps rms period at 150 MHz | 35 ps rms period, 160 ps long-term (typical, PLL at 544 MHz): 0.9° at 15 MHz, about 1.5 % of error vector |
| Processor, memory | Cortex-M4 170 MHz, 32 KB flash, 22 KB + 10 KB RAM | Cortex-M33 160 MHz, 512 KB flash, 274 KB RAM: whole packets can be expanded beforehand |
| Run current at 160 MHz, typical, peripherals off | Not compared | **7.35 mA at 3.0 V with the converter** (Table 40), 13.0 mA with the linear regulator |
| DAC | Four, two of them 15 Msps | Two, 12 bit, slow: enough for `VG_TRIM` and `DRV_TRIM` |
| SPI ports | 3 | 3: video MCU, ADF4106, stream |

**1.8 V for the MCU: possible, but worse here.**

| Signal | At 1.8 V |
|---|---|
| Stream | **The swing is the transmitter's drive: −3.8 dB.** 6.6 mA into the mixer, 5.0 dB of driver gain missing instead of 1.1 dB. A buffer on 2.8 or 3.0 V restores it, with one more part and a second logic rail |
| SPI rate | 75 MHz maximum: 78 Mbit/s is out. 75 MHz needs the PLL's fractional mode |
| ADF4106 inputs | Fit: high from 1.4 V, low below 0.6 V (search excerpt of its datasheet, not read in full) |
| ADF4106 MUXOUT | Open drain with a pull-up to 1.8 V (option in the ADF4106-EP datasheet; confirm for the standard part) |
| ADF4106 supply | 2.7 to 3.3 V: it stays on 2.8 V, as do the VCO, LO stage and driver on 2.8 and 3.0 V. The radio is not a 1.8 V design in any case |
| TCXO | Fits: 1.68 to 3.63 V |
| TPS63070 EN, PS/SYNC | Fit: 0.83 V, and 1.1 V for a synchronising clock; PG pulled up to 1.8 V |
| `VG_TRIM` | 3.2 V at the gate needs a buffer gain of 2.0 or more instead of 1.25: the DAC reaches 1.6 V with its output buffer |
| `DRV_TRIM` | 1.6 V may not reach 40 mA in the GRF2013: its VENABLE curve is unread (04-DAT-1) |
| ADC dividers, `VRM_TRIM` | New values |
| Video MCU | Must accept 1.8 V logic; its level is not specified |
| Power | The core does not need a low rail: the converter of the Q version makes its voltage from 2.8 V |

**Core supply.** At the 156 MHz system clock the core needs voltage range 1, 1.2 V (above 110 MHz); 1.0 V is range 3, up to 55 MHz. The SPI rates above also hold in range 1. The converter needs 2.2 µH, 10 µF and 2 × 2.2 µF. ST warns that its noise can disturb an application: ripple on the 2.8 V rail is amplitude noise on the stream, and 3 MHz (the frequency at which ST specifies the capacitors) is just outside the LC filter. Firmware can switch to the linear regulator while transmitting, at 5.6 mA more.

### 3.7 Gaps in the SPI stream

A missing bit clock shifts the IF by 69° (15 / 78 of a cycle) and every later chip by one bit, so one gap loses the packet.

| | Master (chosen) | Slave with an external clock |
|---|---|---|
| Rate when sending | 80 MHz | 35.5 MHz: too slow for 78 Mbit/s |
| Between frames | No gap: "SCK flow is continuous when MIDI[3:0] = 0" (RM0456, Figure 853) | Set by the external clock |
| FIFO runs empty | The clock stops until data arrives: a gap | The clock goes on, but a dummy frame and then a fixed or stale pattern are sent: wrong bits, also a lost packet |

Slave mode therefore does not remove the risk; it changes a pause into wrong data. The risk in both is an empty FIFO, and that is a matter of DMA:

- **Margin.** SPI1 or SPI2 (SPI3 takes only 8- and 16-bit frames): a 16-byte FIFO holds 8 frames of 13 bits, 1.33 µs. The DMA refills 4 frames at a time with two 32-bit writes; from the request it has the other 4 frames, **667 ns or 104 clock cycles**, before the FIFO is empty.
- **Load.** 3 million 32-bit transfers per second, one in 52 clock cycles.
- **Nothing is computed while sending.** The packet is expanded into RAM first, 12 bytes per chip: 13 KB for 127 bytes of payload with 6 bytes of header at 1 chip per bit. One DMA block at the highest priority, no interrupt in the path.
- **Settings.** MIDI = 0, MSSI = 0, transfer size 0 (unlimited), RDY not used, transmit only. The bit clock itself is not routed to a pin, so the slow clock pins do not matter. Data pin PA7 or PB5; PA12 and PB15 are slow.
- **Detection.** The master has no underrun flag; the transmission-complete flag rises when the FIFO and the shifter run empty. If it rises before the end of the packet, firmware drops the packet and counts it.
- The nine SPI errata listed in ES0587 Rev 6 concern CRC, mode faults, the RDY pin, autonomous mode, the slave side and the end of a transfer; none is about gaps between the frames of a master.

Open before adoption: pin assignment on the 48-pin Q package, which gives up pins to the converter; bench test of §3.7 (78 Mbit/s for 10 minutes with the video SPI busy, no early transmission-complete flag, IF phase checked against the reference); measured jitter with the converter on and off. Stock: checked in the browser by the owner, 16 December 2026.

### 3.8 No diode mixer and no LC filter: the stream switches the sign of the LO

The stream has two levels, so multiplying by it needs no linear mixer: a switch that takes the LO from the 0° or the 180° output of a balun multiplies the LO by +1 or −1. The stream drives only a control input. The balun is needed: one SPDT that turns the LO on and off leaves a carrier stronger than the signal, one IF away.

| | Diode mixer and LC (§3.1) | Balun and switch, 182 Mbit/s |
|---|---|---|
| Current from the MCU | 13 mA peak | Control input only |
| Level at RF, LO stage at +13 dBm | −3.0 dBm | **+6.5 dBm** (balun 1.0 dB, assumed; switch 0.8 dB; IF amplitude 1.2 of the stream) |
| Driver gain, two SAWs | 1.1 dB missing | **8.4 dB to spare**: the LO stage could fall to about +5 dBm |
| Noise removed by | LC filter, SAWs | Shape of the noise, SAWs |

**The noise shaping knows the masks.** (`digital_if_switch.py`, outputs `results/digital_if_switch_78.txt`, `_156.txt`, `_182.txt`.)

1. A look-ahead noise shaper (beam search on the optimal filter) weights the error by what the two SAWs pass, with extra weight where pairs of noise lines would mix to 960 MHz.
2. Bit flips with the SAWs and a hard-limiting final inside the loop, scored against the limits themselves: every 1 MHz from 958.5 MHz, every 100 kHz outside 902–928 MHz, and the error vector.
3. Patterns, IF and LO side are chosen for each channel: they are only stored numbers.

**Bit rate is the main lever.** The SAW passes 26 MHz, which is 52 million real samples per second. By rate-distortion theory 78, 156 and 182 Mbit/s can hold the passed noise at best about 9, 18 and 21 dB below the signal, whatever the search. The IF decides where image and noise fall: the best is 25 or 32 MHz for most channels.

**What the STM32U545 can send.** The plain SPI ends at 80 MHz. The OCTOSPI can send on one line at both clock edges (RM0456 chapter 28): up to 100 MHz of clock at 2.7 V or more with a quarter-cycle output delay (DHQC, prescaler not 0; DS14216 Table 129). 26 MHz / 2 × 28 = 364 MHz, / 2 = 182 MHz of kernel clock (up to 200 MHz is allowed for the OCTOSPI only), / 2 = 91 MHz: **182 Mbit/s**. Table 129 was measured in quad and octal mode. The FIFO has 32 bytes, 1.4 µs; a chip takes 23 bytes of RAM. **The manual promises an uninterrupted clock for the SPI, not for the OCTOSPI**: chapter 28 does not say what the clock does between bytes of a write or when the FIFO runs empty. Only a bench test can show it.

Result, two SAWs, highest 1 MHz from 960 MHz up, before / after the hard-limiting final, dBc/MHz; limit −69.2; bold = passes in both:

| Channel, MHz | 78 Mbit/s | 156 Mbit/s | 182 Mbit/s | IF and LO at 182, MHz | Error vector at 182 | Outside 902–928 at 182, after (limit −20 dB) |
|---|---|---|---|---|---|---|
| 903 | −85.8 / −63.3 | −68.2 / −67.0 | **−83.3 / −80.6** | 25, 878 | 1.6 % | −25.0 |
| 909 | **−81.3 / −70.9** | **−71.1 / −79.2** | **−78.9 / −71.9** | 25, 884 | 1.4 % | −29.1 |
| 915 | −64.8 / −74.6 | **−73.1 / −78.8** | **−73.1 / −78.8** | 32, 947 | 1.1 % | −31.7 |
| 918 | −70.1 / −65.1 | −69.5 / −67.6 | −69.5 / −68.0 | 25, 943 | 1.0 % | −30.2 |
| 921 | −82.9 / −55.4 | **−73.3 / −72.6** | **−73.1 / −70.7** | 25, 946 | 1.1 % | −27.3 |
| 924 | −73.5 / −47.6 | −73.3 / −62.9 | −73.2 / −61.0 | 25, 949 | 1.4 % | −23.0 |
| 927 | −69.6 / −41.0 | −73.1 / −51.7 | −73.3 / −55.8 | 32, 959 | 1.7 % | −22.1 |

- **At 182 Mbit/s the masks are met from 903 to 921 MHz**, except 918 MHz by 1.2 dB (an IF or search choice, not a limit: its neighbours pass). **924 and 927 MHz fail** by 8 and 13 dB.
- **Why the top channels fail.** Noise of the passband 17 to 25 MHz below the carrier mixes in pairs to beyond 960 MHz, only 33 MHz above 927. For 903 MHz that distance is 57 MHz.
- Before the final every channel passes at 182 Mbit/s. The hard limiter is the worst case; the real final lies between the two figures (05-HB-1 gives its AM-AM and AM-PM).
- Power in the channel after the final: 95 to 98 % at 182 Mbit/s, 80 to 93 % at 78.
- Bits of unequal length (every second bit 0.5 ns late, the tolerance of the OCTOSPI clock) change the results by at most 1.1 dB after the final.
- One chip of history did not improve the score in a trial at 927 MHz and 156 Mbit/s; eight patterns per channel stay.
- The balance of balun and switch is assumed to leave the LO at −25 dBc. Slow or unequal switch edges and clock jitter are not in the model.

**Open: the switch itself.** A bit lasts 5.5 ns at 182 Mbit/s. The ADG919 (datasheet) needs 6.6 ns on and 6.5 ns off, rise and fall 6.1 ns typical, and 2.75 V at most: **too slow, and its supply is below our 2.8 V**. The function is an exclusive-OR of LO and stream, so a fast differential logic gate or an active (Gilbert) mixer can do the same. RF switches with 2 ns edges exist (ADRF5020, HMC986A; search excerpts), but they need a negative supply or negative control voltages.

**Ways to the top channels:** limit the channel plan to 921 MHz (the DTS rules do not ask for the whole band), a higher bit rate (312 Mbit/s still gives −65 at 927 MHz in a trial), less saturation in the final, or the LC filter of §3.1.

### 3.9 Active mixer, TC4-1WX+, LC filter, SPI at 78 Mbit/s

The chain of §3.1 with an active mixer in place of the diode mixer, driven through a 4:1 transformer. **No suitable part is in stock (§3.10 is preferred instead).** The results below use the LT5560's datasheet figures as the reference model; the LT5560 itself fails the stock check (00 §4.3) and is not orderable. It avoids the two risks of §3.8, the fast switch and the OCTOSPI. Program `digital_if_active.py`, output `results/digital_if_active.txt`.

`8 stored patterns → SPI, 78 Mbit/s → 200 Ω → LC band-pass → TC4-1WX+ → LT5560 → SAW → SAW → driver → final`

| | Diode mixer (§3.1) | Sign switch (§3.8) | **LT5560, TC4-1WX+ and LC** |
|---|---|---|---|
| Stream | SPI, 78 Mbit/s | OCTOSPI, 182 Mbit/s, gaps not excluded | **SPI, 78 Mbit/s, no gaps by the manual (§3.7)** |
| Highest 1 MHz from 960 MHz up, behind a hard-limiting final, worst of 7 channels (limit −69.2 dBc/MHz) | −79.2 | −55.8, fails at 924 and 927 MHz | **−77.2 before the final, −81.0 after: all channels from 903 to 927 MHz pass** |
| Outside 902–928 MHz, after the final (limit −20 dB) | −25.3 | −22.1 | **−24.8** |
| Error vector after the final | 1.7 % | 1.7 % | **1.8 %** |
| LO at the mixer | +10 dBm | 0 to +13 dBm | **−2 dBm** (−6 to +1 dBm allowed) |
| LO leaking to the output, against the signal | −29.0 dBc | −25 dBc (assumed) | **−39.1 dBc** |
| Current from the MCU pin | 13 mA peak | Control input only | **3.7 mA peak** |

**LT5560, from its datasheet** (5560f): upconverting to 900 MHz at 3 V and −2 dBm of LO: gain 2.4 dB, input 1 dB compression −2.8 dBm, IIP3 +9.0 dBm, LO to output −41 dBm, 10 mA typical and 12 mA maximum, 2.7 to 5.3 V; 3 × 3 mm DFN-8. The input is a common-base stage: 28.5 Ω between the pins at 70 MHz (Table 2), and each pin sources up to 6 mA of DC current to ground. The output needs a 4:1 balun to 50 Ω (the 850–940 MHz board uses one, with 27 nH and 2.2 pF).

**TC4-1WX+, from its datasheet** (Mini-Circuits, Rev. D): impedance ratio 4 (secondary to primary), 3 to 800 MHz, 0.83 dB typical at 10 MHz and 0.88 dB at 100 MHz, 30 mA DC maximum, isolated windings with a centre tap on the secondary, 3.81 × 3.81 mm.

- **Orientation.** The mixer is on the primary, the stream on the secondary: the filter sees 4 × 28.5 = 114 Ω and the pin carries 3.7 mA for the 4.8 mA that reach the mixer. One end of the secondary is driven, the other end and the centre tap are grounded. The mixer pins have no centre tap on this side, so each returns its 6 mA through a 3.3 µH choke (311 Ω at 15 MHz) to the bias resistor R1 (3 Ω in the datasheet). The datasheet's own boards put the mixer on a centre-tapped winding instead; that way round the transformer would step the impedance down toward the MCU.
- **Gain budget** (`digital_if_active.py`, drive of the final from `results/final_stage_drive.txt`). The stream puts −4.9 dBm into the LT5560 (target −4.3; the standard part values leave it 0.6 dB low), −2.5 dBm comes out, two SAWs take 4.0 dB typical, −6.5 dBm reaches the driver. The driver's gain at 915 MHz on 3.0 V is not read yet (04-DAT-1); about 20 dB is expected.

  | Drive the final needs | SAWs at 2.0 dB (typical) | SAWs at 3.0 dB (maximum) |
  |---|---|---|
  | +14.10 dBm, design point | **−0.6 dB short** | −2.6 dB |
  | +15.40 dBm, board at 60 °C and V_PA at its minimum | −1.9 dB | −3.9 dB |

  The mixer cannot simply be driven harder: its output at 1 dB compression is about −1.4 dBm, 1.1 dB above the operating point. Levers: the series resistor one E24 step lower (gives back the 0.6 dB of rounding), the LT5560's current from 10 up to 13.4 mA (more linearity, its Figure 14), the GRF2013's real gain and bias at 915 MHz, and one SAW instead of two (+2 dB, but then 920 to 927 MHz fail as the filter stands, §3.3).
- **Filter**, on the stream side of the transformer, fitted to the response that §3.3 checked, then rounded one part at a time: **200 Ω in series with the pin, series 8.2 µH + 16 pF, shunt 220 nH ∥ 470 pF across the secondary.** −3 dB at 13.1 and 17.4 MHz. With 0 Ω or 50 Ω of pin resistance instead of the assumed 25 Ω, the level moves by −0.05 or −1.1 dB; after rounding it is 0.6 dB below target.
- **Supply.** The +13 dBm LO stage (45 mW) goes; the cascode of PRD 02 gives 0 to +2 dBm. The mixer takes 30 mW on the +3.0 V rail. 17 mW less from the cell: battery-to-RF at a 3.7 V cell from 50.9 to 51.6 % (by `digital_if_active.py` from `results/efficiency_budget.txt`).
- **Still two SAWs.** With one, 920 to 927 MHz fail because of the image (§3.3).
- **Mixer candidates** (none in stock by the live check yet). MACA-242H+ (Mini-Circuits datasheet): a diode ring with an LO amplifier, 9.0 dB conversion loss at 900 MHz, LO −3 dBm, 5 V and up to 110 mA: too much power. MAX2671 (search excerpts): 2.7 to 5.5 V, 11.8 mA, but IF input 40 to 500 MHz, which our 15 MHz IF misses. LTC5562 (search excerpts): 2.7 to 3.6 V, about 15 mA, LO −4 to +2 dBm, gain about 1 dB. LT5578: not read. Datasheets other than Mini-Circuits' could not be fetched from here.
- **Open:** the mixer part; the LO match; the PLL tap, which hangs on the +13 dBm line today.

### 3.10 Design: 24 mA logic buffer switching a diode mixer, LO at +6 dBm, SPI at 78 Mbit/s

Owner's decision, 18 December 2026, for this study (branch `slim-synth-mod`): this is the design of the digital IF. The PRDs are not changed by it.

`8 stored patterns → SPI of the STM32U545, 78 Mbit/s → 74LVC1G34 on +3.0 V → 0805CS-222 + 47 pF, 0603CS-R10 ∥ 1000 pF → MCA1-24LH+ → SAW → SAW → driver → final`
`LO stage at +6.3 dBm → 0.3 dB of line and PLL tap → mixer LO port at +6 dBm`

Programs: `if_filter.py`, `diode_ring.py` (ngspice), `digital_if_final.py`; outputs `results/if_filter.txt` and `.json`, `results/diode_ring.txt`, `results/digital_if_final.txt`.

**The IF switches the diodes.** The buffer drives the LC filter hard enough that the filtered IF current, not the LO, switches the ring: the ring then passes the LO with its sign set by the IF, and the output follows the LO level. At 15 MHz the buffer (14.8 Ω) and the filter, whose 0805CS-222 adds 17 Ω of loss, give the mixer 1.04 V open circuit from 26 Ω; the ring takes 23.6 mA peak, as a port of about 18 Ω, and the buffer then gives 29.3 mA peak.

| LO at the mixer, dBm | −6 | −3 | 0 | +3 | +6 | +10 | +13 |
|---|---|---|---|---|---|---|---|
| Output at 915 MHz, dBm (generic ring model) | −11.9 | −9.0 | −6.0 | −3.2 | −0.6 | +1.2 | +1.7 |

Below about +3 dBm the output is the LO less 6 dB; above it the IF current can no longer switch the larger LO current and the output saturates. The ring is a generic Schottky model (Broadcom's published HSMS-282x parameters): as an ordinary mixer it gives 6.0 dB of conversion loss where the MCA1-24LH+ datasheet gives 7.26 dB, so 1.26 dB is taken off its outputs.

**Design values**

| Item | Value |
|---|---|
| LO at the mixer | **+6 dBm** (+5.9 dBm gives exactly the level the driver needs); LO stage at +6.3 dBm |
| Mixer output | −1.8 dBm with the buffer typical, −2.7 dBm at its data-sheet output limits (26 Ω, the ring then takes 18.9 mA), after the 1.26 dB correction |
| Gain budget, two SAWs at 2.0 dB, driver 20 dB | **+0.1 dB**: zero within the accuracy of the ring model; −0.8 dB with the buffer at its data-sheet limits |
| Buffer | Nexperia 74LVC1G34GW on +3.0 V, straight into the filter (no series resistor) |
| LC filter | Coilcraft 0805CS-222 + 47 pF in series, Coilcraft 0603CS-R10 ∥ 1000 pF across the mixer's IF port (§3.1) |
| Product 3 IF away | −20.9 dBc at the mixer (in the mask check below) |
| LO through the mixer | −34.2 dBc (L-R isolation 42 dB, datasheet) |

**Parts, cross-checked against their data sheets**

| Part | Function | Data sheet figures used | Check |
|---|---|---|---|
| Nexperia **74LVC1G34** (single buffer; TSSOP5 `74LVC1G34GW`) | Drives the LC filter from the MCU's stream | At VCC 3.0 V: VOH 2.62 V typical, 2.3 V minimum at −24 mA; VOL 0.33 V typical, 0.55 V maximum at 24 mA; tpd 2.0 ns typical, 4.1 ns maximum; input high from 2.0 V; output current limit ±50 mA; CPD 15 pF (data sheet Rev. 7, Tables 5, 7, 8) | Output resistance 15.8 Ω high side, 13.8 Ω low side typical, 26 Ω at the limits. 29.3 mA peak at the IF: the data sheet gives no output-current limit in its operating conditions, 24 mA is the point where the levels are specified, and ±50 mA is the limiting value. Edges and delay well inside the 12.8 ns bit; the U545's 2.8 V I/O drives its input. Supply 30.6 mW with the switching term. In stock: TME 1,529, Rochester 111,000 (Active) |
| Mini-Circuits **MCA1-24LH+** | Diode mixer, switched by the IF | Level 10 (LO +10 dBm), RF input at 1 dB compression +5 dBm, IF current 40 mA maximum, RF power 50 mW maximum, conversion loss 7.26 dB and L-R isolation 42.42 dB at 901 MHz | In the ordinary mode a +10 dBm LO (about 20 mA peak) switches the ring and +5 dBm of signal is its 1 dB compression. Here the IF switches it with 24 mA peak, as hard as that LO, and the LO port carries +6 dBm (12.6 mA peak): just past that +5 dBm, which agrees with the model's saturation above +3 dBm. IF current at 59 % of its limit |
| RFMi SF2098H ×2 | SAWs | PRD 04 §3 | As in §3.3 |
| ST STM32U545, version with converter | Stream and control | §3.6 | Owner's stock check, 16 December 2026 |
| Coilcraft **0805CS-222XGRC** (±2 %) | Series inductor of the filter | 2200 nH at 25 MHz, Q at least 16 at 25 MHz, self-resonance 105 MHz typical, DC resistance 4.0 Ω maximum, 140 mA (0805CS data sheet) | 23.4 mA peak, 16.5 mA rms into 50 Ω, against 140 mA; 4.8 mW of loss in it. In stock: Coilcraft Direct 3,626; Coilcraft's product page: "in stock, ready to ship today" |
| Coilcraft **0603CS-R10XGRW** (±2 %) | Shunt inductor of the filter | 100 nH, Q at least 34 at 250 MHz (typical 49 at 900 MHz), self-resonance at least 1.4 GHz, DC resistance 0.58 Ω maximum, 400 mA (Coilcraft product page) | Q about 8 at 15 MHz in the model; the shunt tank carries a few mA. In stock: Coilcraft Direct 30,108, Newark 1,900 |
| Murata **GRM1555C1H470JA01D**, **GRM1555C1H102JA01D** | 47 pF series and 1000 pF shunt capacitors of the filter | C0G, ±5 %, 50 V, 0402 | In stock: Newark 108,975 and 280,000 |

The MCA1-24LH+ is in the bill of materials (live check of 12 December 2026, 255 in stock); one per unit now, not two. Its data sheet names the MAC-24LH+ as replacement (same footprint and figures, 7.13 dB at 900 MHz). 

**Masks**, IF port as a soft limiter fitted to the ring's 3-IF product, LO leakage, two SAWs at their guaranteed attenuation, hard-limiting final:

| Channel, MHz | 903 | 909 | 915 | 920 | 921 | 924 | 927 |
|---|---|---|---|---|---|---|---|
| From 960 MHz up, after the final, dBc/MHz (limit −69.2) | −87.9 | −109.3 | −106.8 | −82.9 | −90.0 | −83.4 | −73.6 |
| Outside 902–928 MHz, dB (limit −20) | −28.2 | −32.7 | −41.6 | −33.8 | −32.7 | −27.8 | −28.2 |
| Error vector | 3.4 % | 3.4 % | 3.4 % | 3.4 % | 3.4 % | 3.4 % | 3.4 % |

**Power budget**, design point (+28.0 dBm at the antenna, typical final, board 25 °C); loads and final from `efficiency_budget.py`, buck 90 %:

| Load | Rail | mW on the rail | mW from the cell |
|---|---|---|---|
| TCXO + ADF4106 (incl. charge pump) | 2.8 V | 39.2 | 46.7 |
| VCO + cascode | 2.8 V | 28.0 | 33.3 |
| Bias references, final gate bias | 2.8 V | 8.4 | 10.0 |
| LO stage, +6.3 dBm (44 % as at +13 dBm, start value) | 3.0 V | 9.7 | 10.8 |
| 74LVC1G34, 29.3 mA peak at 15 MHz, switching term with CPD | 3.0 V | 30.6 | 34.0 |
| Driver GRF2013, 25 mA | 3.0 V | 76.0 | 84.4 |
| Charge-pump supply | V_PA | | 9.3 |
| VRM control, protection, pull-ups | cell | | 2.0 |
| **Overhead (everything but the final)** | | | **231** (zero-IF design: 236) |
| Final through the VRM, 3.7 V cell | | | 1004 |

| Cell | From the cell | Current | Battery-to-RF | Zero-IF design |
|---|---|---|---|---|
| 3.0 V | 1254 mW | 418 mA | **50.3 %** | 50.1 % |
| 3.7 V | 1234 mW | 334 mA | **51.1 %** | 50.9 % |
| 4.2 V | 1225 mW | 292 mA | **51.5 %** | 51.3 % |

Outside the efficiency target (SYS-3, as the MCU of the PRDs): STM32U545 with its converter, about 21 mW at 2.8 V (typical, 160 MHz, peripherals off).

**Open**

1. **Measure the switched ring** on the MCA1-24LH+: output and 3-IF product against LO level with the buffer's IF. The design rests on a generic diode model.
2. **Gain budget:** zero margin at the design point. The driver's real gain at 915 MHz on 3.0 V (04-DAT-1) decides it; the LO can go up to +10 dBm for about +1.6 dB more output at about 15 mW more of LO stage (same 44 %).
3. **Q of the two inductors at 15 MHz:** the model scales their data-sheet Q (given at 25 and 250 MHz) with √f; measure or read Coilcraft's Q curves.
4. **LO stage at +6.3 dBm:** bias of Q2c, and the PLL tap re-sized for the lower level (−7 dBm at RFIN).
5. **VCO range** 888 to 942 MHz (§3.5).

## 4. Next

Decide between the digital IF and direct modulation: simulate direct modulation (error vector against the gain mismatch of the two modulation points), and test 78 Mbit/s from the SPI of an STM32U545 board measure the switched ring and read the driver's gain (§3.10), and design the LO match and the PLL tap of §3.9.
