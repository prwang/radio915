# Bill of materials: parts verified in a live browser

Rule (00 §4.3): a part is named here only if its page, opened in a live browser on 11–19 December 2026 (UTC), showed it **in stock**, and Active where the page shows a status (`src/CLAUDE.md` rule 11). Every figure in the "shown" column was read from that page; nothing comes from search snippets or memory. Screenshots: numbers 01–31 as in the log; the others are file names in `~/Desktop/stock_checks_2026-12-18/` and `~/Desktop/stock_checks_2026-12-19/`. Details, rejected parts and the pages used: `parts_live_check.md`. Stock moves daily: repeat the check before ordering.

| Ref | Part | Function | Page | Shown | Screenshot |
|---|---|---|---|---|---|
| Q5 | EPC EPC2038 | Final (eGaN FET) | DigiKey product page | Active; 79,367 in stock | 01 |
| U8 | Guerrilla RF GRF2013 | Driver gain block | Mouser, In Stock + Active filters | 112,591 in stock | 02 |
| Q1, Q2a–c | Mini-Circuits SAV-541+ (×4) | VCO, cascode, LO stage | DigiKey product page | Active; 7,569 in stock | 03 |
| U9 | TI TPS63070RNMR | V_PA converter for the final (power save, PS/SYNC tied high) | DigiKey product page | Active; 39,870 in stock | 04 |
| U2 | TI TPS63070RNMR | +3.3 V RF converter (power save); the same part as U9 | DigiKey product page (the U9 check) | Active; 39,870 in stock | 04 |
| R1, R2 (U9 feedback) | Vishay TNPW0603100KBEEA, TNPW060310K2BEEA | 100 kΩ and 10.2 kΩ, 0.1 % thin film 0603: V_PA = 8.643 V | Newark, TME (stock check of 19 December 2026, `parts_live_check.md`) | TNPW0603100KBEEA: Newark 27,121, TME 170,000; TNPW060310K2BEEA: Newark 2,561 and 6,454 (screenshots `findchips_TNPW0603100KBEEA.png`, `findchips_TNPW060310K2BEEA.png`) | — |
| R1_RF, R2_RF (U2 feedback) | Panasonic ERJ-2RKF3163X, ERJ-2RKF1003X | 316 kΩ and 100 kΩ, 1 % 0402: +3.3 V RF = 3.328 V | findchips.com search | ERJ-2RKF3163X: Newark 41,655 (and 10,000), Avnet 10,000; ERJ-2RKF1003X: Avnet 280,000, Newark 390,610 and 1,470,000 | — |
| U1 | Analog Devices ADF4106BRUZ | PLL | DigiKey product page | Active; **448 in stock, lead time 52 weeks** | 05 |
| FL1, FL2 | RFMi SF2098H (×2) | Two SAWs in series, 902–928 MHz | Mouser, In Stock + Active filters | 52,747 in stock | 06 |
| U3, U4, U5 | TI LP5907MFX-2.8/NOPB | 2.8 V regulators, fed from +3.3 V RF | DigiKey product page | Active; 70,914 in stock | 10 |
| U7 | ROHM BD50FA1MG-MTR | 5.0 V regulator for the charge pump | DigiKey product page | Active; 4,696 in stock | 12 |
| D1 | MACOM MAVR-001350-12790T | Varactor | Mouser, In Stock + Active filters | 9,719 in stock | 16 |
| MX1 | Mini-Circuits MCA1-24LH+ | Level-10 diode mixer, switched by the IF | Mouser, In Stock + Active filters | **255 in stock** | 18 |
| MX alternate | Mini-Circuits MAC-24LH+ | Same footprint | Mouser product page | 126 in stock | 19 |
| Y1 | ABRACON FT1MHUPM26.0-T1 | 26 MHz TCXO | Mouser, In Stock + Active filters | 1,790 in stock | 20 |
| D2 | Vishay MMSZ5239B-G3-08 | 9.1 V Zener | Mouser, In Stock + Active filters | 9,058 in stock | 21 |
| U6 | ST STM32U545CET6Q | MCU: stream, PLL control, sequencing, bias and drive calibration | findchips.com (headless) | Newark 64, Avnet 36 (lead time 30 weeks); **lifecycle not shown** | `findchips_STM32U545CET6Q.png` |
| U10 | Nexperia 74LVC1G34GW,125 | IF buffer, on +3.3 V RF | findchips.com (headless) | Active (Rochester listing); TME 1,529, Rochester 111,000 | `74LVC1G34GW125_findchips.png` |
| L10 | Coilcraft 0805CS-222XGRC | 2.2 µH ±2 %, series inductor of the IF filter | findchips.com (headless); coilcraft.com (headed) | Coilcraft Direct 3,626; "in stock, ready to ship today" | `0805CS-222X_findchips.png`, `0805CS-222_coilcraft.png` |
| L11 | Coilcraft 0603CS-R10XGRW | 100 nH ±2 %, shunt inductor of the IF filter | findchips.com (headless); coilcraft.com (headed) | Coilcraft Direct 30,108; Newark 1,900 | `0603CS-R10X_findchips.png`, `0603CS-R10_coilcraft.png` |
| C10 | Murata GRM1555C1H470JA01D | 47 pF ±5 % C0G 0402, series capacitor of the IF filter | findchips.com (headless) | Newark 108,975 | `GRM1555C1H470JA01D_findchips.png` |
| C11 | Murata GRM1555C1H102JA01D | 1000 pF ±5 % C0G 0402, shunt capacitor of the IF filter | findchips.com (headless) | Newark 280,000 | `GRM1555C1H102JA01D_findchips.png` |
| C4 | Murata GJM1555C1H2R2WB01D | 2.2 pF ±0.05 pF C0G 0402, output network; also the CH alternate for bench tuning (PRD 05 §4.6) | Mouser, In Stock + Active filters | 7,778 in stock | 28 |
| C2 alternate | Murata GJM1555C1H2R4WB01D | 2.4 pF ±0.05 pF C0G 0402, bench tuning (PRD 05 §4.6) | Mouser, In Stock + Active filters | 79,888 in stock | 25 |
| CB | Murata GJM1555C1H470FB01D | 47 pF ±1 % C0G 0402, output network | Mouser, In Stock + Active filters | 85,799 in stock | 29 |
| C3 (stage 02) | Murata GJM1555C1H3R0WB01D | 3.0 pF ±0.05 pF C0G 0402, VCO tank: couples the varactor | findchips.com (headless) | Newark 13,742; Avnet 10,000; **lifecycle not shown** | `findchips_GJM1555C1H3R0WB01D.png` |
| C4 (stage 02) | Murata GJM1555C1HR20WB01D | 0.2 pF ±0.05 pF C0G 0402, VCO tank trim (nominal) | findchips.com (headless) | Newark 40,000 and 19,476; Avnet 300,000; **lifecycle not shown** | `findchips_GJM1555C1HR20WB01D.png` |
| J1 | Hirose U.FL-R-SMT-1(10) | Antenna connector (U.FL), board edge after the PA block | findchips.com (headless) | Newark 12,500 and 117,462; Sager 37,500; **lifecycle not shown** | `findchips_U.FL-R-SMT-1_10_.png` |
| R105, RJ7, RJ12 | Yageo RC0603JR-070RL (×3) | 0 ohm 0603: R105 in REF_MCU (its pad gap carries +2V8_SYN); RJ7 PLL_CLK over REF_MCU; RJ12 U14's Kelvin line over V_PA | findchips.com (headless) | Avnet 990,000; **lifecycle not shown** | `findchips_RC0603JR-070RL.png` |
| RJ1, RJ2, RJ3, RJ4, RJ8, RJ9, RJ10, RJ11, RJ14 | Yageo RC1206JR-070RL (×9) | 0 ohm 1206 jumpers of the front-end layout (`src/pcb/README.md`, "Zero-ohm jumpers"): RJ1 +3.3 V over VRM_PG/VRM_EN; RJ2 +3.3 V into the VCO can; RJ3 VG_FINAL over SAW_OUT; RJ4 and RJ11 +3.3 V over IDQ_SENSE/VPA_SENSE; RJ8 VCELL_SENSE over VRM_PG/VRM_EN/+3V3_RF; RJ9 STREAM over VG_TRIM/DRV_TRIM/VPA_SENSE; RJ10 +5.0 V VP; RJ14 +3.3 V over the five MCU bottom-pin lines | findchips.com (headless), 19 Dec 19:51 UTC | Newark 122,115; Avnet 90,000; TME 66,285; **lifecycle not shown** | `findchips_RC1206JR-070RL.png` |
| LF, L2, L3, T1 | printed on layer 1 | Inductors of the output network (PRD 05 §4.3) | — | no part | — |
| L_D | printed on layer 1 | Driver bias feed and shunt arm of the input network (PRD 05 §4.1) | — | no part | — |
| L1 | printed on layer 1 | VCO tank loop (PRD 02 §2) | — | no part | — |

## Not covered: no part number chosen yet
Op-amps (gate-bias buffer, current-sense amplifier), sense MOSFET, the inductor and capacitors of the STM32U545's step-down converter, the PLL tap resistor, the VCO feedback divider C1/C2 (PRD 02 §2), the loop-filter parts (PRD 01 §2), and generic resistors, decoupling capacitors and chokes. Each needs a part number and the same live check before layout.

## Open stock checks: values chosen, part not yet checked live
- CH and C3, 2.7 pF C0G 0402 (Murata GJM1555 series), output network; also the C2 alternate for bench tuning.
- C2, 1.5 pF C0G 0402 (Murata GJM1555 series), output network.
- C_BLK 56 pF and C_BYP 68 pF C0G 0402, input network of the final (PRD 05 §4.1).
- The 1.5 µH inductor of both TPS63070 converters, Coilcraft XFL4020-152ME (PRD 06, 06-CHK-4).

## Flags
- R601, R602: the owner's Panasonic ERA-2AEB104X / ERA-2AEB1022X (0402) are not in authorised stock (2 and 0 pieces on findchips, 19 Dec); the same values in Vishay TNPW 0603 0.1 % are used (same ratio, V_PA 8.643 V; R603 620 kohm unchanged).
- ADF4106BRUZ: 448 pieces and a 52-week lead time. MCA1-24LH+: 255 pieces, and its datasheet names MAC-24LH+ as the recommended replacement.
- STM32U545CET6Q: 64 at Newark and 36 at Avnet with a 30-week lead time (authorised); 4,500 only at an independent distributor, listed under another maker's name. Lifecycle status not shown; DigiKey, Mouser and st.com could not be opened from this machine.
- SAV-541+ (PRD 02 §2.1): bias, flicker noise and model are open.
- "Active" on a Mouser list means the part passed Mouser's Active filter; the maker's own lifecycle page was not opened for any part. For the parts checked on findchips.com the status is what the listing showed, often none.
