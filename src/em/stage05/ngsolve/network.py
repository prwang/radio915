"""Stage 05: from the 8-port field solution to the quantities of PRD 05 section 4.3. Used by em.py, analyse.py and lengths.py.

Capacitors: an equivalent circuit attached to the flat port sheet of each site: Murata's measured impedance (src/circuit/murata_caps.py) with
its inductance lowered so that it is series_nh of src/em/cap0402/sheet.json at 1.83 GHz. That value makes the sheet on our laminate equal to the
capacitor body fitted on Murata's fixture. The V_PA bypass has no part number yet: 100 pF with the resistance and inductance of the 47 pF part.
Planes: P1 is the drain land against the source lands; the intrinsic drain adds the die inductance L_DIE and the output capacitance C_OUT.
"""
import json, math, os, sys
import numpy as np
import jax
import jax.numpy as jnp
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../../../geometry"))
import stage05 as g
os.chdir(os.path.join(g.ROOT, "prototypes")); sys.path.insert(0, ".")
import output_network_printed as net
from epc2038_sizing import R_L, C_OUT, L_DIE, L_BOARD
PORTS = ["P1", "P2", "CH", "C2", "C3", "C4", "CB", "CBY"]
RES = json.load(open(os.path.join(g.ROOT, g.PAR["network"])))
VAL = RES["values"]
SITES = dict(CH=VAL["CH_pF"], C2=VAL["C2_pF"], C3=VAL["C3_pF"], C4=VAL["C4_pF"], CB=VAL["CB_pF"], CBY=g.PAR["bypass_pF"])
MUR = json.load(open("data/murata_gjm1555.json"))["parts"]
SHEET = json.load(open(os.path.join(g.ROOT, "em/cap0402/sheet.json")))["sites"]
F0, Z2_LIMIT = net.F0, net.Z2_MAX * R_L
CHANNELS = net.CHANNELS                                              # 915, 902, 928 MHz: the harmonics are judged on all three


def z_cap(n, f):
    """Impedance attached to site n at f [Hz]."""
    c, w = SITES[n], 2 * math.pi * f
    m = MUR[f"{c:g}" if f"{c:g}" in MUR else "47"]
    fr = np.array(m["f_hz"]); wr = 2 * math.pi * fr                    # interpolate resistance and inductance, not the reactance itself
    ind = (np.array(m["x_ohm"]) + 1 / (wr * m["c_pf"] * 1e-12)) / wr
    cap = m["c_pf"] if f"{c:g}" in MUR else c
    off = (SHEET[n]["murata_nh"] - SHEET[n]["series_nh"]) * 1e-9
    return np.interp(f, fr, m["r_ohm"]) + 1j * (w * (np.interp(f, fr, ind) - off) - 1 / (w * cap * 1e-12))


def two_port(z, f, zc=None):
    """ABCD from P1 to P2 from the 8-port impedance matrix z at f [Hz], capacitors attached (or the impedances zc in their place).
    In JAX: the same function serves the reports and the differentiated model of the field step (lengths.py)."""
    zc = jnp.asarray([z_cap(n, f) for n in PORTS[2:]] if zc is None else zc)
    y = jnp.linalg.inv(jnp.asarray(z))
    yt = y[:2, :2] - y[:2, 2:] @ jnp.linalg.solve(y[2:, 2:] + jnp.diag(1 / zc), y[2:, :2])
    return -yt[1, 1] / yt[1, 0], -1 / yt[1, 0], -(yt[0, 0] * yt[1, 1] - yt[0, 1] * yt[1, 0]) / yt[1, 0], -yt[0, 0] / yt[1, 0]


def circuit(f):
    """The same two-port from the circuit model of output_network_printed.py."""
    import jax.numpy as jnp
    a, b, c, d = (np.asarray(q) for q in net.network(jnp.array([VAL[n] for n in net.NAMES]), jnp.asarray(RES["calibration"]), net.KL0, net.TOL0, jnp.asarray(f)))
    zs = 2j * np.pi * np.asarray(f) * L_BOARD
    return [(a[i] + zs[i] * c[i], b[i] + zs[i] * d[i], c[i], d[i]) for i in range(len(f))]


def s_of(m):
    a, b, c, d = m
    n = a + b / 50 + c * 50 + d
    return np.array([[a + b / 50 - c * 50 - d, 2 * (a * d - b * c)], [2, -a + b / 50 - c * 50 + d]]) / n


def quantities_j(m, f):
    """Z at P1 with 50 ohm at P2, Z at the intrinsic drain, loss [dB], power at the 50 ohm load per ampere squared of drain current [W/A^2] (JAX)."""
    a, b, c, d = m
    w = 2 * jnp.pi * f
    zp = (a * 50 + b) / (c * 50 + d)
    vi = 1 / (1j * w * C_OUT + 1 / (1j * w * L_DIE + zp))
    pl = jnp.abs(vi * zp / (1j * w * L_DIE + zp) / (a + b / 50)) ** 2 / 100
    return zp, vi, 10 * jnp.log10(jnp.real((a + b / 50) * jnp.conj(c + d / 50)) * 50), pl


def quantities(m, f):
    """quantities_j as Python numbers, for the reports."""
    zp, vi, loss, pl = quantities_j(m, f)
    return complex(zp), complex(vi), float(loss), float(pl)


def metrics(q):
    """q: {harmonic number: quantities}. Conditions of the design: name -> (value, limit, unit)."""
    vi = {k: v[1] for k, v in q.items()}
    out = {"reflection": (abs((vi[1] - R_L) / (vi[1] + R_L)), net.G_MAX, ""), "Z2f": (abs(vi[2]), net.Z2_MAX * R_L, "ohm, at most"),
           "Z3f": (abs(vi[3]), net.Z3_MIN * R_L, "ohm, at least"), "loss": (q[1][2], net.LOSS_DB, "dB")}
    for k, r, lim in net.LIMITS:
        clamp = min(1.0, abs(vi[1]) / 3 / (r * abs(vi[k])))
        out[f"{k}f"] = (20 * math.log10(r * clamp) + 10 * math.log10(q[k][3] / q[1][3]), lim, "dBc")
    return out


def band_metrics(qc):
    """qc: {channel frequency: {harmonic number: quantities}}. The conditions of metrics() at 915 MHz, with every harmonic at its worst channel."""
    m = [metrics(qc[c]) for c in CHANNELS]
    return {k: ((max(q[k][0] for q in m),) + v[1:] if k[0].isdigit() else v) for k, v in m[0].items()}


# Tolerances of the adaption: Z at the intrinsic drain and the transfer drain -> load, relative; at 2f at least a tenth of the limit of |Z|
TOL = {1: 0.01, 2: 0.05, 3: 0.05}


def loaded(z, f):
    """Goals of the adaption at f [Hz] from the 8-port Z: currents into the ports for 1 A at the intrinsic drain (i) and at the load (j), capacitors, die
    and 50 ohm attached. Returns i, j, Z at the intrinsic drain and the transfer impedance. To first order their errors are i' dZ i and j' dZ i."""
    w = 2j * math.pi * f
    par = np.array([1 / (w * C_OUT), 50.0])                            # what lies parallel to the two sources
    d = np.diag(np.r_[par[0] + w * L_DIE, 50.0, [z_cap(n, f) for n in PORTS[2:]]])
    rhs = np.zeros((8, 2), complex)
    rhs[0, 0], rhs[1, 1] = par
    i, j = np.linalg.solve(z + d, rhs).T
    return i, j, par[0] * (1 - i[0]), -50.0 * i[1]


def tolerances(f, zi, t):
    k = round(f / F0)
    return max(TOL[k] * abs(zi), 0.1 * Z2_LIMIT if k == 2 else 0), TOL[k] * abs(t)
