"""Stage 05: field calibration of the network program (src/prototypes/output_network_printed.py) on the 3D field solution of the final stage (both stages, the input stage attached as in network.py).

The line model of that program leaves out what the drawing adds: the connection from the drain bump to the node of CH, LF and T1 with its ground return,
the pads, vias and couplings. Eleven numbers carry it: the drain inductance, an added inductance for each capacitor branch and T1, factors on the three
loop inductances, on the stray capacitance and on the losses. They are fitted (least squares, exact Jacobian) with the shunt capacitors replaced by
resistances in both models, so that nothing resonates and only the copper is compared: impedance at P1 and transfer to the load at f0 to 7f0, all
resistances 20 ohm, then each one at 2 and at 200 ohm, which tells the branches apart. Then a small trim at the design itself, with its
capacitors, puts the sharp resonances at 2f and 3f in place and sets the loss factor. The table compares both models at the design.
The design and the calibration depend on each other: run output_network_printed.py and this program in turn until the calibration stops moving.
Post-processing: reads the stored field result of the stored design (field.load; f0 to 7f0 of 915 MHz are in its sweep), no field solution.
Run: timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python calibrate.py    Writes src/prototypes/data/stage05_field_calibration.json, results/calibration.txt
"""
import json, math, os
import numpy as np
from scipy.optimize import least_squares
import field
import network as nw
from network import HERE
net, RES, VAL = nw.net, nw.RES, nw.VAL
import jax, jax.numpy as jnp
NAMES = ["drain_nh", "CH_nh", "C2_nh", "C3_nh", "C4_nh", "T1_nh", "kLF", "kL2", "kL3", "k_stray", "k_loss"]
NOMINAL = np.array([0.35, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1.0])
SPREAD = np.array([0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.2, 0.2, 0.2, 0.5, 0.5])          # weak pull to the nominal values: 1 = this far off
FREQ = np.array([k * nw.F0 for k in range(1, 8)])
TRIM = np.array([0.03, 0.03, 0.03, 0.03, 0.03, 0.03, 0.02, 0.02, 0.02, 0.1, 0.5])            # nH and factors: what the first fit may be off
SHUNT = ["CH", "C2", "C3", "C4"]
CASES = [[20.0] * 4] + [[q if i == j else 20.0 for j in range(4)] for i in range(4) for q in (2.0, 200.0)]      # ohm in the four branches


def chain(abcd):
    a, b, c, d = abcd
    return (a * 50 + b) / (c * 50 + d), c + d / 50, 10 * jnp.log10(jnp.real((a + b / 50) * jnp.conj(c + d / 50)) * 50)


WEIGHT = jnp.array([1, 1, 1, 0.3, 0.2, 0.1, 0.1])                                # f0 to 7f0: the line model is meant for f0 to 3f


def smooth(abcd):
    """Logarithm of Z at P1 and of the size of the transfer to the load; 1 = 1 %."""
    zp, t, _ = chain(abcd)
    return jnp.concatenate([jnp.log(jnp.abs(zp)) * WEIGHT, jnp.angle(zp) * WEIGHT, jnp.log(jnp.abs(t)) * WEIGHT]) * 100


def targets(abcd):
    zp, t, loss = chain(abcd)
    t = -20 * jnp.log10(jnp.abs(t))
    return jnp.concatenate([jnp.real(zp[:3]), jnp.imag(zp[:3]), t[1:] - t[0], loss[:1]])


def fit(z):
    """z: 21-port impedance matrices at FREQ (src/geometry/final_stage.py). Returns the calibration, the targets of field and circuit for the design itself, and the rms misfit."""
    f, w = jnp.array(FREQ), 2 * math.pi * FREQ
    cap = {n: np.array([nw.z_term(n, q) for q in FREQ]) for n in nw.PORTS[2:]}

    def damped(case):
        rows = []
        for k, zz in enumerate(z):
            zc = [case[SHUNT.index(n)] + 1j * (cap[n][k].imag + 1 / (w[k] * nw.SITES[n] * 1e-12)) if n in SHUNT else cap[n][k] for n in nw.PORTS[2:]]
            rows.append(nw.two_port(zz, FREQ[k], zc))
        return np.asarray(smooth(jnp.array(rows).T))
    field, damp = jnp.array([damped(c) for c in CASES]), jnp.array(CASES)
    x0 = jnp.array([VAL[n] for n in net.NAMES])
    x_fit = x0.at[jnp.array([net.NAMES.index(s + "_pF") for s in SHUNT])].set(1e9)       # no capacitance: the resistances take its place
    cal = jnp.asarray(RES["calibration"])

    def circuit(x, p, d):
        a, b, c, e = net.network(x, cal, net.KL0, net.TOL0, f, p[1:], d)
        zs = 2j * jnp.pi * f * p[0] * 1e-9
        return a + zs * c, b + zs * e, c, e

    def res(q):
        p = jnp.append(q, 1.0)
        e = jax.vmap(lambda d: smooth(circuit(x_fit, p, d)))(damp) - field
        return jnp.concatenate([e.ravel(), (p - NOMINAL)[:-1] / SPREAD[:-1]])
    r = least_squares(jax.jit(res), NOMINAL[:-1], jac=jax.jit(jax.jacfwd(res)), x_scale=SPREAD[:-1], max_nfev=300)
    if r.status < 1:
        raise RuntimeError("the calibration did not converge")
    # trim at the design itself, with its capacitors: close to the first fit (1 = TRIM), so that the sharp resonances at 2f and 3f fall in the right place
    ab = jnp.array([nw.two_port(q, g) for q, g in zip(z, FREQ)]).T
    real = targets(ab)
    size = jnp.concatenate([jnp.tile(jnp.array([0.3, 0.5, 0.5]), 2), jnp.ones(6), jnp.array([0.003])])
    start = jnp.append(r.x, 1.4)

    def trim(p):
        e = (targets(circuit(x0, p, jnp.zeros(4))) - real) / size
        return jnp.concatenate([jnp.arcsinh(e), (p - start) / TRIM])           # arcsinh: a resonance still far off does not drown the rest
    t = least_squares(jax.jit(trim), start, jac=jax.jit(jax.jacfwd(trim)), x_scale=TRIM, max_nfev=500)
    if t.status < 1:
        raise RuntimeError("the trim did not converge")
    return dict(zip(NAMES, t.x.tolist())), np.asarray(real), np.asarray(targets(circuit(x0, t.x, jnp.zeros(4)))), float(np.sqrt(np.mean(np.asarray(res(t.x[:-1]))[:-len(r.x)] ** 2)))


def store(cal, field, circ, rms, where):
    path = os.path.join(nw.g.ROOT, "prototypes/data/stage05_field_calibration.json")
    old = json.load(open(path))
    names = ["Re Z P1 f0", "Re Z P1 2f", "Re Z P1 3f", "Im Z P1 f0", "Im Z P1 2f", "Im Z P1 3f"] + [f"transfer {k}f dB" for k in range(2, 8)] + ["loss dB"]
    lines = [f"Field solution: {where}", f"rms misfit over {len(CASES)} cases with resistances for the shunt capacitors, f0 to 7f0: {rms:.2f} (1 = 1 % in Z at P1 and in the transfer, high harmonics weighted down)", "", "calibration        used by the design    fitted now"]
    lines += [f"  {n:10s} {old[n]:18.4f} {cal[n]:13.4f}" for n in NAMES] + ["", "at the design                field      circuit, calibrated"]
    lines += [f"  {n:18s} {a:12.3f} {b:12.3f}" for n, a, b in zip(names, field, circ)]
    print("\n".join(lines))
    open(os.path.join(HERE, "results/calibration.txt"), "w").write("\n".join(lines) + "\n")
    json.dump(cal, open(path, "w"), indent=1)


if __name__ == "__main__":
    r = field.load()
    f = np.asarray(r["f_sweep"]) * 1e9
    store(*fit(np.asarray(r["z_sweep"])[[int(np.argmin(np.abs(f - q))) for q in FREQ]]), f"field result, {r['tets']} tetrahedra, {r['ndof']} unknowns")
