"""Final stage: from the 21-port field solution of both stages (src/geometry/final_stage.py) to the quantities that are judged. Used by em.py, analyse.py,
lengths.py and calibrate.py.

Attached at the ports, which are all open in the field solution:
  capacitors  CH C2 C3 C4 CB CBY C_BLK C_BYP C_DEC C_IN: Murata's measured impedance (src/circuit/murata_caps.py) with its inductance lowered so that it is
              series_nh of src/em/cap0402/sheet.json at 1.83 GHz (that value makes the flat sheet on our laminate equal to the capacitor body fitted on
              Murata's fixture). Values: CH C2 C3 C4 CB C_BLK C_BYP from final_stage.field_parts() (the field step's choice), CBY, C_DEC, C_IN fixed.
              z_cap is a function of the value, differentiable in JAX (the field step's capacitor unknowns): a site of the fitted range (1.2 ... 5.1 pF,
              the values of src/em/cap0402/fit.json: CH C2 C3 C4) interpolates the measured resistance, inductance and measured-to-nominal capacitance
              linearly in the value between the two fitted neighbours, so that at a fitted value it is Murata's data exactly; the other sites (CB, CBY,
              C_BLK, C_BYP, C_IN, C_DEC) take the 47 pF part: its resistance and inductance, and its measured capacitance scaled to their value
              (46.96 pF measured for 47 pF; for the 100 nF X7R part an estimate). The amount taken off Murata's inductance, murata_nh - series_nh of sheet.json, is held at the site's value
              when the value moves: on the 0.4 x 0.4 mm sheets of CH, C2, C3 it is 0.1975, 0.1980 and 0.1976 nH for 3.0, 1.8 and 2.4 pF (the body is
              lifted by the same board difference whatever its fitted width); a new value is solved again by cap0402_sheet.py before its field run.
  resistors   R_BIAS 470 ohm, R_EN (value open, 04-DAT-1; start value in params/stage05.yaml): 0402 with L_RES in series over the sheet and C_RES across
              (estimates, not vendor data: about the series inductance the capacitor sites of the same body get over their sheets, and a typical
              terminal capacitance).
  feeds       VPA, VDD (+3.3 V RF), VG (VG_FINAL), TRIM (DRV_TRIM): the characteristic impedance of the feed trace on the laminate, so that where the model
              ends nothing is reflected (the feed continues on the board to a supply decoupled far away). SAW: 50 ohm, the SAW filter's port.
  P2          50 ohm, the antenna side.  RF_OUT  50 ohm: the reference of the GRF2013's data (gain, OP1dB, S-parameters measured into 50 ohm).
  G           the die's gate as the drain sees it: R_G and the die part of the source inductance to the intrinsic gate, whose voltage the drive holds
              (drain_hb: v_GS = V_B + A cos wt, no harmonics), so that a current the drain sends round the gate loop meets no gate capacitance.
  P1          the intrinsic drain: the die inductance L_DIE and the output capacitance C_OUT (epc2038_sizing.py).
Source inductance. drain_hb.L_S = 0.25 nH is an estimate of the whole common source path (bumps, pads, four vias). The field holds its board part: source
lands, tabs, pads, vias and the ground plane are shared by the loops of G and P1 (both ports are referenced to the source lands), so they appear as the
mutual impedance Z(G, P1) of the field. Only the die part stays lumped: L_S_DIE = L_DIE / 2 = 0.075 nH, the source half of the die's drain-source loop
inductance L_DIE (die metal and bumps: the port sheets lie in the plane of the lands, so the bumps are not in the field). It is counted once: the die's
drain branch carries L_DIE - L_S_DIE and its common source branch L_S_DIE, so the drain loop keeps L_DIE (quantities_j, as before) and the gate loop
gets L_S_DIE with the drain current through it. In input_stage.py the whole L_S acts as the resistance r_ls; here that resistance comes from L_S_DIE and
from the field's mutual term, and the reactance of the source path, which input_stage.py leaves out, is counted in the gate loop.
drain_hb's own drive figure (whole L_S, the assumed 0.3 dB match loss, the 470 ohm feed) is reported only; the drive that is judged is the field's:
input_j's drive margin against the GRF2013's OP1dB at 3.3 V; battery_to_rf reports the drive input_j gives beside SYS-3.

Quantities:
  stage 05     two_port: ABCD from P1 to P2 with every other port terminated as above (G by z_gate, RF_OUT by 50 ohm); then quantities_j, metrics,
               band_metrics as for the stage alone.
  input stage  input_j: the GRF2013 output (RF_OUT) driving the network with the die at G. The drain current is the dependent source I_D = beta I_G,
               beta = |I_1| / (j w q1) (the drain current's fundamental in phase with the gate charge q1, from a drive case of final_stage_drive.json).
               |Gamma| against 50 ohm at RF_OUT; match loss = P_in / (P_gate + P_R_BIAS), P_gate the power into the gate's effective load
               Z_die + beta Z(G, P1) (R_G and the resistance of the source inductance, as input_stage.py counts them); drive = P_in for the gate current
               w q1 of the case; margin = input_stage.op1 at the case's quiescent current minus the drive [dB].
  efficiency   battery_to_rf: SYS-3 of a drain_hb operating point (the driver at the design's quiescent current), and the drive input_j gives for it.
  stability    stability_j: the die's small-signal model at a bias point (g_m, g_ds; C_GS, C_GD, C_DS from the datasheet at V_PA; R_G, L_S_DIE,
               L_DIE - L_S_DIE) placed at G and P1; the two-port from RF_OUT to P2 with every other port terminated; Rollett's K and Edwards-Sinsky mu
               (mu > 1: unconditionally stable for any passive source at RF_OUT and load at P2), and its input reflection S11. Judged in the stage's own
               terminations: 50 ohm at P2 and the GRF2013 at RF_OUT, by the loop of the driver's output and the final's input, |S22_GRF| |S11| < 1
               (grf_s22_max), and by the driver loaded by the final, |Gamma_in| of the GRF2013 < 1 (grf_gamma_in); mu is reported beside them.
               The ports' view does not show a loop closed inside the final alone (gate network, die and drain network) whose mode does not reach
               RF_OUT or P2; that needs a check of the determinant of the whole network (normalised determinant function), not made here.
"""
import functools, json, math, os, sys
import numpy as np
import jax
import jax.numpy as jnp
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../../../geometry"))
import final_stage as g
os.chdir(os.path.join(g.ROOT, "prototypes")); sys.path.insert(0, ".")
os.makedirs("results/.jax_cache", exist_ok=True)                    # the design programs' compile cache (a relative path, written from here on): the
#                                                                    field step's compiled model is kept on disk (src/CLAUDE.md rule 1)
jax.config.update("jax_enable_x64", True)
import output_network_printed as net
import input_stage as inp
import drain_hb as hb
import efficiency_budget as eb
import epc2038_iv as iv
from epc2038_sizing import R_L, C_OUT, L_DIE, L_BOARD, V_PA_NOM
PORTS = g.PORTS                                                      # P1, P2, G, RF_OUT, the parts, the feeds
IP = {n: i for i, n in enumerate(PORTS)}
RES = json.load(open(os.path.join(g.ROOT, g.PAR["network"])))
VAL = RES["values"]
INP = json.load(open("results/input_stage.json"))["B"]["values"]
SITES = dict(**g.field_parts(), CBY=g.PAR["bypass_pF"], C_DEC=inp.C_DEC_PF, C_IN=g.PAR["c_in_pF"])
RESISTORS = dict(R_BIAS=inp.R_BIAS, R_EN=g.PAR["r_en_ohm"])
L_RES, C_RES = 0.15e-9, 0.05e-12                                     # 0402 resistor: series inductance over its sheet, capacitance across (estimates)
FEED_W = {n: f[2] for n, f in g.layout()["feeds"].items()}           # width of each continued feed [mm]
MUR = json.load(open("data/murata_gjm1555.json"))["parts"]
SHEET = json.load(open(os.path.join(g.ROOT, "em/cap0402/sheet.json")))["sites"]
FITTED = sorted(float(k) for k in json.load(open(os.path.join(g.ROOT, "em/cap0402/fit.json")))["parts"] if k != "47")    # pF: 1.2 ... 5.1, the stock of
#                                                                    stage 05's small capacitors (output_network_printed.E24S, Murata data, in stock)
F0, Z2_LIMIT = net.F0, net.Z2_MAX * R_L
CHANNELS = net.CHANNELS                                              # 915, 902, 928 MHz: the harmonics are judged on all three
L_S_DIE = L_DIE / 2                                                  # die part of the common source inductance (see the docstring)
C_IN_GATE = inp.GATE["c_in"]                                         # gate capacitance of the design point (results/final_stage_drive.json)


@functools.lru_cache(None)
def murata_at(f):
    """Murata's parts at f [Hz]: for each fitted value (FITTED) and the 47 pF part, resistance [ohm], inductance [H] (the measured reactance less that of
    the measured capacitance, interpolated in frequency: resistance and inductance, not the reactance itself) and measured over nominal capacitance."""
    out = []
    for v in FITTED + [47.0]:
        m = MUR[f"{v:g}"]
        fr = np.array(m["f_hz"]); wr = 2 * math.pi * fr
        ind = (np.array(m["x_ohm"]) + 1 / (wr * m["c_pf"] * 1e-12)) / wr
        out.append((np.interp(f, fr, m["r_ohm"]), np.interp(f, fr, ind), m["c_pf"] / v))
    return tuple(np.array(q) for q in zip(*out))


def z_cap(n, f, c=None):
    """Impedance attached to capacitor site n at f [Hz] for the value c [pF] (SITES[n] if None; a JAX value is differentiated). The site's series
    inductance comes from src/em/cap0402/sheet.json: a site without it stops the run. The model (fitted range or 47 pF body) is the site's, from SITES[n]."""
    if n not in SHEET:
        sys.exit(f"src/em/cap0402/sheet.json has no series inductance for the capacitor site {n}: run src/em/cap0402_sheet.py first")
    c = SITES[n] if c is None else c
    r, ind, ratio = murata_at(float(f))
    if SITES[n] <= FITTED[-1]:
        val = jnp.asarray(FITTED)
        r, ind, cap = jnp.interp(c, val, r[:-1]), jnp.interp(c, val, ind[:-1]), c * jnp.interp(c, val, ratio[:-1])
    else:
        r, ind, cap = r[-1], ind[-1], c * ratio[-1]
    w = 2 * math.pi * f
    off = (SHEET[n]["murata_nh"] - SHEET[n]["series_nh"]) * 1e-9
    return r + 1j * (w * (ind - off) - 1 / (w * cap * 1e-12))


def z_res(n, f):
    w = 2 * math.pi * f
    return 1 / (1 / (RESISTORS[n] + 1j * w * L_RES) + 1j * w * C_RES)


def z_feed(n):
    """Termination of a DC feed: 50 ohm for the SAW, else the characteristic impedance of the feed trace (Hammerstad-Jensen, input_stage.hj)."""
    return 50.0 if n == "SAW" else float(inp.hj(FEED_W[n] * 1e-3)[0])


def z_gate(f):
    """The die's gate as the termination of G in the drain's view: R_G and L_S_DIE to the intrinsic gate, which the drive holds."""
    w = 2 * math.pi * f
    return hb.R_G + 1j * w * L_S_DIE


def z_term(n, f):
    """What is attached at port n (every port except P1 and P2) at f [Hz]."""
    if n == "G":
        return z_gate(f)
    if n == "RF_OUT":
        return 50.0 + 0j
    if n in SITES:
        return z_cap(n, f)
    if n in RESISTORS:
        return z_res(n, f)
    return z_feed(n) + 0j


def terms(f):
    """The terminations of PORTS[2:] at f [Hz]."""
    return np.array([complex(z_term(n, f)) for n in PORTS[2:]])


def two_port(z, f, zc=None):
    """ABCD from P1 to P2 from the 21-port impedance matrix z at f [Hz], every other port terminated (terms(f), or the impedances zc in their place).
    In JAX: the same function serves the reports and the differentiated model of the field step (lengths.py)."""
    zc = jnp.asarray(terms(f) if zc is None else zc)
    y = jnp.linalg.inv(jnp.asarray(z))
    yt = y[:2, :2] - y[:2, 2:] @ jnp.linalg.solve(y[2:, 2:] + jnp.diag(1 / zc), y[2:, :2])
    return -yt[1, 1] / yt[1, 0], -1 / yt[1, 0], -(yt[0, 0] * yt[1, 1] - yt[0, 1] * yt[1, 0]) / yt[1, 0], -yt[0, 0] / yt[1, 0]


def circuit(f):
    """The same two-port from the circuit model of output_network_printed.py."""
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


# ---------------------------------------------------------------- input stage
def case_of(r):
    """Drive case of final_stage_drive.json (a typical-part operating point at 915 MHz): its gate capacitance c_in [F], gate charge q1 [C] (c_in times
    the swing, as input_stage.gate_of reads it) and the drain current's fundamental |I_1| [A] (from its P_LS = w L_S |I_1| w q1 / 2 with drain_hb.L_S)."""
    w = 2 * math.pi * F0
    q1 = r["c_in"] * r["amp"]
    return dict(c_in=r["c_in"], q1=q1, i1=2 * r["p_ls"] / (w * w * hb.L_S * q1))


CASES = [(label, case_of(r)) for label, r in inp.drive_cases()]       # design point first, the hot case with V_PA low last (input_stage.I_DRV_MA)


def input_j(z, f, zc, c_in, q1, i1):
    """Input stage at f [Hz] from the 21-port z with the terminations zc of PORTS[2:] (the entries of G and RF_OUT are not used: the die and the source
    take their place) and a drive case (case_of: c_in, q1, i1). Returns |Gamma| at RF_OUT against 50 ohm, Z_in [ohm], match loss [dB], the drive for the case's gate
    current w q1 [W], and |I_G| per ampere at RF_OUT. JAX."""
    w = 2 * jnp.pi * f
    beta = i1 / (1j * w * q1)                                          # I_D / I_G: the drain current in phase with the gate charge
    zd = hb.R_G + 1 / (1j * w * c_in) + 1j * w * L_S_DIE * (1 + beta)
    z, zc = jnp.asarray(z), jnp.asarray(zc)
    n = z.shape[0]
    iD, iP2, iG, iR, iRB = IP["P1"], IP["P2"], IP["G"], IP["RF_OUT"], IP["R_BIAS"]
    e = jnp.eye(n, dtype=complex)
    a = z + jnp.diag(jnp.concatenate([jnp.array([0.0, 50.0, 0.0, 0.0], complex), zc[2:]]))    # rows of the terminated ports: V + z_t I = 0
    # driven: 1 A into RF_OUT, the die at G (V_G = -Z_die I_G), the drain current tied to the gate's
    m1 = a.at[iG, iG].add(zd).at[iR].set(e[iR]).at[iD].set(e[iD] - beta * e[iG])
    cur = jnp.linalg.solve(m1, e[iR])
    zin = (z @ cur)[iR]
    # the transfer from the drain to the gate, RF_OUT and G open: the drain current's share of the gate's load
    m2 = a.at[iR].set(e[iR]).at[iG].set(e[iG]).at[iD].set(e[iD])
    zgd = (z @ jnp.linalg.solve(m2, e[iD]))[iG]
    ig = jnp.abs(cur[iG])
    p_in = 0.5 * jnp.real(zin)
    p_gate = 0.5 * ig ** 2 * jnp.real(zd + beta * zgd)
    p_rb = 0.5 * jnp.real(zc[iRB - 2]) * jnp.abs(cur[iRB]) ** 2
    return jnp.abs((zin - 50) / (zin + 50)), zin, 10 * jnp.log10(p_in / (p_gate + p_rb)), p_in * (w * q1) ** 2 / ig ** 2, ig


def battery_to_rf(z, f, zc, p_dc, p_load, q1, amp, p_ls):
    """Battery-to-RF efficiency (PRD 00, SYS-3) of a drain_hb operating point at f [Hz] (its DC power, load power, gate charge q1, gate swing amp and
    P_LS): load power over the drain's DC power through the VRM read at 3.7 V plus the overhead of efficiency_budget.py with the GRF2013 at the design's
    quiescent current (class A: its DC power does not follow the drive); and the drive the field's input network takes for that gate charge and drain
    current (input_j) [W], reported. JAX."""
    w = 2 * jnp.pi * f
    drive = input_j(z, f, zc, q1 / amp, q1, 2 * p_ls / (w * w * hb.L_S * q1))[3]
    return p_load / (p_dc / hb.ETA_VRM + eb.overhead_mw(eb.I_DRV_MA) * 1e-3), drive


def input_rows(z_at, zc_at):
    """Acceptance rows of the input stage; z_at(f), zc_at(f) give the 21-port and its terminations. |Gamma| (a condition: the GRF2013's data are into
    50 ohm, no load pull) and match loss (information) on the three channels with the design point's case (as input_stage.py), the drive margin at F0
    for the first and the last case (input_stage.I_DRV_MA). name -> (value, limit, kind)."""
    rows = {}
    for c in CHANNELS:
        gm, zin, loss, _, _ = input_j(z_at(c), c, zc_at(c), **CASES[0][1])
        rows[f"|Gamma| at RF_OUT, {c / 1e6:.0f} MHz"] = (float(gm), inp.GAMMA_MAX, "max")
        rows[f"match loss, {c / 1e6:.0f} MHz"] = (float(loss), inp.LOSS_LIMIT_DB, "info")
    for (label, cs), i_ma in zip((CASES[0], CASES[-1]), inp.I_DRV_MA):
        drive = float(input_j(z_at(F0), F0, zc_at(F0), **cs)[3])
        rows[f"drive margin, {label} ({i_ma:.0f} mA)"] = (inp.op1(i_ma) - 10 * math.log10(drive * 1e3), 0.0, "min")
    return rows


# ---------------------------------------------------------------- stability
_VD = np.array(iv.D["fig5a_capacitance"]["vds_V"])
C_DIE = {k: float(np.interp(V_PA_NOM, _VD, np.array(iv.D["fig5a_capacitance"][k + "_pF"]))) * 1e-12 for k in ("ciss", "coss", "crss")}
C_GS, C_GD, C_DS = C_DIE["ciss"] - C_DIE["crss"], C_DIE["crss"], C_DIE["coss"] - C_DIE["crss"]     # small-signal, datasheet Figure 5a at V_PA


def bias_point():
    """g_m, g_ds [S] at the quiescent point: V_GS for drain_hb.I_DQ at 25 C, V_PA nominal (the per-unit bias calibration)."""
    vb = hb.bias()
    return float(jax.grad(lambda v: hb.i_d(v, V_PA_NOM, 25.0))(vb)), float(jax.grad(lambda v: hb.i_d(vb, v, 25.0))(V_PA_NOM))


def load_line_point(op, z):
    """g_m, g_ds [S] at the instant of the largest g_m on a solved load line (drain_hb.point's operating point op for the impedances z at the intrinsic
    drain, f0 ... 7f0, typical part at the design point)."""
    p = hb.params()
    c, vgs, vds, i = hb._waves(jnp.asarray(op["u"]), jnp.real(jnp.asarray(z)), jnp.imag(jnp.asarray(z)), p)
    gm = jax.vmap(jax.grad(lambda a, b, t: hb.i_d(a, b, t), argnums=0), in_axes=(0, 0, None))(vgs, vds, op["tj"])
    k = int(jnp.argmax(gm))
    return float(gm[k]), float(jax.grad(lambda b: hb.i_d(vgs[k], b, op["tj"]))(vds[k]))


def die_y(f, gm, gds):
    """2 x 2 admittance of the die at the port terminals (G, P1), both against the source lands. Nodes: gate land, drain land, g', d', s'.
    R_G gate land - g'; L_DIE - L_S_DIE drain land - d'; L_S_DIE s' - source lands; C_GS g' - s'; C_GD g' - d'; C_DS and g_ds d' - s'; g_m (v_g' - v_s')
    from d' to s'."""
    w = 2 * jnp.pi * f
    y = jnp.zeros((5, 5), complex)

    def br(y, a, b, adm):
        y = y.at[a, a].add(adm)
        if b is None:
            return y
        return y.at[b, b].add(adm).at[a, b].add(-adm).at[b, a].add(-adm)
    y = br(y, 0, 2, 1 / hb.R_G)
    y = br(y, 1, 3, 1 / (1j * w * (L_DIE - L_S_DIE)))
    y = br(y, 4, None, 1 / (1j * w * L_S_DIE))
    y = br(y, 2, 4, 1j * w * C_GS)
    y = br(y, 2, 3, 1j * w * C_GD)
    y = br(y, 3, 4, 1j * w * C_DS + gds)
    y = y.at[3, 2].add(gm).at[3, 4].add(-gm).at[4, 2].add(-gm).at[4, 4].add(gm)
    return y[:2, :2] - y[:2, 2:] @ jnp.linalg.solve(y[2:, 2:], y[2:, :2])


def stability_j(z, f, zc, gm, gds):
    """Two-port from RF_OUT (port 1) to P2 (port 2) with the die at G and P1 and every other port terminated by zc (PORTS[2:]; the entries of G and RF_OUT
    are not used). Returns mu (Edwards-Sinsky, source side), mu' (load side), Rollett's K, |Delta| and S11 (the load the GRF2013 sees). JAX."""
    zc = jnp.asarray(zc)
    y = jnp.linalg.inv(jnp.asarray(z))
    y4 = y[:4, :4] - y[:4, 4:] @ jnp.linalg.solve(y[4:, 4:] + jnp.diag(1 / zc[2:]), y[4:, :4])       # P1, P2, G, RF_OUT
    gd = jnp.array([IP["G"], IP["P1"]])
    y4 = y4.at[jnp.ix_(gd, gd)].add(die_y(f, gm, gds))
    o = jnp.array([IP["RF_OUT"], IP["P2"]])
    y2 = y4[jnp.ix_(o, o)] - y4[jnp.ix_(o, gd)] @ jnp.linalg.solve(y4[jnp.ix_(gd, gd)], y4[jnp.ix_(gd, o)])
    e = jnp.eye(2)
    s = (e - 50 * y2) @ jnp.linalg.inv(e + 50 * y2)
    s11, s12, s21, s22 = s[0, 0], s[0, 1], s[1, 0], s[1, 1]
    det = s11 * s22 - s12 * s21
    mu = (1 - jnp.abs(s11) ** 2) / (jnp.abs(s22 - det * jnp.conj(s11)) + jnp.abs(s12 * s21))
    mu2 = (1 - jnp.abs(s22) ** 2) / (jnp.abs(s11 - det * jnp.conj(s22)) + jnp.abs(s12 * s21))
    k = (1 - jnp.abs(s11) ** 2 - jnp.abs(s22) ** 2 + jnp.abs(det) ** 2) / (2 * jnp.abs(s12 * s21))
    return mu, mu2, k, jnp.abs(det), s11


GRF = json.load(open("data/grf2013_spars_3v3.json"))["sets"]


def grf_s(f):
    """The GRF2013's measured S-parameters (3.3 V, data/grf2013_spars_3v3.json) at f [Hz], interpolated in frequency: bias set -> (S11, S21, S12, S22)."""
    out = {}
    for k, sset in GRF.items():
        fr, ri = np.array(sset["f_Hz"]), np.array(sset["ri"])
        out[k] = [np.interp(f, fr, ri[:, 2 * i]) + 1j * np.interp(f, fr, ri[:, 2 * i + 1]) for i in range(4)]
    return out


def grf_gamma_in(f, s11_load):
    """|Gamma_in| of the GRF2013 with the final's input reflection s11_load as its load: the largest of the four bias sets, at each f [Hz]."""
    worst = np.zeros(len(f))
    for s11, s21, s12, s22 in grf_s(f).values():
        worst = np.maximum(worst, np.abs(s11 + s12 * s21 * s11_load / (1 - s22 * s11_load)))
    return worst


def grf_s22_max(f):
    """The largest |S22| of the GRF2013 over its bias sets at f [Hz]: with a matched source (the SAW, 50 ohm) its output reflection. The loop of the
    driver's output and the final's input, |S22| |S11 of the final|, below 1 at every frequency keeps the cascade stable (no encirclement)."""
    return np.max([np.abs(q[3]) for q in grf_s(f).values()], axis=0)


def quasi_static(zs, fs, f):
    """The field's impedance matrices below the lowest solved frequency: each entry as A / (j w) + B + j w C (the quasi-static form of a structure much
    smaller than the wavelength: capacitance between conductors, resistance, inductance), fitted exactly through the three lowest solved frequencies fs."""
    w = 2 * np.pi * np.asarray(fs)
    m = np.stack([1 / (1j * w), np.ones(3), 1j * w], axis=1)
    coef = np.linalg.solve(m, np.asarray(zs).reshape(3, -1))
    wf = 2 * np.pi * f
    return (np.array([1 / (1j * wf), 1.0, 1j * wf]) @ coef).reshape(np.asarray(zs).shape[1:])


# ---------------------------------------------------------------- goals of the adaption
# Tolerances: Z at the intrinsic drain and the transfer drain -> load, relative; at 2f at least a tenth of the limit of |Z|. At f0 also Z at the intrinsic
# gate and at RF_OUT (relative) and the transfer from the drain to the gate (relative, at least GD_FLOOR ohm)
TOL = {1: 0.01, 2: 0.05, 3: 0.05}
TOL_IN, TOL_GD, GD_FLOOR = 0.01, 0.05, 0.05


def loaded(z, f):
    """Goals of the adaption at f [Hz] from the 21-port Z, every port terminated as in two_port (50 ohm at RF_OUT and P2, the parts) and the sources
    in parallel with what lies beside them. Currents into the ports for 1 A at the intrinsic drain (i; G held by z_gate, as the drain sees it), at the
    load (j), at the intrinsic gate (ig; its gate capacitance beside it) and at RF_OUT (ir); Z at the intrinsic drain, the transfer impedance to the
    load, Z at the intrinsic gate, at RF_OUT, and the transfer from the intrinsic drain to the gate port (the drain current's voltage in the gate loop).
    To first order their errors are i' dZ i, j' dZ i, ig' dZ ig, ir' dZ ir and ig' dZ i (a column of the inverse of either system, z being symmetric)."""
    w = 2j * math.pi * f
    cd, cg = 1 / (w * C_OUT), 1 / (w * C_IN_GATE)                     # what lies parallel to the sources at the intrinsic drain and gate
    t = terms(f)
    rhs = np.zeros((len(PORTS), 2), complex)
    rhs[0, 0], rhs[1, 1] = cd, 50.0
    i, j = np.linalg.solve(z + np.diag(np.r_[cd + w * L_DIE, 50.0, t]), rhs).T
    rhs[:] = 0
    rhs[2, 0], rhs[3, 1] = cg, 50.0
    a = z + np.diag(np.r_[cd + w * L_DIE, 50.0, cg + t[0], t[1:]])
    ig, ir = np.linalg.solve(a, rhs).T
    i2 = np.linalg.solve(a, np.eye(len(PORTS))[0] * cd)                 # the drain source in the gate's system: the transfer to the gate
    return dict(i=i, j=j, ig=ig, ir=ir, i2=i2, zi=cd * (1 - i[0]), t=-50.0 * i[1], zg=cg * (1 - ig[2]), zr=50.0 * (1 - ir[3]), tgd=-cg * i2[2])


def goal_values(q, f):
    """The goals' quantities at f: drain and load at every frequency; at f0 also gate, RF_OUT and drain-to-gate."""
    return np.array([q["zi"], q["t"]] + ([q["zg"], q["zr"], q["tgd"]] if round(f / F0) == 1 else []))


def tolerances(f, q):
    """Tolerances of goal_values(q, f)."""
    k = round(f / F0)
    out = [max(TOL[k] * abs(q["zi"]), 0.1 * Z2_LIMIT if k == 2 else 0), TOL[k] * abs(q["t"])]
    if k == 1:
        out += [TOL_IN * abs(q["zg"]), TOL_IN * abs(q["zr"]), max(TOL_GD * abs(q["tgd"]), GD_FLOOR)]
    return np.array(out)


def goal_pairs(q, f):
    """The current pairs (i, j) of goal_values(q, f), for fem.adapt's goals."""
    return [(q["i"], q["i"]), (q["i"], q["j"])] + ([(q["ig"], q["ig"]), (q["ir"], q["ir"]), (q["ig"], q["i2"])] if round(f / F0) == 1 else [])
