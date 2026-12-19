# Bill of materials: parts verified in a live browser

Rule (00 §4.3): a part is named here only if its page, opened in a live browser on 11–19 December 2026 (UTC), showed it **Active and in stock** (for the rows checked on findchips.com: in stock at authorised distributors). Every figure in the "shown" column was read from that page; nothing comes from search snippets or memory. Details, rejected parts and the pages used: `parts_live_check.md`. Stock moves daily: repeat the check before ordering.

| Ref | Part | Function | Page | Shown | Screenshot |
|---|---|---|---|---|---|
| Q5 | EPC EPC2038 | Final (eGaN FET) | DigiKey product page | Active; 79,367 in stock | 01 |
| U8 | Guerrilla RF GRF2013 | Driver gain block | Mouser, In Stock + Active filters | 112,591 in stock | 02 |
| Q1, Q2a–c | Mini-Circuits SAV-541+ (×4) | VCO, cascode, LO stage | DigiKey product page | Active; 7,569 in stock | 03 |
| U9 | TI TPS63070RNMR | V_PA converter for the final (forced PWM) | DigiKey product page | Active; 39,870 in stock | 04 |
| U2 | TI TPS63070RNMR | +3.3 V RF converter (power save); the same part as U9 | DigiKey product page (the U9 check) | Active; 39,870 in stock | 04 |
| R1, R2 (U9 feedback) | Panasonic ERA-2AEB104X, ERA-2AEB1022X | 100 kΩ and 10.2 kΩ, 0.1 % thin film 0402: V_PA = 8.643 V | findchips.com search | ERA-2AEB104X: RS 15,050 and 15,806, TME 2, Bristol 17,335 / 195,622, LCSC 19,545; ERA-2AEB1022X: Newark 14,260, Bristol 19,475, IBS 18,084 | — |
| R1_RF, R2_RF (U2 feedback) | Panasonic ERJ-2RKF3163X, ERJ-2RKF1003X | 316 kΩ and 100 kΩ, 1 % 0402: +3.3 V RF = 3.328 V | findchips.com search | ERJ-2RKF3163X: Newark 41,655 (and 10,000), Avnet 10,000; ERJ-2RKF1003X: Avnet 280,000, Newark 390,610 and 1,470,000 | — |
| U1 | Analog Devices ADF4106BRUZ | PLL | DigiKey product page | Active; **448 in stock, lead time 52 weeks** | 05 |
| FL1 | RFMi SF2098H | SAW, 902–928 MHz | Mouser, In Stock + Active filters | 52,747 in stock | 06 |
| U3, U4, U5 | TI LP5907MFX-2.8/NOPB | 2.8 V regulators, fed from +3.3 V RF | DigiKey product page | Active; 70,914 in stock | 10 |
| U7 | ROHM BD50FA1MG-MTR | 5.0 V regulator for the charge pump | DigiKey product page | Active; 4,696 in stock | 12 |
| D1 | MACOM MAVR-001350-12790T | Varactor | Mouser, In Stock + Active filters | 9,719 in stock | 16 |
| HY1 | TTM (Anaren) XC0900A-03S | 90° hybrid | Mouser, In Stock + Active filters | 6,882 in stock | 17 |
| MX1, MX2 | Mini-Circuits MCA1-24LH+ | Level-10 mixers | Mouser, In Stock + Active filters | **255 in stock** | 18 |
| MX alternate | Mini-Circuits MAC-24LH+ | Same footprint | Mouser product page | 126 in stock | 19 |
| Y1 | ABRACON FT1MHUPM26.0-T1 | 26 MHz TCXO | Mouser, In Stock + Active filters | 1,790 in stock | 20 |
| D2 | Vishay MMSZ5239B-G3-08 | 9.1 V Zener | Mouser, In Stock + Active filters | 9,058 in stock | 21 |
| U6 | ST STM32G431C6T6 | MCU | Mouser, In Stock + Active filters | 10,966 in stock | 23 |
| C4 | Murata GJM1555C1H2R2WB01D | 2.2 pF ±0.05 pF C0G 0402, output network; also the CH alternate for bench tuning (PRD 05 §4.6) | Mouser, In Stock + Active filters | 7,778 in stock | 28 |
| C2 alternate | Murata GJM1555C1H2R4WB01D | 2.4 pF ±0.05 pF C0G 0402, bench tuning (PRD 05 §4.6) | Mouser, In Stock + Active filters | 79,888 in stock | 25 |
| CB | Murata GJM1555C1H470FB01D | 47 pF ±1 % C0G 0402, output network | Mouser, In Stock + Active filters | 85,799 in stock | 29 |
| LF, L2, L3, T1 | printed on layer 1 | Inductors of the output network (PRD 05 §4.3) | — | no part | — |
| L_D | printed on layer 1 | Driver bias feed and shunt arm of the input network (PRD 05 §4.1) | — | no part | — |
| L1 | printed on layer 1 | VCO tank loop (PRD 02 §2) | — | no part | — |

## Not covered: no part number chosen yet
Op-amps (gate-bias buffer, current-sense amplifier, baseband V-to-I), analog switch, sense MOSFET, Wilkinson inductors, and generic resistors, decoupling capacitors and chokes. Each needs a part number and the same live check before layout.

## Open stock checks: values chosen, part not yet checked live
- CH and C3, 2.7 pF C0G 0402 (Murata GJM1555 series), output network; also the C2 alternate for bench tuning.
- C2, 1.5 pF C0G 0402 (Murata GJM1555 series), output network.
- C_BLK 56 pF and C_BYP 68 pF C0G 0402, input network of the final (PRD 05 §4.1).
- The 1.5 µH inductor of both TPS63070 converters, Coilcraft XFL4020-152ME (PRD 06, 06-CHK-4).

## Flags
- ADF4106BRUZ: 448 pieces and a 52-week lead time. MCA1-24LH+: 255 pieces, and its datasheet names MAC-24LH+ as the recommended replacement.
- SAV-541+ (PRD 02 §2.1): bias, flicker noise and model are open.
- "Active" on a Mouser list means the part passed Mouser's Active filter; the maker's own lifecycle page was not opened for any part.
