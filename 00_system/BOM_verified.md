# Bill of materials: parts verified in a live browser

Rule (00 §4.3): a part is named here only if its page, opened in a live browser on 11–14 December 2026 (UTC), showed it **Active and in stock**. Every figure in the "shown" column was read from that page; nothing comes from search snippets or memory. Details, rejected parts and the pages used: `parts_live_check.md`. Stock moves daily: repeat the check before ordering.

| Ref | Part | Function | Page | Shown | Screenshot |
|---|---|---|---|---|---|
| Q5 | EPC EPC2038 | Final (eGaN FET) | DigiKey product page | Active; 79,367 in stock | 01 |
| U8 | Guerrilla RF GRF2013 | Driver gain block | Mouser, In Stock + Active filters | 112,591 in stock | 02 |
| Q1, Q2a–c | Mini-Circuits SAV-541+ (×4) | VCO, cascode, LO stage | DigiKey product page | Active; 7,569 in stock | 03 |
| U9 | TI TPS63070RNMR | VRM for the final | DigiKey product page | Active; 39,870 in stock | 04 |
| U1 | Analog Devices ADF4106BRUZ | PLL | DigiKey product page | Active; **448 in stock, lead time 52 weeks** | 05 |
| FL1 | RFMi SF2098H | SAW, 902–928 MHz | Mouser, In Stock + Active filters | 52,747 in stock | 06 |
| U3, U4, U5 | TI LP5907MFX-2.8/NOPB | 2.8 V regulators | DigiKey product page | Active; 70,914 in stock | 10 |
| U7 | ROHM BD50FA1MG-MTR | 5.0 V regulator for the charge pump | DigiKey product page | Active; 4,696 in stock | 12 |
| U2 | TI TPS62842DGRR | 3.0 V buck | Mouser, In Stock + Active filters | 5,189 in stock | 13 |
| D1 | MACOM MAVR-001350-12790T | Varactor | Mouser, In Stock + Active filters | 9,719 in stock | 16 |
| HY1 | TTM (Anaren) XC0900A-03S | 90° hybrid | Mouser, In Stock + Active filters | 6,882 in stock | 17 |
| MX1, MX2 | Mini-Circuits MCA1-24LH+ | Level-10 mixers | Mouser, In Stock + Active filters | **255 in stock** | 18 |
| MX alternate | Mini-Circuits MAC-24LH+ | Same footprint | Mouser product page | 126 in stock | 19 |
| Y1 | ABRACON FT1MHUPM26.0-T1 | 26 MHz TCXO | Mouser, In Stock + Active filters | 1,790 in stock | 20 |
| D2 | Vishay MMSZ5239B-G3-08 | 9.1 V Zener | Mouser, In Stock + Active filters | 9,058 in stock | 21 |
| C2, C4 | Murata GJM1555C1H2R4WB01D | 2.4 pF ±0.05 pF C0G 0402, output network | Mouser, In Stock + Active filters | 79,888 in stock | 25 |
| C3 alternate | Murata GJM1555C1H2R2WB01D | 2.2 pF ±0.05 pF C0G 0402, bench tuning (PRD 05 §4.6) | Mouser, In Stock + Active filters | 7,778 in stock | 28 |
| CH | Murata GJM1555C1H3R9BB01D | 3.9 pF ±0.1 pF C0G 0402, output network | Mouser, In Stock + Active filters | 12,170 in stock | 30 |
| C3 | Murata GJM1555C1H1R2WB01D | 1.2 pF ±0.05 pF C0G 0402, output network | Mouser, In Stock + Active filters | 86,519 in stock | 31 |
| CB | Murata GJM1555C1H470FB01D | 47 pF ±1 % C0G 0402, output network | Mouser, In Stock + Active filters | 85,799 in stock | 29 |
| LF, L2, L3, T1 | printed on layer 1 | Inductors of the output network (PRD 05 §4.3) | — | no part | — |
| L1 | printed on layer 1 | VCO tank loop (PRD 02 §2) | — | no part | — |

## Not covered: no part number chosen yet
U6, the STM32N657 MCU chosen by the owner (package and ordering code open), with its serial NOR flash, the dual I/Q DAC and the trim DAC (task 07-DAT-1). Op-amps (gate-bias buffer, current-sense amplifier, baseband V-to-I), analog switch, sense MOSFET, Wilkinson inductors, and generic resistors, decoupling capacitors and chokes. Each needs a part number and the same live check before layout.

## Flags
- ADF4106BRUZ: 448 pieces and a 52-week lead time. MCA1-24LH+: 255 pieces, and its datasheet names MAC-24LH+ as the recommended replacement.
- SAV-541+ (PRD 02 §2.1): bias, flicker noise and model are open.
- "Active" on a Mouser list means the part passed Mouser's Active filter; the maker's own lifecycle page was not opened for any part.
