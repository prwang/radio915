"""I/Q modulator passives (PRD 03 section 2): lumped Wilkinson and phase/length conversions."""
import numpy as np
from microstrip import Line

F0, Z0 = 915e6, 50.0
if __name__ == "__main__":
    w = 2 * np.pi * F0
    za = Z0 * np.sqrt(2)
    print(f"Wilkinson arm impedance {za:.1f} ohm; lumped pi equivalent of a quarter-wave arm:")
    print(f"  series L = Z/w = {za/w*1e9:.2f} nH, shunt C = 1/(w Z) = {1/(w*za)*1e12:.2f} pF at each end, isolation R = {2*Z0:.0f} ohm")
    arm = Line(z0=za)
    print(f"Printed alternative: {za:.1f} ohm line, w = {arm.w*1e3:.2f} mm, quarter wave = {arm.lam_g(F0)/4*1e3:.1f} mm")
    l50 = Line(z0=50.0)
    print(f"50 ohm line: 1 degree at 915 MHz = {l50.lam_g(F0)/360*1e3:.2f} mm (LO branch length matching)")
    for err_deg, imb_db in ((1, 0.1), (2, 0.3), (3, 0.5)):
        g = 10 ** (imb_db / 20)
        irr = ((1 - 2 * g * np.cos(np.radians(err_deg)) + g * g) / (1 + 2 * g * np.cos(np.radians(err_deg)) + g * g))
        leak = 10 ** (-30 / 20)
        print(f"  quadrature error {err_deg} deg, gain imbalance {imb_db} dB -> image {np.sqrt(irr)*100:.1f} %; "
              f"with -30 dBc carrier leakage: EVM {np.hypot(np.sqrt(irr), leak)*100:.1f} %")
