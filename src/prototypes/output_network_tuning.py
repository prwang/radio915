"""Tuning ranges of the printed output network against the EPC2038's bounded unknowns (PRD 05 section 4.6).

The EPC2038 has no RF data. Two device quantities enter the output network: the output capacitance over the drain
swing (2.70 ... 4.98 pF, design 3.84 pF) and the inductance of the die and bumps (0 ... 0.3 nH, design 0.15 nH); both
bounds come from the datasheet and the footprint (epc2038_sizing.py). This program takes the network of
output_network_printed.py exactly as designed (results/output_network_printed.json), moves the two device values,
and reports for each case
  as built   reflection at the die, |Z(2f)|, |Z(3f)| and the harmonic level furthest above its limit, nothing changed;
  tuned      the smallest change of the five trace lengths (four tuning traces and T1) that restores the conditions
             accepted after bench tuning: reflection <= 0.10, |Z(2f)| <= 0.1 R_L, |Z(3f)| >= 3 R_L, every harmonic
             within 3 dB of its limit. If the lengths alone cannot, one capacitor is changed to another value whose
             part is verified in stock, and the lengths are tuned again.
Rules (src/CLAUDE.md): the five lengths are continuous variables with gradients from automatic differentiation, local
optimiser from zero change, following the device value in five steps; the only list scan is over capacitor values, one capacitor at a time; 45 s for the run.
Tuning bounds: a tuning trace not shorter than 0.3 mm and at most 2.0 mm longer than designed; T1, a hairpin, at least as long as its
least depth allows (output_network_printed.py: its depth d1_mm, T1_DEPTH_MIN) and at most 2.0 mm longer.

Run: timeout 45 python3 output_network_tuning.py
"""
import json
import time
import numpy as np
import jax
import jax.numpy as jnp
from scipy.optimize import minimize, brentq
import output_network_printed as net
from epc2038_sizing import R_L, C_OUT, C_OUT_LO, C_OUT_HI, L_DIE

T_RUN = time.time()
J = json.load(open("results/output_network_printed.json"))
X = np.array([J["values"][n] for n in net.NAMES])
CAL = jnp.asarray(J["calibration"])
G_TUNE, Z3_TUNE, H_ALLOW = 0.10, 3.0, 3.0          # accepted after bench tuning
LEN_I = [1, 2, 4, 6, 12]                           # lH, l1, l2, l3, l4 in net.NAMES
LEN_N = ["CH trace", "T1", "C2 trace", "C3 trace", "C4 trace"]
LIM = jnp.array([lim for k, r, lim in net.LIMITS])
LO = np.array([0.3 - X[1], -2 * (X[net.NAMES.index('d1_mm')] - net.T1_DEPTH_MIN), 0.3 - X[4], 0.3 - X[6], 0.3 - X[12]])          # T1: the hairpin keeps its least depth
HI = np.array([2.0, 2.0, 2.0, 2.0, 2.0])


def state(d, x, c_fac, dl):
    tol = net.TOL0.at[10:15].set(d * 1e-3).at[15].set(c_fac).at[16].set(dl)
    return net.evaluate(x, CAL, net.KL0, tol)


def conds(d, x, c_fac, dl):
    res, hd, loss = state(d, x, c_fac, dl)
    return jnp.concatenate([jnp.stack([G_TUNE - res[0], net.Z2_MAX - res[1], 1 / Z3_TUNE - res[2]]) * 10, (LIM + H_ALLOW - hd) / 10])


_state = jax.jit(state)
_conds = jax.jit(conds)
_jac = jax.jit(jax.jacfwd(conds))


def _solve(x, c_fac, dl, d0):
    """Local step: smallest length change that holds the tuning conditions, started from d0. None if SLSQP does not get there."""
    xa = jnp.asarray(x)
    c = lambda d: np.asarray(_conds(jnp.asarray(d), xa, c_fac, dl))
    j = lambda d: np.asarray(_jac(jnp.asarray(d), xa, c_fac, dl))
    r = minimize(lambda d: float(np.sum(d ** 2)), d0, jac=lambda d: 2 * d, method="SLSQP", bounds=list(zip(LO, HI)),
                 constraints=[dict(type="ineq", fun=c, jac=j)], options=dict(maxiter=200, ftol=1e-9))
    if c(r.x).min() > -1e-4:
        return r.x
    # not feasible from here: first reduce the violation (sum of squared shortfalls, exact gradient), then the smallest change again
    r1 = minimize(lambda d: float(np.sum(np.minimum(c(d), 0) ** 2)), d0, jac=lambda d: 2 * np.minimum(c(d), 0) @ j(d), method="L-BFGS-B",
                  bounds=list(zip(LO, HI)), options=dict(maxiter=300))
    if c(r1.x).min() < -1e-3:
        return None
    r2 = minimize(lambda d: float(np.sum(d ** 2)), r1.x, jac=lambda d: 2 * d, method="SLSQP", bounds=list(zip(LO, HI)),
                  constraints=[dict(type="ineq", fun=c, jac=j)], options=dict(maxiter=200, ftol=1e-9))
    return r2.x if c(r2.x).min() > -1e-4 else (r1.x if c(r1.x).min() > -1e-4 else None)


def tune(x, c_fac, dl, steps=5):
    """Follow the tuned lengths from the design values to this case in equal steps of the device values, as a bench
    tuning would: each step starts from the lengths of the step before. None if a step cannot hold the conditions."""
    d = np.zeros(5)
    for s_ in np.linspace(0, 1, steps + 1)[1:]:
        d = _solve(x, 1 + (c_fac - 1) * s_, dl * s_, d)
        if d is None:
            return None
    return d


def as_built(x, c_fac, dl, d=None):
    res, hd, loss = _state(jnp.zeros(5) if d is None else jnp.asarray(d), jnp.asarray(x), c_fac, dl)
    over = np.asarray(hd) - np.asarray(LIM)
    k = int(np.argmax(over))
    return float(res[0]), float(res[1]) * R_L, R_L / float(res[2]), f"{k + 2}f {float(hd[k]):.1f} dBc ({over[k]:+.1f} dB)", float(loss[0])


def fmt(d):
    ch = [f"{n} {v:+.2f} mm" for n, v in zip(LEN_N, d) if abs(v) >= 0.005]
    return ", ".join(ch) if ch else "none needed"


if __name__ == "__main__":
    cases = [("design values (3.84 pF, 0.15 nH)", 1.0, 0.0),
             ("die inductance 0 nH", 1.0, -L_DIE), ("die inductance 0.3 nH", 1.0, 0.3e-9 - L_DIE),
             ("output capacitance +10 % (4.22 pF)", 1.1, 0.0), ("output capacitance -10 % (3.46 pF)", 0.9, 0.0),
             (f"output capacitance at the upper bound ({C_OUT_HI*1e12:.2f} pF)", C_OUT_HI / C_OUT, 0.0),
             (f"output capacitance at the lower bound ({C_OUT_LO*1e12:.2f} pF)", C_OUT_LO / C_OUT, 0.0),
             (f"{C_OUT_HI*1e12:.2f} pF with 0.3 nH", C_OUT_HI / C_OUT, 0.3e-9 - L_DIE),
             (f"{C_OUT_LO*1e12:.2f} pF with 0 nH", C_OUT_LO / C_OUT, -L_DIE)]
    print(f"Network: " + ", ".join(f"{n.split('_')[0]} {v:g}" if "pF" in n else f"{n.split('_')[0]} {v:.2f}" for n, v in zip(net.NAMES, X)))
    print(f"Tuning conditions: reflection <= {G_TUNE}, |Z(2f)| <= {net.Z2_MAX*R_L:.1f} ohm, |Z(3f)| >= {Z3_TUNE*R_L:.0f} ohm, harmonics within {H_ALLOW:.0f} dB of the limits.")
    print("Length bounds [mm]: " + ", ".join(f"{n} {lo:+.2f} ... {hi:+.2f}" for n, lo, hi in zip(LEN_N, LO, HI)))
    out, caps = [], [(0, "CH"), (3, "C2"), (5, "C3"), (11, "C4")]
    for name, c_fac, dl in cases:
        g, z2, z3, worst, loss = as_built(X, c_fac, dl)
        d = tune(X, c_fac, dl)
        row = dict(case=name, reflection=g, mismatch_db=-10 * np.log10(1 - g ** 2), z2_ohm=z2, z3_ohm=z3, worst_harmonic=worst)
        if d is not None:
            row.update(tuning=fmt(d), lengths_mm=[float(v) for v in d], capacitor=None)
        else:                                                       # the only list scan: one capacitor to another verified value
            best = None
            for i, cn in caps:
                for val in net.E24S:
                    if val == X[i] or not 0.4 * X[i] <= val <= 2.5 * X[i]:
                        continue
                    x2 = X.copy(); x2[i] = val
                    d2 = tune(x2, c_fac, dl)
                    if d2 is not None and (best is None or np.sum(d2 ** 2) < np.sum(best[2] ** 2)):
                        best = (cn, val, d2, x2)
            if best:
                g2, z22, z32, w2, l2 = as_built(best[3], c_fac, dl, best[2])
                row.update(tuning=f"{best[0]} {X[dict((c, i) for i, c in caps)[best[0]]]:g} -> {best[1]:g} pF, then " + fmt(best[2]), lengths_mm=[float(v) for v in best[2]],
                           capacitor=[best[0], float(best[1])], tuned=dict(reflection=g2, z2_ohm=z22, z3_ohm=z32, worst_harmonic=w2))
            else:
                row.update(tuning="not restored by the lengths or by one capacitor change", lengths_mm=None, capacitor=None)
        out.append(row)
        print(f"  {name:48s} as built: reflection {g:.2f} ({row['mismatch_db']:.2f} dB), |Z(2f)| {z2:4.1f} ohm, |Z(3f)| {z3:4.0f} ohm, worst {worst:26s} tuned: {row['tuning']}")
    # how far each device value can move until the lengths alone stop restoring the conditions (root of a continuous variable)
    ok_c = lambda cf: 1.0 if tune(X, cf, 0.0) is not None else -1.0
    ok_l = lambda dl: 1.0 if tune(X, 1.0, dl) is not None else -1.0
    c_hi = C_OUT_HI / C_OUT if ok_c(C_OUT_HI / C_OUT) > 0 else brentq(ok_c, 1.0, C_OUT_HI / C_OUT, xtol=2e-3)
    c_lo = C_OUT_LO / C_OUT if ok_c(C_OUT_LO / C_OUT) > 0 else brentq(ok_c, C_OUT_LO / C_OUT, 1.0, xtol=2e-3)
    l_hi = 0.3e-9 if ok_l(0.3e-9 - L_DIE) > 0 else brentq(ok_l, 0.0, 0.3e-9 - L_DIE, xtol=2e-12) + L_DIE
    l_lo = 0.0 if ok_l(-L_DIE) > 0 else brentq(ok_l, -L_DIE, 0.0, xtol=2e-12) + L_DIE
    rng = dict(c_out_pf=[c_lo * C_OUT * 1e12, c_hi * C_OUT * 1e12], c_out_pct=[(c_lo - 1) * 100, (c_hi - 1) * 100], die_inductance_nh=[l_lo * 1e9, l_hi * 1e9])
    print(f"The five lengths alone restore the conditions for an output capacitance of {rng['c_out_pf'][0]:.2f} ... {rng['c_out_pf'][1]:.2f} pF "
          f"({rng['c_out_pct'][0]:+.0f} ... {rng['c_out_pct'][1]:+.1f} %) and a die inductance of {rng['die_inductance_nh'][0]:.2f} ... {rng['die_inductance_nh'][1]:.2f} nH.")
    json.dump(dict(conditions=dict(reflection=G_TUNE, z2_over_rl=net.Z2_MAX, z3_over_rl=Z3_TUNE, harmonic_allowance_db=H_ALLOW),
                   lengths_alone_cover=rng, length_bounds_mm=dict(zip(LEN_N, [[float(a), float(b)] for a, b in zip(LO, HI)])), cases=out),
              open("results/output_network_tuning.json", "w"), indent=1)
    print(f"Whole run: {time.time()-T_RUN:.0f} s.")
