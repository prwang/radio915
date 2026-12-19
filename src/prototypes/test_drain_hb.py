"""Test of drain_hb.py: the exact derivative of the operating point (implicit function theorem) against central differences.

On the field-solved network of src/em/stage05/ngsolve/results/stage05_network.json, 915 MHz channel, design point. The derivatives of the power from
the cell, the drain efficiency, the gate swing and the 2f and 3f levels at the load are taken with respect to Re Z_k, Im Z_k and PL_k (k = 1 ... 7),
in reverse mode (jax.grad, as the optimisers use it) and in forward mode (jax.jacfwd), and compared with central differences. Finite differences
are used here only, as the check; no optimiser uses them. Also checked: Newton's method converges, and the drain's power balance closes
(P_DC = power into the network at every harmonic + dissipation in the channel).
Run: timeout 45 python3 test_drain_hb.py
"""
import json
import os
import sys
import time
import numpy as np
import jax
import jax.numpy as jnp
import drain_hb as hb

HERE = os.path.dirname(os.path.abspath(__file__))
EM = json.load(open(os.path.join(HERE, "../em/stage05/ngsolve/results/stage05_network.json")))
FG, CASE = np.array(EM["f_ghz"]), EM["cases"]["EM"]
IDX = [int(np.argmin(np.abs(FG - 0.915 * k))) for k in hb.KS]
Z = jnp.asarray([complex(*CASE["z_intr"][i]) for i in IDX])
PL = jnp.asarray([CASE["p_load_w_per_a2"][i] for i in IDX])
P = hb.params()
OUT = ("cell_mw", "eta_d", "amp", "hd2", "hd3")


def outputs(v):
    """v = [Re Z (7), Im Z (7), PL (7)] -> the outputs of OUT."""
    r = hb._point(v[:7] + 1j * v[7:14], v[14:], P, hb.U0)
    return jnp.stack([r["cell_mw"], r["eta_d"], r["amp"], r["hd"][0], r["hd"][1]])


if __name__ == "__main__":
    t0 = time.time()
    v0 = jnp.concatenate([Z.real, Z.imag, PL])
    f = jax.jit(outputs)
    y0 = np.asarray(f(v0))
    r = hb.check(hb.point(Z, PL, P, hb.U0), "the test network")
    c = np.asarray(r["u"][:7]) + 1j * np.asarray(r["u"][7:14])
    into = 0.5 * float(np.sum(np.abs(c) ** 2 * np.asarray(Z.real)))
    print(f"Operating point: drain efficiency {float(r['eta_d'])*100:.2f} %, gate swing +/-{float(r['amp']):.3f} V, drive {float(r['drive'])*1e3:.2f} mW, "
          f"cell {float(r['cell_mw']):.1f} mW; harmonic-balance residual {float(r['residual']):.1e} A")
    print(f"Power into the network at all harmonics {into*1e3:.2f} mW of {float(r['p_dc'])*1e3:.2f} mW DC (the rest is dissipated in the channel)")
    jr = np.asarray(jax.jit(jax.jacrev(outputs))(v0))
    jf = np.asarray(jax.jit(jax.jacfwd(outputs))(v0))
    step = np.where(np.arange(21) < 14, 1e-4 * np.maximum(1.0, np.abs(np.asarray(v0))), 1e-6 * np.abs(np.asarray(v0)))
    fd_ = np.zeros_like(jr)
    for j in range(21):
        e = np.zeros(21); e[j] = step[j]
        fd_[:, j] = (np.asarray(f(v0 + e)) - np.asarray(f(v0 - e))) / (2 * step[j])
    names = [f"Re Z{k}" for k in hb.KS] + [f"Im Z{k}" for k in hb.KS] + [f"PL{k}" for k in hb.KS]
    worst = 0.0
    print("Derivative: reverse mode / central difference, and the largest relative error (scaled by the row's largest entry)")
    for i, o in enumerate(OUT):
        scale = np.abs(fd_[i]).max()
        err = np.abs(jr[i] - fd_[i]).max() / scale
        errf = np.abs(jf[i] - jr[i]).max() / scale
        worst = max(worst, err, errf)
        big = np.argsort(-np.abs(fd_[i]))[:3]
        print(f"  {o:8s} " + ", ".join(f"{names[j]} {jr[i, j]:+.4g}/{fd_[i, j]:+.4g}" for j in big) + f";  error {err:.1e}, forward against reverse {errf:.1e}")
    ok = worst < 2e-3 and float(r["residual"]) < hb.TOL_A
    print(f"Whole test {time.time()-t0:.1f} s")
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    sys.exit(0 if ok else 2)
