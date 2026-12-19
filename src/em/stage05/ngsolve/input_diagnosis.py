"""Input stage: where the field solution differs from the circuit model of input_stage.py, as lumped values, and what the drive condition of the field
step assumes against what the field gives. No field solution: the stored field result of the stored design (field.load: its 21-port Z at the 21 step
frequencies), the circuit model the synthetic 21-port of synthetic.py at the same lengths (the stored field trims, lengths.START), with the
common source inductance l_c = drain_hb.L_S - L_S_DIE that input_stage.py's gate model implies.

1. Z_in at RF_OUT (network.input_j, design case) on the field and on the circuit model, with and without the drain current (I_D = 0: the passive network
   and the die's gate only).
2. The common source inductance of the board: Z(G, P1) with every other port shorted, a measurement that gives l_c exactly on the synthetic (its
   gate and drain loops share only l_c), so the field's value is the board part of drain_hb.L_S; and the drain-to-gate transfer zgd as input_j counts
   it (RF_OUT and G open, the parts attached): the drain current's share of the gate's load is beta zgd, beta = I_D / I_G.
3. Lumped corrections that turn the circuit model into the field: the L_D line longer, the gate trace longer (synthetic unknowns 8 and 9: the same
   line models, so their inductance per mm is the model's) and an inductance in series at RF_OUT (the ground return from the GRF2013's paddle to the
   die's source, which the circuit model has as an ideal ground), fitted to the field's Z_in without the drain current at 902, 915 and 928 MHz;
   checked against the two arms measured on their own (Z_A: RF_OUT with C_BLK open; Z_B: G with RF_OUT shorted) and, with the field's zgd in place
   of the circuit model's, against the field's Z_in with the drain current. Then |Gamma| at 915 MHz with each correction alone.
4. Drive: drain_hb's drive at the field's operating point (the one the field step judges against DRIVE_MAX_MW: the whole L_S, 0.3 dB match loss)
   against the power the field's input network takes from RF_OUT for the same gate charge and drain current (network.input_j at that operating point).
5. The step of results/lengths.json, on the field it was planned on: Z_in at RF_OUT before and after, split into the passive part and the feedback part,
   and the change carried by each unknown alone (step_readout). Sections 1 to 4 need the field of the stored design; while the step stored as the design waits
   for its field solution, only section 5 is printed.
Sections 1 and 2 write results/input_diagnosis.json: the common source inductance of the board (l_c) and the drain-to-gate transfer zgd at 902, 915 and
928 MHz, with the geometry and capacitor values they were measured at, and L_S = L_S_DIE + l_c(915 MHz): drain_hb.L_S, and input_stage.py's K_X.
After a field solve: lengths.py (the check of the step) and analyse.py first, then this program, then final_stage_drive.py (its drive cases carry the
L_S they were computed with; input_stage.py stops if that is not the L_S of this file). drain_hb.py reads this file: it must exist before any program
that imports drain_hb runs (it is committed with the field result it was measured on).
Run: timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python input_diagnosis.py
"""
import json, os, sys
import numpy as np
import jax
import jax.numpy as jnp
from scipy.optimize import least_squares
import lengths as L
import synthetic as S
import field
from network import HERE
OUT = os.path.join(HERE, "results/input_diagnosis.json")
nw, inp, hb = L.nw, L.inp, L.hb
IP = nw.IP
G, P1, RF = IP["G"], IP["P1"], IP["RF_OUT"]
CASE = nw.CASES[0][1]
CASE0 = dict(CASE, i1=1e-30)                                      # no drain current
LP_D = float(S.CAL_B[0] * inp.per_length(float(S.XB[1]) * 1e-3)[0]) * 1e6       # nH per mm of the L_D line
LP_G = float(inp.per_length(float(S.XB[4]) * 1e-3)[0]) * 1e6                      # nH per mm of the gate trace


def reduced(z, f, keep, over):
    """Impedance matrix of the ports keep with every other port terminated: over {port: impedance}, else as in operation (P1 open, P2 50 ohm)."""
    t = np.array([over[n] if n in over else 1e12 if n == "P1" else 50.0 if n == "P2" else complex(nw.z_term(n, f)) for n in nw.PORTS])
    k = [IP[n] for n in keep]
    e = [i for i in range(len(z)) if i not in k]
    y = np.linalg.inv(z)
    return np.linalg.inv(y[np.ix_(k, k)] - y[np.ix_(k, e)] @ np.linalg.solve(y[np.ix_(e, e)] + np.diag(1 / t[e]), y[np.ix_(e, k)]))


zin = lambda z, f, c=CASE: complex(nw.input_j(z, f, nw.terms(f), **c)[1])
gam = lambda q: abs((q - 50) / (q + 50))
zgd = lambda z, f: reduced(z, f, ["G", "P1"], {"RF_OUT": 1e12, "G": 1e12})[0, 1]
arm_a = lambda z, f: reduced(z, f, ["RF_OUT"], {"C_BLK": 1e12, "G": 1e12})[0, 0]
arm_b = lambda z, f: reduced(z, f, ["G"], {"RF_OUT": 1e-9})[0, 0]


def with_zgd(z, f, target):
    """z with Z(G, P1) changed so that its zgd is target (the change of an open-circuit entry passes unchanged to the terminated transfer)."""
    z = z.copy()
    d = target - zgd(z, f)
    z[G, P1] += d
    z[P1, G] += d
    return z


def step_readout():
    """5. The step of results/lengths.json on the field it was planned on: Z_in at RF_OUT (design case) at its start (field) and at the step (Z linear in
    the lengths, the parts exact, as lengths.py predicts it), each split into the passive part (no drain current) and the feedback part (the rest); and
    the change at 915 MHz carried by each unknown alone (exact) and what they do together beyond the sum."""
    rec = json.load(open(os.path.join(HERE, "results/lengths.json")))
    if "point" not in rec:
        return
    st = rec["start"]
    lay = field.g.layout({n: st["trims_mm"][n] for n in L.NAMES})
    fr = field.load(lay)
    z, dz = jnp.asarray(fr["z_step"]), jnp.asarray(fr["dz"])
    c0 = np.array([st["capacitors_pf"][n] for n in L.CAPS])
    dx = np.r_[[rec["point"]["trims_mm"][n] - st["trims_mm"][n] for n in L.NAMES], np.log([rec["point"]["capacitors_pf"][n] / c for n, c in zip(L.CAPS, c0)])]

    def z_in(x, k, case):
        zz = L.lin(z, dz, x[:L.N])[k]
        zc = L.zc_of(jnp.asarray(c0) * jnp.exp(x[L.N:]))[k]
        return nw.input_j(zz, L.FJ[k], zc, **case)[1]
    print(f"\n5. The step of results/lengths.json (planned on the field of geometry {st['geometry']}, step geometry {rec['point']['geometry']}): Z_in at RF_OUT, "
          "design case, ohm: passive part (no drain current) + feedback part = Z_in (|Gamma|)")
    for k in L.I0:
        f = L.FREQ[k]
        row = []
        for x in (np.zeros(len(dx)), dx):
            a, b = complex(z_in(jnp.asarray(x), k, CASE0)), complex(z_in(jnp.asarray(x), k, CASE))
            row.append(f"{a.real:6.2f}{a.imag:+6.2f}j + {(b - a).real:5.2f}{(b - a).imag:+6.2f}j = {b.real:6.2f}{b.imag:+6.2f}j ({gam(b):.3f})")
        print(f"   {f * 1e3:.0f} MHz   start (field) {row[0]}   step (predicted) {row[1]}")
    k = L.I0[0]
    print("   change at 915 MHz carried by each unknown alone (exact: its step with every other unknown at the start), passive part / feedback part, ohm:")
    zero = np.zeros(len(dx))
    base = [complex(z_in(jnp.asarray(zero), k, c)) for c in (CASE0, CASE)]
    tot = [complex(z_in(jnp.asarray(dx), k, c)) for c in (CASE0, CASE)]
    alone = [0j, 0j]
    for i in range(len(dx)):
        if abs(dx[i]) < 1e-12:
            continue
        x = zero.copy(); x[i] = dx[i]
        pa, wi = (complex(z_in(jnp.asarray(x), k, c)) for c in (CASE0, CASE))
        d = [pa - base[0], (wi - pa) - (base[1] - base[0])]
        alone = [alone[0] + d[0], alone[1] + d[1]]
        what = (f"length {L.NAMES[list(L.NAMES)[i]]} {dx[i]:+.3f} mm" if i < L.N
                else f"capacitor {L.CAPS[i - L.N]} {c0[i - L.N]:g} -> {rec['point']['capacitors_pf'][L.CAPS[i - L.N]]:g} pF")
        print(f"     {what:34s} {d[0].real:+6.2f}{d[0].imag:+6.2f}j / {d[1].real:+6.2f}{d[1].imag:+6.2f}j")
    rest = [tot[0] - base[0] - alone[0], (tot[1] - tot[0]) - (base[1] - base[0]) - alone[1]]
    print(f"     {'together, beyond the sum':34s} {rest[0].real:+6.2f}{rest[0].imag:+6.2f}j / {rest[1].real:+6.2f}{rest[1].imag:+6.2f}j")

if __name__ == "__main__":
    if field.runs.stored("field result", field.FIELD_CODE, field.inputs_of(field.g.layout())) is None:
        print(f"The stored design (geometry {field.geometry_key(field.g.layout())}) has no field result yet: sections 1 to 4 wait for it.")
        step_readout()
        sys.exit(0)
    z0 = np.asarray(field.load()["z_step"])
    p0 = np.array(L.START)
    FB = [902e6, 915e6, 928e6]
    fld = {f: z0[L.FREQ.index(f / 1e9)] for f in FB}

    def syn(q, f):                                                 # the circuit model with the corrections q: L_D line [mm], gate trace [mm], series at RF_OUT [nH]
        p = p0.copy(); p[8] += q[0]; p[9] += q[1]
        z = np.asarray(S.synthetic(jnp.asarray(p), f)).copy()
        z[RF, RF] += 2j * np.pi * f * q[2] * 1e-9
        return z
    f0 = 915e6
    zf, zs = fld[f0], syn([0, 0, 0], f0)
    print(f"Stored design, its field result; 915 MHz.\n1. Z_in at RF_OUT: field {zin(zf, f0):.2f} (|Gamma| {gam(zin(zf, f0)):.3f}), circuit model {zin(zs, f0):.2f} "
          f"(|Gamma| {gam(zin(zs, f0)):.3f}); without the drain current: field {zin(zf, f0, CASE0):.2f}, circuit model {zin(zs, f0, CASE0):.2f}")
    w = 2 * np.pi * f0
    short = {n: 1e-9 for n in nw.PORTS if n not in ("G", "P1")}
    sh = [reduced(z, f0, ["G", "P1"], short)[0, 1] for z in (zf, zs)]
    gd = [zgd(z, f0) for z in (zf, zs)]
    beta = CASE["i1"] / (1j * w * CASE["q1"])
    print(f"2. Common source inductance, every other port shorted: field {sh[0].imag / w * 1e9:.3f} nH ({sh[0].real * 1e3:.0f} mohm), circuit model "
          f"{sh[1].imag / w * 1e9:.3f} nH (its l_c, {S.L_C * 1e9:.3f} nH): the field's L_S = L_S_DIE {nw.L_S_DIE * 1e9:.3f} + {sh[0].imag / w * 1e9:.3f} = "
          f"{(nw.L_S_DIE + sh[0].imag / w) * 1e9:.3f} nH against drain_hb.L_S {hb.L_S * 1e9:.2f} nH.\n"
          f"   Drain-to-gate transfer zgd (input_j: RF_OUT and G open): field {gd[0]:.3f} ohm, circuit model {gd[1]:.3f} ohm; beta {beta:.2f}: the drain current "
          f"adds beta zgd = {beta * gd[0]:.2f} ohm to the gate's load in the field, {beta * gd[1]:.2f} ohm in the circuit model (input_stage.py's r_ls)")
    cal = {}
    for f in FB:
        wf = 2 * np.pi * f
        lc = reduced(fld[f], f, ["G", "P1"], short)[0, 1]
        q = zgd(fld[f], f)
        cal[f"{f / 1e6:.0f}"] = dict(l_c_nh=float(lc.imag / wf * 1e9), r_c_ohm=float(lc.real), zgd_ohm=[float(q.real), float(q.imag)])
    c0 = cal[f"{f0 / 1e6:.0f}"]
    json.dump(dict(geometry=field.geometry_key(field.g.layout()), capacitors_pf={n: float(nw.SITES[n]) for n in L.CAPS},
                   l_s_die_nh=nw.L_S_DIE * 1e9, l_s_nh=nw.L_S_DIE * 1e9 + c0["l_c_nh"], channels=cal), open(OUT, "w"), indent=1)
    print(f"   written to results/input_diagnosis.json: L_S = {nw.L_S_DIE * 1e9 + c0['l_c_nh']:.3f} nH (drain_hb.L_S), zgd and l_c at 902 / 915 / 928 MHz "
          "(input_stage.py's gate model)")

    def res(q):
        out = []
        for f in FB:
            v = zin(syn(q, f), f, CASE0) - zin(fld[f], f, CASE0)
            out += [v.real, v.imag]
        return out
    q = least_squares(res, [1.0, 1.0, 0.2]).x
    zq = syn(q, f0)
    print(f"3. Corrections fitted to the field's Z_in without the drain current, 902 / 915 / 928 MHz (largest residual {np.abs(res(q)).max():.2f} ohm): "
          f"L_D {q[0] * LP_D:+.3f} nH ({q[0]:+.2f} mm of its line), gate path {q[1] * LP_G:+.3f} nH ({q[1]:+.2f} mm of the gate trace), in series at RF_OUT {q[2]:+.3f} nH")
    print(f"   arms: Z_A field {arm_a(zf, f0):.2f}, corrected {arm_a(zq, f0):.2f}, circuit {arm_a(zs, f0):.2f}; Z_B field {arm_b(zf, f0):.2f}, corrected "
          f"{arm_b(zq, f0):.2f}, circuit {arm_b(zs, f0):.2f} ohm")
    zqg, zsg = with_zgd(zq, f0, gd[0]), with_zgd(zs, f0, gd[0])
    print(f"   with the drain current: corrected {zin(zq, f0):.2f}; corrected and the field's zgd {zin(zqg, f0):.2f}; field {zin(zf, f0):.2f}")
    print(f"   |Gamma| at 915 MHz: circuit model {gam(zin(zs, f0)):.3f}; with the corrections alone {gam(zin(zq, f0)):.3f}; with the field's zgd alone "
          f"{gam(zin(zsg, f0)):.3f}; with both {gam(zin(zqg, f0)):.3f}; field {gam(zin(zf, f0)):.3f}")
    m, cell, op = L.conditions(z0)
    print(f"4. Drive at the field's operating point (drain_hb; typical part, {L.hb.V_PA_NOM:.2f} V, 25 C): drain_hb's drive (P_RG + P_LS + P_BIAS, x 0.3 dB) against the power "
          "the field's input network takes from RF_OUT for the same gate charge and drain current")
    for k, i0 in enumerate(L.I0):
        f = L.FREQ[i0] * 1e9
        wk = 2 * np.pi * f
        q1, amp = float(op["q1"][k]), float(op["amp"][k])
        i1 = 2 * float(op["p_ls"][k]) / (wk * wk * hb.L_S * q1)
        _, _, ml, drv, _ = nw.input_j(z0[i0], f, L.ZC0[i0], q1 / amp, q1, i1)
        lim = float(L.DRIVE_MAX[k]) * 1e3
        print(f"   {f / 1e6:.0f} MHz: drain_hb {float(op['drive'][k]) * 1e3:.2f} mW (P_LS {float(op['p_ls'][k]) * 1e3:.2f}), field {float(drv) * 1e3:.2f} mW "
              f"(match loss {float(ml):.3f} dB); DRIVE_MAX_MW {lim:.2f}: drain_hb {10 * np.log10(float(op['drive'][k]) * 1e3 / lim):+.2f} dB, field "
              f"{10 * np.log10(float(drv) * 1e3 / lim):+.2f} dB")
    step_readout()
