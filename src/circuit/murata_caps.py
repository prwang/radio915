"""Murata's measured data of the stage 05 capacitors, reduced to impedance against frequency.

Source: Murata GJM S-parameter library v79 (gjm-s-v79, series mode, 25 C, 0 V bias, 0.1 to 20 GHz), murata.com > Design support > S-parameters.
Measurement conditions: ds.murata.com/simsurfing_data/pdf/en-us/mlcc/sim_mlcc_measuringcond_e.pdf (September 2022). TRL calibration in
2-port shunt mode, reference plane at the end face of the land pattern (stated on Murata's Japanese page), then land pattern
and via holes removed: the data is meant to be the part alone. 0402 lands: 0.45 x 0.60 mm, 0.50 mm apart. Fixture: up to 8.5 GHz microstrip
on 0.10 mm glass epoxy, up to 20 GHz coplanar on 0.16 mm fluorine resin.

The S-parameter files belong to Murata and are not committed. Run: python3 murata_caps.py <folder with the unpacked s2p files>
Writes ../prototypes/data/murata_gjm1555.json
"""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
PARTS = {1.2: "GJM1555C1H1R2WB01", 1.5: "GJM1555C1H1R5WB01", 1.8: "GJM1555C1H1R8WB01", 2.2: "GJM1555C1H2R2WB01", 2.4: "GJM1555C1H2R4WB01", 2.7: "GJM1555C1H2R7WB01",
         3.0: "GJM1555C1H3R0WB01", 3.3: "GJM1555C1H3R3WB01", 3.9: "GJM1555C1H3R9BB01", 4.3: "GJM1555C1H4R3WB01", 4.7: "GJM1555C1H4R7WB01", 5.1: "GJM1555C1H5R1WB01", 47.0: "GJM1555C1H470FB01"}
out = {}
print("part                 C pF   inductance nH (915 / 1830 / 2745 MHz)   ESR ohm (915 / 1830 / 2745 MHz)   self-resonance GHz")
for c, p in PARTS.items():
    d = np.loadtxt(os.path.join(sys.argv[1], p + ".s2p"), comments=("!", "#"))
    f, s21 = d[:, 0], d[:, 3] + 1j * d[:, 4]
    z = 100 * (1 / s21 - 1)                                             # series element between two 50 ohm ports
    w = 2 * math.pi * f
    c0 = np.median(-1 / (w[:6] * (z.imag[:6] - w[:6] * 0.3e-9)))        # capacitance from the lowest points
    ind = (z.imag + 1 / (w * c0)) / w
    at = lambda q: [float(np.interp(k * 915e6, f, q)) for k in (1, 2, 3)]
    srf = f[np.flatnonzero(z.imag >= 0)[0]] / 1e9
    l, r = at(ind * 1e9), at(z.real)
    print(f"{p}  {c0*1e12:6.3f}   {l[0]:.3f} / {l[1]:.3f} / {l[2]:.3f}                      {r[0]:.3f} / {r[1]:.3f} / {r[2]:.3f}                {srf:.2f}")
    k = f <= 10.1e9
    out[f"{c:g}"] = dict(part=p, c_pf=c0 * 1e12, l_nh=l, esr_ohm=r, srf_ghz=float(srf), f_hz=f[k].tolist(), r_ohm=z.real[k].round(5).tolist(), x_ohm=z.imag[k].round(5).tolist())
json.dump(dict(source="Murata gjm-s-v79, series mode, 25 C, 0 V", parts=out), open(os.path.join(HERE, "../prototypes/data/murata_gjm1555.json"), "w"), indent=0)
