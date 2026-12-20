"""Operating point of the class F final with one EPC2038 (100 V eGaN FET die, 0.9 x 0.9 mm).

Design basis: open datasheet data only (EPC2038 datasheet, rev. July 2023). No S-parameters and no
nonlinear model are used: the passives follow from the load line, the output capacitance and a
bound on the die and bump parasitics taken from the 0.9 mm footprint.
  * Class F with 3rd-harmonic peaking (Raab): V1 = (2/sqrt(3)) (V_PA - Vk); half-sine current,
    I1 = (pi/2) I_dc, I_pk = pi I_dc; knee Vk = RDS(on) x I_pk.
  * The load is sized for +28.0 dBm at V_PA_SIZING (the lowest VRM voltage, rounded down to 10 mV) with
    the MAXIMUM RDS(on), so the specification holds for every part; a typical part gives more.
  * VRM: TI TPS63070 in power save (PS/SYNC high), set-point 0.8 V x (1 + 100k / 10.2k) = 8.643 V with 0.1 % thin-film
    resistors (Vishay TNPW0603); window from the feedback accuracy in power save (-1 / +3 %, SLVSC58B, V_IN >= 3 V) and the
    divider tolerance. Its output range ends at 9 V.
Datasheet: RDS(on) 2.1 ohm typ / 3.3 max (VGS 5 V, 0.05 A, 25 degC); ID 0.5 A continuous and pulsed;
VDS 100 V; VGS 6 V max; VGS(th) 1.7 V typ; COSS 1.6 pF at 50 V, COSS(TR) 2.7 pF (0-50 V);
CISS 7-8.4 pF; RG 4.8 ohm; RthJA 100 K/W, RthJB 91 K/W.
"""
import json
import os
import numpy as np

P_ANT_MIN, LOSS_DB = 0.631, 0.25        # +28.0 dBm at the antenna; output network + pads
P_C = P_ANT_MIN * 10 ** (LOSS_DB / 10)
V_FB, FB_TOL_LO, FB_TOL_HI = 0.8, 0.01, 0.03   # TPS63070 feedback reference and its accuracy in power save (SLVSC58B: -1 / +3 %, PS/SYNC high, V_IN >= 3 V)
R1, R2, R_TOL = 100e3, 10.2e3, 0.001      # feedback divider, 0.1 % thin film in 0603 (Vishay TNPW0603100KBEEA, TNPW060310K2BEEA)
V_PA_NOM = V_FB * (1 + R1 / R2)
RON_TYP, RON_MAX, ID_MAX, VDS_MAX, V_VRM_MAX = 2.1, 3.3, 0.5, 100.0, 9.0
# Output capacitance for a drain swing of 0.7 ... 16 V, bounded from datasheet numbers alone:
#   COSS falls with voltage, so the charge-equivalent value over 0-16 V is at least the 0-50 V value (2.7 pF),
#   and at most (QOSS - 1.6 pF x 34 V) / 16 V, because COSS stays >= 1.6 pF (its 50 V value) above 16 V.
Q_OSS, C_OSS_50, C_TR_50, V_SWING = 134e-12, 1.6e-12, 2.7e-12, 16.0
C_OUT_LO, C_OUT_HI = C_TR_50, (Q_OSS - C_OSS_50 * (50.0 - V_SWING)) / V_SWING
C_OUT = 0.5 * (C_OUT_LO + C_OUT_HI)     # design value; the network program carries the whole range
L_DIE = 0.15e-9                         # die metal + bumps (drain-source loop): mid value of the footprint bound 0 ... 0.3 nH
L_BOARD = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data/stage05_field_calibration.json")))["drain_nh"] * 1e-9      # board: drain bump to the node of CH, LF and T1 with its ground return, from the 3D field solution (src/em/stage05/ngsolve/calibrate.py)
L_PKG = L_DIE + L_BOARD                 # series inductance between the intrinsic drain and the junction of CH, LF and T1
GAMMA_V = 2 / np.sqrt(3)


DIV_TOL = 2 * R_TOL * (1 - V_FB / V_PA_NOM)            # relative error of V_PA from the two resistors at their opposite tolerance ends
V_PA_MIN, V_PA_MAX = V_PA_NOM * (1 - FB_TOL_LO - DIV_TOL), V_PA_NOM * (1 + FB_TOL_HI + DIV_TOL)
V_PA_SIZING = np.floor(V_PA_MIN * 100) / 100             # the load is sized at the lowest V_PA, rounded down to 10 mV


def size_load(v_pa, ron, p_c=P_C):
    """Load at the die for power p_c, with the knee set by ron and the peak current."""
    vk = 0.5
    for _ in range(100):
        v1 = GAMMA_V * (v_pa - vk)
        r_l = v1 ** 2 / (2 * p_c)
        vk = 0.5 * vk + 0.5 * ron * np.pi * (v1 / r_l) / (np.pi / 2)
    return r_l


def point(v_pa, ron, r_l):
    """Saturated operation into a fixed load."""
    vk = 0.5
    for _ in range(100):
        v1 = GAMMA_V * (v_pa - vk)
        i_dc = (v1 / r_l) / (np.pi / 2)
        vk = 0.5 * vk + 0.5 * ron * np.pi * i_dc
    p = v1 ** 2 / (2 * r_l)
    return dict(p_c=p, i_dc=i_dc, i_pk=np.pi * i_dc, vk=vk, eta=p / (v_pa * i_dc), vds_pk=2 * v_pa - vk)


R_L = size_load(V_PA_SIZING, RON_MAX)
VK = point(V_PA_NOM, RON_TYP, R_L)["vk"]

if __name__ == "__main__":
    print(f"EPC2038 class F final. Load sized at V_PA = {V_PA_SIZING} V with RDS(on) max {RON_MAX} ohm: R_L = {R_L:.1f} ohm")
    print(f"VRM (power save): R1 = {R1/1e3:.0f} k, R2 = {R2/1e3:.1f} k ({R_TOL*100:.1f} %) -> {V_PA_NOM:.3f} V; window -{(FB_TOL_LO+DIV_TOL)*100:.2f} / "
          f"+{(FB_TOL_HI+DIV_TOL)*100:.2f} % (reference -{FB_TOL_LO*100:.0f} / +{FB_TOL_HI*100:.0f} %, divider {DIV_TOL*100:.2f} %): {V_PA_MIN:.3f} ... "
          f"{V_PA_MAX:.3f} V, {(V_VRM_MAX-V_PA_MAX)*1e3:.0f} mV below the {V_VRM_MAX} V end of the TPS63070's output range")
    print("  V_PA   RDS(on)   P_ant[dBm]  I_dc[mA]  I_pk[mA]  knee[V]  Vds_pk[V]  ideal drain eff[%]")
    for v in (V_PA_SIZING, V_PA_MIN, V_PA_NOM, V_PA_MAX):
        for ron, tag in ((RON_MAX, "max"), (RON_TYP, "typ")):
            q = point(v, ron, R_L)
            print(f"  {v:4.2f}   {ron:3.1f} {tag}   {10*np.log10(q['p_c']*1e3)-LOSS_DB:6.2f}      {q['i_dc']*1e3:4.0f}      {q['i_pk']*1e3:4.0f}     "
                  f"{q['vk']:4.2f}     {q['vds_pk']:5.2f}        {q['eta']*100:5.1f}")
    q = point(V_PA_MAX, RON_TYP, R_L)
    print(f"Limits: peak current {q['i_pk']*1e3:.0f} mA of {ID_MAX*1e3:.0f} mA ({q['i_pk']/ID_MAX*100:.0f} %); peak VDS {q['vds_pk']:.1f} V of {VDS_MAX:.0f} V")
    for eta in (0.70, 0.75, 0.80):
        pd = point(V_PA_NOM, RON_TYP, R_L)["p_c"] * (1 / eta - 1)
        print(f"Dissipation at {eta*100:.0f} % drain efficiency: {pd*1e3:.0f} mW -> junction rise {pd*100:.0f} K at RthJA 100 K/W")
    print("\nDie and bump inductance bounded from the 0.9 x 0.9 mm footprint (bumps at 0.45 mm pitch, pads 0.23 mm; bump stack 0.2 mm assumed):")
    w0 = 2 * np.pi * 915e6
    l_bump = 0.4 * 0.2 * np.log(0.45 / 0.115)                        # drain and source bumps as a two-wire line, nH with mm
    l_die = 0.2 * 0.45 * (np.log(2 * 0.45 / 0.3) + 0.5)              # at most half the die of lateral path in metal >= 0.3 mm wide
    print(f"  bump pair (drain next to source): {l_bump:.2f} nH; lateral path on the die: at most {l_die:.2f} nH; sum at most {l_bump + l_die:.2f} nH")
    print(f"  carried as {L_DIE*1e9:.2f} nH, range 0 ... 0.3 nH: +/-j{w0*0.15e-9:.1f} ohm at f0, +/-j{3*w0*0.15e-9:.1f} ohm at 3f against R_L = {R_L:.0f} ohm")
    c_pad = 8.854e-12 * 2.65 * np.pi * (0.115e-3) ** 2 / 0.762e-3
    print(f"  bump pad to ground through the board: {c_pad*1e15:.1f} fF (negligible)")
    print(f"  board between the drain bump and the junction of CH, LF and T1: {L_BOARD*1e9:.2f} nH (3D field solution)")
    print(f"  series inductance in the network program: L_PKG = {L_PKG*1e9:.2f} nH, range {(L_PKG-L_DIE)*1e9:.2f} ... {(L_PKG+0.3e-9-L_DIE)*1e9:.2f} nH")
    print(f"Output capacitance for a 0 ... {V_SWING:.0f} V swing, bounded from QOSS = {Q_OSS*1e12:.0f} pC, COSS(50 V) = {C_OSS_50*1e12:.1f} pF, "
          f"COSS(TR) = {C_TR_50*1e12:.1f} pF:")
    print(f"  {C_OUT_LO*1e12:.2f} ... {C_OUT_HI*1e12:.2f} pF; design value {C_OUT*1e12:.2f} pF +/-{(C_OUT_HI-C_OUT)/C_OUT*100:.0f} %; "
          f"reactance {1/(w0*C_OUT):.1f} ohm at f0, {1/(3*w0*C_OUT):.1f} ohm at 3f; R_L w0 C_OUT = {R_L*w0*C_OUT:.2f}")
    print("  The network program carries both ranges.")
