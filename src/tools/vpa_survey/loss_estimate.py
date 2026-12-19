"""Backlog item 24 (V_PA converter survey): loss estimate of the two best candidates at V_PA = 8.643 V, 100 mA, forced PWM / PWM.

Not a design program: no design value is read from it. Each estimate is anchored on a point that the maker's own curve gives (model check), and
moved from there only by the terms that the datasheet lets us compute (conduction in the FETs and the inductor's DCR, with the ripple) and by the
frequency-dependent remainder. What the datasheet does not give (gate charge, transition times, core loss, switching supply current) is that remainder:
  * LTC3122: its frequency dependence is read from its own Figure G19 (efficiency against f_OSC at 100 mA, front-page circuit, 12 V out).
  * TPS61379-Q1: no frequency curve; the remainder at 2.2 MHz is scaled in proportion to f, which is an optimistic bound (a part of it does not scale).
"""
import math

V_OUT, I_OUT = 8.643, 0.100
P_OUT = V_OUT * I_OUT
CELLS = (3.0, 3.7, 4.2)


def cond_mw(v_in, eta, f, l, r_ls, r_hs, dcr, r_series_out=0.0):
    """Conduction loss [mW] of an ideal-switch boost at v_in with efficiency eta (sets the input current), CCM or forced PWM."""
    d = 1 - v_in / V_OUT
    i_in = P_OUT / eta / v_in
    di = v_in * d / (l * f)
    i2 = i_in ** 2 + di ** 2 / 12
    return 1e3 * (i2 * (d * r_ls + (1 - d) * r_hs + dcr) + I_OUT ** 2 * r_series_out), di


def report(name, rows):
    print(name)
    for r in rows: print("   " + r)


# Inductors: Bourns SRP6030VA (datasheet REV. 10/26, 6.6 x 6.4 x 3.0 mm), DCR max: 6R8M 50, 100M 68, 150M 114, 220M 168 mohm.
L_SRP = {"SRP6030VA-100M": (10e-6, 0.068), "SRP6030VA-150M": (15e-6, 0.114), "SRP6030VA-220M": (22e-6, 0.168)}
C_OUT, L_PF, C_PF = 22e-6, 1e-6, 22e-6          # effective output capacitance and the PRD 06 post-filter (1 uH + 22 uF) to the stage-05 feed


def ripple_mv(v_in, f):
    """Output ripple p-p [mV] of a boost (capacitor only, ceramic ESR neglected) and after the post-filter at the drain feed."""
    d = 1 - v_in / V_OUT
    dv = I_OUT * d / (f * C_OUT) * 1e3
    f0 = 1 / (2 * math.pi * math.sqrt(L_PF * C_PF))
    return dv, dv / ((f / f0) ** 2 - 1)


# ---------- TPS61378-Q1 / TPS61379-Q1 (SLVSET0F / SLVSFJ0B): LS 50, HS 50, isolation FET 100 mohm in the output path (typ., VCC = 4.85 V)
# The quiescent and switching supply currents are not separate terms: they sit in the curve-anchored remainder.
R = dict(r_ls=0.050, r_hs=0.050, r_series_out=0.100)
# model check point: the 9 V FPWM curve at 2.2 MHz, 1 uH (EC-table inductor; its DCR not stated: the datasheet's 1 uH table entry XGL3515-102ME, 18.5 mohm max)
vin_c = 3.3; f_c = 2.2e6
rows = []
for part, eta_c in (("TPS61378-Q1 (Fig 6-4)", 0.8780), ("TPS61379-Q1 (Fig 7-2)", 0.8595)):
    p_loss_c = P_OUT * (1 / eta_c - 1) * 1e3 * 9.0 / V_OUT          # the curve is at 9 V; loss per W of output kept
    pc, di = cond_mw(vin_c, eta_c, f_c, 1e-6, dcr=0.0185, **R)
    rows.append(f"{part} curve point 3.3 V in, 9 V, 100 mA, 2.2 MHz, 1 uH: loss {p_loss_c:.0f} mW; conduction (ripple {di:.2f} A p-p) {pc:.1f} mW; remainder {p_loss_c - pc:.0f} mW")
rem_c = p_loss_c - pc        # the TPS61379-Q1's, the larger: the estimate below is for it; the TPS61378-Q1 is better by the anchors' difference
EST = {}
# Two bounds for the remainder at a lower frequency: (a) all of it scales with f (optimistic); (b) the LTC3122's G19 share that does not scale
# with f (its loss extrapolated to 0 Hz, 58 mW at 1.2 W out, i.e. 48 mW per W of output) stays (conservative).
FIXED_PER_W = 48.0
for f, ind in ((0.5e6, "SRP6030VA-100M"), (0.3e6, "SRP6030VA-150M")):
    (l, dcr), lname = L_SRP[ind], ind
    for bound, fixed in (("optimistic", 0.0), ("conservative", FIXED_PER_W * P_OUT)):
        out = []
        for v in CELLS:
            eta = 0.93
            rem = fixed + (rem_c - fixed) * f / f_c
            for _ in range(30):
                pcv, div = cond_mw(v, eta, f, l, dcr=dcr, **R)
                eta = P_OUT * 1e3 / (P_OUT * 1e3 + pcv + rem)
            out.append((v, eta, div, pcv, rem))
        EST[("TPS61379-Q1", f, bound)] = {v: e for v, e, *_ in out}
        rows.append(f"{f/1e6:.1f} MHz, {lname}, {bound}: " + ", ".join(f"{v} V {e*100:.1f} % (ripple {d_:.2f} A, cond {c:.0f}, rest {r_:.0f} mW)" for v, e, d_, c, r_ in out))
report("TPS61379-Q1", rows)

# ---------- LTC3122 (Rev A): N 0.121 ohm, P 0.188 ohm (typ.)
R = dict(r_ls=0.121, r_hs=0.188)
# Fig G19, front-page circuit (5 V in, 12 V out, PWM; 1 MHz agrees with G03 PWM at 5.4 V in: 87.6 against 88.0 %), 100 mA:
G19 = {0.2e6: 0.9373, 1.0e6: 0.8764, 3.0e6: 0.7806}
loss12 = {f: 1.2 * (1 / e - 1) * 1e3 for f, e in G19.items()}
slope = (loss12[1.0e6] - loss12[0.2e6]) / 0.8e6                   # mW per Hz between 200 kHz and 1 MHz at 12 V / 100 mA
rows = ["G19 at 12 V, 100 mA: loss " + ", ".join(f"{f/1e6:g} MHz {p:.0f} mW" for f, p in loss12.items()) + f"; {slope*1e6:.0f} mW/MHz between 0.2 and 1 MHz"]
# anchor at 8.643 V and 1 MHz (3.3 uH): PWM curves G02 (7.5 V) and G03 (12 V) at 100 mA, interpolated in V_OUT at the nearest V_IN pairs
G = {7.5: {2.3: 0.8651, 3.8: 0.8967, 5.4: 0.9100}, 12.0: {2.6: 0.8445, 4.2: 0.8704, 5.4: 0.8803}}


def g_at(vout_curve, v):
    pts = sorted(G[vout_curve].items())
    for (a, ea), (b, eb) in zip(pts, pts[1:]):
        if a <= v <= b: return ea + (eb - ea) * (v - a) / (b - a)


t = (V_OUT - 7.5) / 4.5
anchor = {v: g_at(7.5, v) + t * (g_at(12.0, v) - g_at(7.5, v)) for v in CELLS}
rows.append("anchor 8.643 V, 1 MHz, 3.3 uH (interpolated between the 7.5 V and 12 V PWM curves; an estimate, no curve at this point): "
            + ", ".join(f"{v} V {e*100:.1f} %" for v, e in anchor.items()))
for f, ind in ((0.3e6, "SRP6030VA-150M"), (0.2e6, "SRP6030VA-220M")):
    (l, dcr), lname = L_SRP[ind], ind
    out = []
    for v in CELLS:
        loss_1m = P_OUT * 1e3 * (1 / anchor[v] - 1)
        pc1, _ = cond_mw(v, anchor[v], 1e6, 3.3e-6, r_ls=R["r_ls"], r_hs=R["r_hs"], dcr=0.020)   # MSS7341-332 (20 mohm), the 3.3 uH of the table
        rem1 = loss_1m - pc1
        rem = rem1 - slope * (V_OUT / 12.0) * (1e6 - f)          # f-dependent part from G19, scaled to the output voltage
        eta = anchor[v]
        for _ in range(30):
            pcv, div = cond_mw(v, eta, f, l, dcr=dcr, **R)
            eta = P_OUT * 1e3 / (P_OUT * 1e3 + pcv + rem)
        out.append((v, eta, div, pcv, rem))
    EST[("LTC3122", f, "G19")] = {v: e for v, e, *_ in out}
    rows.append(f"{f/1e6:.1f} MHz, {lname}: " + ", ".join(f"{v} V {e*100:.1f} % (ripple {d_:.2f} A, cond {c:.0f}, rest {r_:.0f} mW)" for v, e, d_, c, r_ in out))
report("LTC3122", rows)
print("Ripple p-p at 3.0 / 4.2 V in (22 uF effective; after the 1 uH + 22 uF post-filter at the drain feed):")
for name, f in (("TPS63070 (boost side) 2.4 MHz", 2.4e6), ("0.5 MHz", 0.5e6), ("0.3 MHz", 0.3e6), ("0.2 MHz", 0.2e6)):
    print(f"   {name}: " + ", ".join(f"{v} V {a:.1f} mV -> {b:.2f} mV" for v in (3.0, 4.2) for a, b in [ripple_mv(v, f)]))

if __name__ == "__main__":
    import json, os
    json.dump({f"{k[0]} {k[1]/1e6:g} MHz {k[2]}": v for k, v in EST.items()}, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "loss_estimate.json"), "w"), indent=1)
