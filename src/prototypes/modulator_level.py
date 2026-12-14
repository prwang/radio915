"""Output level of the I/Q modulator with the selected mixer (PRD 03 section 2, PRD 00 level plan).

Mixer: Mini-Circuits MCA1-24LH+, datasheet values read 12 December 2026:
conversion loss 7.26 dB at RF 901 MHz (typical-performance table; 6.5 dB typical, 8.9 dB maximum over the band),
1 dB compression at +5 dBm of input, IF port DC to 700 MHz.

Model. Conversion loss L is defined for a CW IF tone: each RF sideband carries P_IF / L.
With a baseband current i(t) on the IF port the mixer output is a * i(t) * cos(wt), and the definition gives
a^2 = 4 R^2 / L. For half-sine O-QPSK pulses of peak I_pk, <i^2> = I_pk^2 / 2, so each mixer delivers
P_each = R I_pk^2 / L = 2 P_cw / L, with P_cw = I_pk^2 R / 2.
The Wilkinson combiner adds the two quadrature outputs: P_out = P_each (half of the total goes to its resistor),
less its dissipative loss.
"""
import math, json, os
R = 50.0
CL_DB = {"901 MHz, typical table": 7.26, "band typical": 6.5, "band maximum": 8.9}
P1DB_IN_DBM = 5.0
COMBINER_LOSS_DB = 0.3          # dissipative loss of the lumped Wilkinson, from iq_combiner.py (assumed Q)
SAW_LOSS_DB = 2.0               # RFMi SF2098H typical insertion loss (Mouser listing; confirm in its datasheet)
P_DRIVER_OUT_DBM = 14.1         # final_stage_drive.py, design point
dbm = lambda w: 10 * math.log10(w * 1e3)
i_p1db = math.sqrt(2 * 10 ** (P1DB_IN_DBM / 10) * 1e-3 / R)
rows = []
print(f"IF current at the mixer's 1 dB compression point (+{P1DB_IN_DBM:.0f} dBm CW): {i_p1db*1e3:.1f} mA peak")
print(" I_pk    below P1dB   conversion loss        modulator out   after SAW   driver gain needed for +14.1 dBm")
for i_pk in (7.5e-3, 9.0e-3, 10.0e-3):
    for name, cl in CL_DB.items():
        p_out = dbm(i_pk ** 2 * R / 2) + 3.01 - cl - COMBINER_LOSS_DB
        p_saw = p_out - SAW_LOSS_DB
        g = P_DRIVER_OUT_DBM - p_saw
        rows.append(dict(i_pk_ma=i_pk * 1e3, case=name, cl_db=cl, p_out_dbm=round(p_out, 2), p_after_saw_dbm=round(p_saw, 2), driver_gain_db=round(g, 2)))
        print(f" {i_pk*1e3:4.1f} mA  {20*math.log10(i_p1db/i_pk):5.1f} dB   {cl:4.2f} dB ({name:22s})  {p_out:6.2f} dBm   {p_saw:6.2f} dBm   {g:5.1f} dB")
os.makedirs("results", exist_ok=True)
json.dump(rows, open("results/modulator_level.json", "w"), indent=1)
