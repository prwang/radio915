"""IF filter of the digital IF modulator: 74LVC1G34 buffer -> Coilcraft 0805CS-222 + 47 pF in series -> Coilcraft 0603CS-R10 || 1000 pF
across the MCA1-24LH+ IF port (PRD 03 section 2). Parts (owner's values; in stock, 00_system/parts_live_check.md): Coilcraft
0805CS-222XGRC and 0603CS-R10XGRW (+/-2 %), Murata GRM1555C1H470JA01D and GRM1555C1H102JA01D (C0G, +/-5 %, 50 V, 0402); this program
evaluates them and writes results/if_filter.json, read by digital_if_table.py, diode_ring.py and digital_if_chain.py.

Inductors, from the Coilcraft data sheets:
- 0805CS-222: 2200 nH at 25 MHz, Q at least 16 at 25 MHz, self-resonance 105 MHz typical, DC resistance 4.0 ohm maximum, 140 mA.
- 0603CS-R10: 100 nH, Q at least 34 at 250 MHz, self-resonance at least 1400 MHz, DC resistance 0.58 ohm maximum, 400 mA
  (Coilcraft product page 0603CS-R10, read 18 December 2026).
Model of each: loss resistance from the minimum Q at its test frequency, scaled with the square root of frequency (skin effect) and never
below the DC resistance, in series with L; across both, the capacitance that sets the self-resonance. Capacitors C0G, lossless.
Buffer, 74LVC1G34 on the +3.3 V RF rail. Its output resistance is the mean of the high and low side, from the Nexperia data sheet Rev. 7,
Table 7, VCC 3.0 V row (as read for PRD 03): VOH 2.62 V typical, 2.3 V minimum at -24 mA; VOL 0.33 V typical, 0.55 V maximum at 24 mA. The
Nexperia data sheet could not be opened from this machine to read its 3.3 V figures (PRD 03 task 03-DAT-3). TI's data sheet of the same
function (SN74LVC1G34, SCES519O) gives 1.65-5.5 V of supply, output rows at 3 V and 4.5 V only, and a smaller drop per mA at 4.5 V than at
3 V: the 3.0 V row is taken for 3.3 V.
Its 15 MHz fundamental: the stored patterns at amplitude 1.0 held one bit at 78 Mbit/s, 3.3 V x 1/2 x sinc(15/78). No series resistor.
Mixer IF port: 50 ohm here; diode_ring.py drives the real ring.
Reported against the 4 MHz wide second-order Butterworth band-pass at 15 MHz (shape error from 6 to 30 MHz), with both resonances.
"""
import json
import math
import numpy as np

F_IF, BW, K, V_BUF, AMP, I_SPEC, R_LOAD = 15e6, 4e6, 78, 3.3, 1.0, 24e-3, 50.0
V_ROW, VOH_TYP, VOH_MIN, VOL_TYP, VOL_MAX = 3.0, 2.62, 2.3, 0.33, 0.55     # Table 7, the VCC 3.0 V row at 24 mA
R_BUF = ((V_ROW - VOH_TYP) + VOL_TYP) / 2 / I_SPEC
R_BUF_MAX = ((V_ROW - VOH_MIN) + VOL_MAX) / 2 / I_SPEC
E_BUF = AMP * V_BUF / 2 * float(np.sinc(F_IF / 1e6 / K))
#       L        Q min  at       SRF      DCR max  current
LS = (2.2e-6, 16.0, 25e6, 105e6, 4.0, 0.140)     # 0805CS-222
LP = (100e-9, 34.0, 250e6, 1400e6, 0.58, 0.400)  # 0603CS-R10
CS, CP = 47e-12, 1000e-12


def coil(f, part):
    l, q, fq, srf, dcr, _ = part
    r = np.maximum(dcr, 2 * math.pi * fq * l / q * np.sqrt(f / fq))
    z = r + 2j * math.pi * f * l
    return z / (1 + 2j * math.pi * f / ((2 * math.pi * srf) ** 2 * l) * z)


def arms(f, r_buf=R_BUF):
    """Series arm from the buffer's source (buffer included) and the shunt arm without the load; f in Hz."""
    zs = r_buf + coil(f, LS) + 1 / (2j * math.pi * f * CS)
    zl = coil(f, LP)
    return zs, zl / (1 + 2j * math.pi * f * CP * zl)


def transfer(f, r_buf=R_BUF):
    """Voltage at the 50 ohm mixer port per volt of buffer fundamental, and the buffer's current per volt."""
    zs, zp = arms(f, r_buf)
    zpl = zp * R_LOAD / (zp + R_LOAD)
    return zpl / (zs + zpl), 1 / (zs + zpl)


def lc(f_mhz):
    """Voltage transfer for the chain model, f in MHz of either sign. The series capacitor blocks DC, where the model has no value:
    the 1 MHz value stands in for 0 Hz."""
    return transfer(np.where(f_mhz == 0, 1.0, np.abs(f_mhz)) * 1e6)[0]


if __name__ == "__main__":
    f0 = np.array([F_IF])
    for name, part in (("0805CS-222", LS), ("0603CS-R10", LP)):
        z = coil(f0, part)[0]
        print(f"{name}: at 15 MHz {z.imag/(2*math.pi*F_IF)*1e9:.0f} nH effective, {z.real:.2f} ohm, Q {z.imag/z.real:.1f}")
    print(f"resonances: series arm {1/(2*math.pi*math.sqrt(LS[0]*CS))/1e6:.2f} MHz, shunt arm {1/(2*math.pi*math.sqrt(LP[0]*CP))/1e6:.2f} MHz "
          f"(IF {F_IF/1e6:.0f} MHz); 74LVC1G34 {R_BUF:.1f} ohm typical, {R_BUF_MAX:.1f} ohm at the data-sheet limits; fundamental {E_BUF:.3f} V")
    fr = np.linspace(6e6, 30e6, 97)
    x = (fr / F_IF - F_IF / fr) * F_IF / BW
    h, _ = transfer(fr)
    h0, i0 = transfer(f0)
    g = 20 * np.log10(np.abs(h) / abs(h0[0]))
    fine = np.linspace(5e6, 40e6, 3501)
    hf = 20 * np.log10(np.abs(transfer(fine)[0]))
    band = fine[hf > hf.max() - 3]
    print(f"CS 47 pF, LP 100 nH, CP 1000 pF: shape error {np.sqrt(np.mean((g + 10*np.log10(1 + x**4))**2)):.2f} dB rms against the Butterworth; "
          f"peak at {fine[np.argmax(hf)]/1e6:.1f} MHz, {hf.max() - 20*np.log10(abs(h0[0])):.2f} dB above 15 MHz; -3 dB {band[0]/1e6:.1f} to "
          f"{band[-1]/1e6:.1f} MHz; at the mixer {E_BUF*abs(h0[0]):.3f} V peak ({20*np.log10(abs(h0[0])):.2f} dB)")
    i_b = E_BUF * abs(i0[0])
    print(f"buffer into 50 ohm: {i_b*1e3:.1f} mA peak at its typical output resistance, "
          f"{E_BUF*abs(transfer(f0, R_BUF_MAX)[1][0])*1e3:.1f} mA at its data-sheet limits (specified at 24 mA, limit +/-50 mA)")
    r_ls = coil(f0, LS)[0].real
    print(f"0805CS-222 current {i_b*1e3:.1f} mA peak, {i_b/math.sqrt(2)*1e3:.1f} mA rms (rated 140 mA); loss in it {i_b**2/2*r_ls*1e3:.2f} mW")
    json.dump(dict(V_BUF=V_BUF, CS=CS, LP=LP[0], CP=CP, LS=LS[0], R_BUF=R_BUF, R_BUF_MAX=R_BUF_MAX, E_BUF=E_BUF, I_BUF=i_b, F_IF=F_IF, R_LOAD=R_LOAD),
              open("results/if_filter.json", "w"), indent=1)
