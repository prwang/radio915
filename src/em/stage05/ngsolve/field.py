"""Field layer of the final stage (PRD 05 task 05-EM-2; input stage INPUT_STAGE.md): copper geometry in, multiport out. As in a parasitic extraction,
a port sits at every component site, and the result is the 21-port impedance matrix Z with its Jacobian dZ/dp in the geometric unknowns, stored per
geometry. Nothing of the design beyond the copper enters: no part value, die model, drive level or harmonic balance. Those are attached afterwards by
the post-processing layer (network.py: terminations and die; analyse.py: acceptance; lengths.py: the step), which reads the stored result in seconds.

Geometry: src/geometry/final_stage.py, layout() of the stored design (the layout programs' stored results plus the field trims) and solid(); 21 lumped
ports (P1 drain, G gate, P2 50 ohm edge, RF_OUT the GRF2013's output, one per part, one per DC feed at the edge of the board region), all open.
canonical() writes the geometry as integer nanometres (copper polygons, vias, port sheets with their directions, board region) with the stackup; its
hash is the geometry key. The key of every checkpoint (src/em/runs.py) is that hash, the solver and field code (function sources and the constants of
this file) and the mesh a step starts from: a part value, a drive level or a parameter of drain_hb.py changes no field key.

Steps, each a checkpoint of the runs database (src/CLAUDE.md rule 10):
1. Adaption (adapt()): the mesh is refined for port-level goals of the 21-port closed by a fixed reference termination set (REF, by port type: fixed
   numbers of this file, rounded from a die of the EPC2038's class and from typical parts; the design's part values and die model do not enter, and a
   change of REF is a change of the field code, which re-keys every field step): the S-parameters in that reference, written as impedances, of P1 (driven at an intrinsic drain node behind 0.15 nH with 3.8 pF across
   it) and its transmission to P2 at f0, 2f0 and 3f0 of 915 MHz, and at f0 also the reflections at G (driven at an intrinsic gate node behind 4.8 ohm
   and 0.075 nH, 8.9 pF across) and at RF_OUT and the transmission from P1 to G; each to a relative tolerance (TOL, TOL_IN, TOL_GD). References: P2,
   RF_OUT and SAW 50 ohm; the RF capacitor sites (CH C2 C3 C4) 2.2 pF, the blocking and bypass sites (CB CBY C_BLK C_BYP C_IN) 47 pF, C_DEC 100 nF,
   each with 0.1 ohm; the resistor sites 470 ohm; the DC feeds their trace's characteristic impedance (from its width). The adaption stops when the
   estimated remaining error of all twelve is within tolerance in two passes running, or after a pass above MAX_UNKNOWNS.
2. Solution and adjoint gradient at the 21 step frequencies (FREQ: f0 to 7f0 of the 902, 915 and 928 MHz channels): Z, and dZ/dp of every port pair
   for every unknown of NAMES (fem.shape_gradient: the port solutions are their own adjoints, no further solution). The unknowns' mesh motion: motion().
3. Gradient check: for each unknown the mesh moved by +-H at 1.83 GHz, central difference against the adjoint dZ (largest error over its size; below
   0.01 passes).
4. Frequency sweep on the final mesh at the rest of F_SWEEP: the lowest points carry the quasi-static extension of the stability check below them, the
   log grid the stability check itself.
5. The field result: one record keyed by the geometry key and the field code only, with the sweep, Z and dZ at FREQ, the check, the meshes, mesh
   statistics and the adaption history (with the 21-port Z at F_ADAPT of every pass). load() reads it for the post-processing, or stops if it is not
   stored.
Look at the pictures of render.py first. Run: nice -n 19 python3 field.py   (FEM: outside the 45 s limit of src/CLAUDE.md rule 1). Writes results/field.json.
"""
import hashlib, json, math, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "../.."), os.path.join(HERE, "../../../geometry")]
import ngsolve as ng
import fem
import runs
import final_stage as g
F_ADAPT, ORDER = [0.915, 1.83, 2.745], 3
CHANNELS = g.net.CHANNELS                                              # 915, 902, 928 MHz
FREQ = [c * k / 1e9 for c in CHANNELS for k in range(1, 8)]            # the step frequencies, channel by channel; FREQ[1] is 1.83 GHz
F_LOW = [0.1, 0.2, 0.3]                                                # GHz: the quasi-static extension below 0.1 GHz is fitted through these (network.quasi_static)
F_CHECK = 0.4                                                          # GHz: solved, and predicted by that extension: how far it holds
F_GRID = [round(0.5 * 10 ** (k / 24), 4) for k in range(28)]           # 0.5 to 6.5 GHz, 24 points a decade: the stability check (network.stability_j)
F_SWEEP = sorted(set(F_LOW + [F_CHECK] + F_GRID) | {round(f, 6) for f in FREQ})     # f0 to 7f0 of the three channels exactly: the traps are too sharp to interpolate
MAX_UNKNOWNS = 2.5e6                                                   # no further pass above this: a pass grows the mesh by up to 1.53 times, and MUMPS' own estimate
                                                                       # reaches fem.MEM_MB (45 GB) near 3.85 M unknowns (results/start_mesh.txt)
H = 0.0002                                                             # mm, the moves of the gradient check: the adapted mesh has slivers a micrometre thin far from
                                                                       # the copper; this keeps them above 0.8 of their volume
NAMES = {"lH_mm": "CH", "l1_mm": "T1", "l2_mm": "C2", "l3_mm": "C3", "l4_mm": "C4", "hF_mm": "LF height", "h2_mm": "L2 height", "h3_mm": "L3 height",
         "hD_mm": "L_D height", "lg_mm": "gate trace", "d1_mm": "T1 fold"}    # the geometric unknowns: the field trims of final_stage (S05_NAMES, INP_NAMES)
LOOP = {v: k for k, v in g.net.HEIGHT.items()}                                 # height name -> loop

# Reference terminations of the adaption, by port type: fixed and stated here; the design's part values and die model do not enter
REF = dict(drain_l=0.15e-9, drain_c=3.8e-12, gate_r=4.8, gate_l=0.075e-9, gate_c=8.9e-12, rf_ohm=50.0, rf_cap=2.2e-12, block_cap=47e-12, decoupling_cap=100e-9,
           cap_ohm=0.1, resistor_ohm=470.0)
KIND = {**{n: "rf" for n in ("P2", "RF_OUT", "SAW")}, **{n: "rf_cap" for n in ("CH", "C2", "C3", "C4")}, **{n: "block_cap" for n in ("CB", "CBY", "C_BLK", "C_BYP", "C_IN")},
        "C_DEC": "decoupling_cap", "R_BIAS": "resistor", "R_EN": "resistor", **{n: "feed" for n in ("VPA", "VDD", "VG", "TRIM")}}
# Tolerances, relative: the drain's reflection and its transmission to P2 at f0, 2f0, 3f0 (at 2f0 at least ZI_FLOOR ohm: the drain sees a near short
# there); at f0 the reflections at G and at RF_OUT, and the transmission from P1 to G (at least GD_FLOOR ohm)
TOL = {1: 0.01, 2: 0.05, 3: 0.05}
TOL_IN, TOL_GD, GD_FLOOR, ZI_FLOOR = 0.01, 0.05, 0.05, 0.5
CONSTANTS = (F_ADAPT, ORDER, MAX_UNKNOWNS, REF, KIND, TOL, TOL_IN, TOL_GD, GD_FLOOR, ZI_FLOOR, g.PORTS)


# ---------------------------------------------------------------- geometry
def canonical(lay):
    """The geometry as integer nanometres: copper polygons (rings normalised, polygons sorted), vias (sorted), port sheets with their directions in the
    order of the ports, the board region and the laminate's edge; and the stackup: everything the solid model and its mesh are made of."""
    import shapely
    nm = lambda a: np.rint(np.asarray(a, float) * 1e6).astype(np.int64)

    def poly(p):
        p = shapely.normalize(p)
        return [nm(np.asarray(r.coords)[:, :2]) for r in [p.exterior, *p.interiors]]
    copper = sorted((poly(p) for p in lay["copper"].geoms), key=lambda q: q[0].tobytes())
    ports = [(n, [(poly(p), np.rint(np.asarray(u) * 1e9).astype(np.int64)) for p, u, *_ in lay["ports"][n]]) for n in g.PORTS]
    stack = dict(h_sub=g.H_SUB, er=g.ER, tand=g.TAND, copper=g.PAR["copper_mm"], drill=g.PAR["via_drill_mm"])
    return dict(copper=copper, vias=nm(sorted(lay["vias"])), ports=ports, region={k: int(nm(v)) for k, v in lay["region"].items()}, x_edge=int(nm(lay["x_edge"])),
                stack=stack)


def geometry_key(lay):
    """Hash of canonical(lay): the identity of a geometry in the keys of the field steps."""
    h = hashlib.sha256()
    runs.digest(h, canonical(lay))
    return h.hexdigest()[:20]


def start_model(lay):
    """Start mesh of the geometry lay with no size limit except what the geometry forces, with area checks, as a fem.Model."""
    from netgen.occ import OCCGeometry
    shape, info = g.solid(lay)
    with ng.TaskManager():
        mesh = ng.Mesh(OCCGeometry(shape).GenerateMesh(maxh=15, grading=0.9, curvaturesafety=1.0, segmentsperedge=0.3))
    mesh.Curve(2)
    want = {n: sum(p.area if len(u) == 2 else w * l for p, u, w, l in v) for n, v in lay["ports"].items()}
    got = {n: ng.Integrate(1, mesh, ng.BND, definedon=mesh.Boundaries(n)) for n in want}
    # bare laminate surface: everything at z = 0 that is neither copper nor a port sheet
    flat = sum(p.area for v in lay["ports"].values() for p, u, *_ in v if len(u) == 2)
    want["bare laminate"] = (lay["x_edge"] - info["x0"]) * (info["y1"] - info["y0"]) - lay["copper"].area - flat
    got["bare laminate"] = ng.Integrate(ng.IfPos(1e-6 - ng.z * ng.z, 1, 0), mesh, ng.BND, definedon=mesh.Boundaries("interface"))
    bad = [n for n in want if abs(got[n] - want[n]) > (0.01 if n == "bare laminate" else 0.02 * want[n])]
    print(f"start mesh: {mesh.ne} tetrahedra; port and laminate areas " + ("PASS" if not bad else f"FAIL {[(n, got[n], want[n]) for n in bad]}"), flush=True)
    if bad:
        sys.exit(1)
    ports = {}
    for n, parts in lay["ports"].items():
        wt = sum(w for _, _, w, _ in parts)
        u0, u1 = parts[0][1], parts[-1][1]
        if len(u0) == 3:
            ports[n] = ng.CF((0, 0, 1 / wt))
        else:                                                         # P1 and G: two sheets mirrored in y, the first at y > 0
            ports[n] = ng.CF((u0[0] / wt, (ng.IfPos(ng.y, u0[1], u1[1]) if len(parts) > 1 else u0[1]) / wt, 0))
    assert list(ports) == g.PORTS
    return fem.Model(mesh, {"air": 1.0, "sub": g.ER * (1 - 1j * g.TAND)}, {"abc_air": 1.0, "abc_sub": g.ER}, "cu|gnd", ports)


# ---------------------------------------------------------------- goals of the adaption: the 21-port in the reference termination set
def feed_z0(lay):
    """Characteristic impedance of each DC feed trace on the laminate, from its width (Hammerstad-Jensen, input_stage.hj) [ohm]."""
    return {n: float(g.inp.hj(lay["feeds"][n][2] * 1e-3)[0]) for n, k in KIND.items() if k == "feed"}


def ref_terms(f, z0):
    """Reference terminations of PORTS[2:] at f [Hz] (G: the gate reference as the drain sees it; z0: feed_z0)."""
    w = 2j * math.pi * f
    z = {"rf": REF["rf_ohm"], "rf_cap": REF["cap_ohm"] + 1 / (w * REF["rf_cap"]), "block_cap": REF["cap_ohm"] + 1 / (w * REF["block_cap"]),
         "decoupling_cap": REF["cap_ohm"] + 1 / (w * REF["decoupling_cap"]), "resistor": REF["resistor_ohm"]}
    return np.array([REF["gate_r"] + w * REF["gate_l"] if n == "G" else z0[n] if KIND[n] == "feed" else z[KIND[n]] for n in g.PORTS[2:]], complex)


def loaded(z, f, t):
    """The goals' quantities at f [Hz] from the 21-port Z closed by the reference terminations t (ref_terms). Currents into the ports for 1 A at the
    intrinsic drain node (i; G held by its reference), at P2 (j), at the intrinsic gate node (ig) and at RF_OUT (ir); the impedance at the drain node,
    the transfer to P2, the impedance at the gate node, at RF_OUT, and the transfer from the drain node to the gate port: the S-parameters of the
    reference-terminated 21-port written as impedances. To first order their errors are i' dZ i, j' dZ i, ig' dZ ig, ir' dZ ir and ig' dZ i (a column
    of the inverse of either system, z being symmetric)."""
    w = 2j * math.pi * f
    cd, cg = 1 / (w * REF["drain_c"]), 1 / (w * REF["gate_c"])     # what lies parallel to the sources at the drain and gate nodes
    n = len(z)
    rhs = np.zeros((n, 2), complex)
    rhs[0, 0], rhs[1, 1] = cd, 50.0
    i, j = np.linalg.solve(z + np.diag(np.r_[cd + w * REF["drain_l"], 50.0, t]), rhs).T
    rhs[:] = 0
    rhs[2, 0], rhs[3, 1] = cg, 50.0
    a = z + np.diag(np.r_[cd + w * REF["drain_l"], 50.0, cg + t[0], t[1:]])
    ig, ir = np.linalg.solve(a, rhs).T
    i2 = np.linalg.solve(a, np.eye(n)[0] * cd)                         # the drain source in the gate's system: the transfer to the gate
    return dict(i=i, j=j, ig=ig, ir=ir, i2=i2, zi=cd * (1 - i[0]), t=-50.0 * i[1], zg=cg * (1 - ig[2]), zr=50.0 * (1 - ir[3]), tgd=-cg * i2[2])


def goal_values(q, f):
    """The goals' quantities at f: drain and transfer to P2 at every adaption frequency; at f0 also gate, RF_OUT and drain-to-gate."""
    return np.array([q["zi"], q["t"]] + ([q["zg"], q["zr"], q["tgd"]] if round(f / CHANNELS[0]) == 1 else []))


def tolerances(f, q):
    """Tolerances of goal_values(q, f)."""
    k = round(f / CHANNELS[0])
    out = [max(TOL[k] * abs(q["zi"]), ZI_FLOOR if k == 2 else 0), TOL[k] * abs(q["t"])]
    if k == 1:
        out += [TOL_IN * abs(q["zg"]), TOL_IN * abs(q["zr"]), max(TOL_GD * abs(q["tgd"]), GD_FLOOR)]
    return np.array(out)


def goal_pairs(q, f):
    """The current pairs (i, j) of goal_values(q, f), for fem.adapt's goals."""
    return [(q["i"], q["i"]), (q["i"], q["j"])] + ([(q["ig"], q["ig"]), (q["ir"], q["ir"]), (q["ig"], q["i2"])] if round(f / CHANNELS[0]) == 1 else [])


def goals(sol, z0):
    """The twelve goals of fem.adapt from a solution (feed references z0)."""
    out = []
    for q, f in enumerate(F_ADAPT):
        ld = loaded(sol.z[q], f * 1e9, ref_terms(f * 1e9, z0))
        out += [(q, i, j, t) for (i, j), t in zip(goal_pairs(ld, f * 1e9), tolerances(f * 1e9, ld))]
    return out


def adapt(m, lay, run, inputs):
    """Adaption for the twelve goals, their values in units of their tolerances at the first pass; each pass a checkpoint of run. Returns the history
    (with the 21-port Z at F_ADAPT of each pass) and whether it converged."""
    z0, z_all, unit = feed_z0(lay), [], []

    def quantity(sol):
        z_all.append(sol.z.copy())
        ld = [loaded(z, f * 1e9, ref_terms(f * 1e9, z0)) for z, f in zip(sol.z, F_ADAPT)]
        v = np.concatenate([goal_values(q, f * 1e9) for q, f in zip(ld, F_ADAPT)])
        unit.append(np.concatenate([tolerances(f * 1e9, q) for q, f in zip(ld, F_ADAPT)]))
        return v / unit[0]
    _, hist, ok = fem.adapt(m, F_ADAPT, quantity, 1.0, run, inputs, MESH_CODE, keep=dict(z_all=z_all, unit=unit), order=ORDER, goals=lambda s: goals(s, z0),
                            max_unknowns=MAX_UNKNOWNS, circles=[(x, y, g.PAR["via_drill_mm"] / 2) for x, y in lay["vias"]])
    for h, z in zip(hist, z_all):
        h["z"] = [[[c.real, c.imag] for c in q.ravel()] for q in z]
    return hist, ok


# ---------------------------------------------------------------- motion of the geometric unknowns
def motion(p, lay):
    """Velocity of each unknown at the points p (n x 3) [mm per mm]: name -> {axis: values}. Straight edges stay straight: each ramp depends on one
    coordinate inside the copper it stretches, and is constant over the copper it moves rigidly. CH, C2, C3, C4: the end of the tuning trace with its
    ground land and vias; T1: the bottom of its hairpin by half the change, the legs stretching; T1 fold at constant T1 length: the bottom of the hairpin
    down by the change and node A with all of stage 05 beyond it to -x by twice the change; a loop height: the far side of the loop and everything
    beyond it (a loop keeps its side along the axis); L_D height: its top bar, cold lead and the +3.3 V RF island with its bypasses, ground vias and
    feed (the left bar stretches); gate trace: the die and the whole of stage 05 to +x (the input stage stays: the same relative change as
    input_stage.drawn_b, which moves the input stage to -x)."""
    net, info = g.net, lay["region"]
    x, y, z = p.T
    ramp = lambda q, a, b: np.clip((q - a) / (b - a), 0, 1)
    up = 1 - ramp(z, 0.1, info["top"])                                  # dies out in the air above
    s, xe, mine, q = lay["shapes"], lay["x_edge"], lay["input"], lay["q"]
    pts, w = lay["paths"]["T1"]                                         # the hairpin's bottom moves down by half the change of length, its legs stretch
    x1, x2, dep = pts[1][0], pts[3][0], -pts[2][1]
    fan = net.T1_FAN - 0.03                                             # the window ends at the drain pad and at node A
    win = ramp(x, x1 - w / 2 - 0.03 - fan, x1 - w / 2 - 0.03) * (1 - ramp(x, x2 + w / 2 + 0.03, x2 + w / 2 + 0.03 + fan))
    field = {"l1_mm": (1, -0.5 * ramp(-y, w / 2 + 0.03, dep - w / 2 - 0.03) * (1 - ramp(-y, dep + w / 2 + 0.03, dep + w / 2 + 1.0)) * win * up)}
    below_t1 = dep + w / 2 + 0.2                                        # CH's motion starts below the hairpin
    # where the window of a tuning trace is zero again: 0.03 mm short of its neighbours in the band it moves (CH: the input stage's copper that lies as
    # low as CH moves, R_BIAS and the VG_FINAL feed, and the L2 loop; C2: the LF loop and the C3 land; C3, C4: the lands beside them)
    low = [gg.bounds[2] for gg, nt in mine.values() if gg.bounds[1] < -(net.VIA_Y2 + 0.3)] + [f.bounds[2] for f in lay["feed_shapes"].values() if f.bounds[2] < 0]
    land = lambda n, k: s[f"{n} ground land"].bounds[k]
    side = {"CH": (max(low) + 0.03, s["L2"].bounds[0] - 0.03), "C2": (s["LF"].bounds[2] + 0.03, land("C3", 0) - 0.03),
            "C3": (land("C2", 2) + 0.03, land("C4", 0) - 0.03), "C4": (land("C3", 2) + 0.03, lay["j1"]["J1 ground pad +y"].bounds[0] - 0.03)}
    reach = {"LF": (-1e9, land("C2", 0) - 0.03), "L2": (max(land("CH", 2), x2 + w / 2) + 0.03, s["L3"].bounds[0] - 0.03),       # a loop's window; L2's
             "L3": (s["L2"].bounds[2] + 0.03, 1e9)}                                                                                 # ends at T1's right leg too
    for h, k in LOOP.items():                                           # the far side of the loop moves away from the axis, the loop's sides stretch
        pts, w = lay["paths"][k]
        loop = pts[1:-1] if k == "LF" else pts[2:-2]
        xs, ys = [c[0] for c in loop], [c[1] for c in loop]
        near, sg = loop[0][1], (1 if k == "LF" else -1)
        far = max(ys) if k == "LF" else min(ys)
        u, length = sg * (y - near), abs(far - near)
        beyond = 1 - (ramp(y, far + w / 2 + 0.03, info["y1"]) if k == "LF" else ramp(-y, -far + w / 2 + 0.03, -info["y0"]))
        xl, xr = min(xs) - w / 2 - 0.03, max(xs) + w / 2 + 0.03
        fan = 0.4 + np.maximum(0, u - length)                           # 0.4 mm beside the loop (L2 to L3 0.53 mm); wider beyond it, where the board is empty,
        start = np.maximum(xl - fan, reach[k][0])                       # but never onto the neighbours' copper
        end = np.minimum(xr + fan, reach[k][1])
        if k == "LF":                                                   # the V_PA feed rises 0.43 mm left of LF to its top: the window stops 0.03 mm short of it
            start = np.maximum(start, s["V_PA feed"].bounds[0] + net.VPA_W + 0.03)
        win = ramp(x, start, xl) * (1 - ramp(x, xr, end))
        field[h] = (1, sg * ramp(u, w / 2 + 0.03, length - w / 2 - 0.03) * beyond * win * up)
    for nm, n in list(NAMES.items())[:5]:
        if n == "T1":
            continue
        a, b, c, d = s[f"{n} ground land"].bounds
        win = ramp(x, side[n][0], a - 0.03) * (1 - ramp(x, c + 0.03, side[n][1]))
        v = (ramp(y, 1.05, b - 0.03) * (1 - ramp(y, d + 0.03, info["y1"]))) if n != "CH" else -(ramp(-y, max(net.VIA_Y2 + 0.3, below_t1), -d - 0.03) * (1 - ramp(-y, -b + 0.03, -info["y0"])))
        field[nm] = (1, v * win * up)
    # L_D height: above its bottom bar and C_BLK's lands (y > 0.33 mm) the left bar stretches up to 0.03 mm below the top bar; the top bar, cold lead,
    # island, bypasses, ground land and +3.3 V RF feed move up as one, dying out above toward the board edge; to the right the motion ends 0.03 mm short
    # of the stage-05 V_PA riser (the 6 mil gap from the island)
    wd, xv = lay["input_values"]["wD_mm"], s["V_PA feed"].bounds[0]
    ytop = mine["bypass ground land"][0].bounds[3]
    lo_y = max(wd / 2, mine["C_BLK land D"][0].bounds[3]) + 0.03
    field["hD_mm"] = (1, ramp(y, lo_y, q["p"] - wd / 2 - 0.03) * (1 - ramp(y, ytop + 0.03, info["y1"])) * (1 - ramp(x, q["xr"] + 0.03, xv - 0.03)) * up)
    # gate trace: the die and the whole of stage 05 move to +x, the input stage stays. The ramp from a(y) to b(y) lies between the input stage's copper
    # (C_BLK, R_BIAS, the VG_FINAL feed, the island) and stage 05's (gate bump, source pads, CH, the V_PA feed), each 0.03 mm away; it dies out toward
    # the outer face on +x, beyond J1 (which moves with stage 05)
    src, srm, isl = s["source pad +y"].bounds, s["source pad -y"].bounds, mine["VDD island"][0].bounds
    blk, rbg, rbv = mine["C_BLK land G"][0].bounds, mine["R_BIAS land G"][0].bounds, mine["R_BIAS land VG"][0].bounds
    reach = g.B + g.PAR["bump_pad_mm"] / math.sqrt(2)                   # the bump lands reach this far from the die centre
    b_g, b_s, b_ch, b_v = -reach - 0.03, src[0] - 0.03, s["CH ground land"].bounds[0] - 0.03, xv - 0.03
    yk = [info["y0"], rbv[1] - 0.03, srm[1] - 0.03, srm[3] + 0.03, -reach, reach, src[1] - 0.03, s["V_PA island"].bounds[1] + 0.03, s["V_PA feed"].bounds[1] - 0.03, info["y1"]]
    bk = [b_ch, b_ch, b_s, b_s, b_g, b_g, b_s, b_s, b_v, b_v]           # right end: stage 05's copper (CH below the -y source pad, the V_PA feed above its island)
    ak_y = [info["y0"], -0.55 + 0.03, blk[1] - 0.03, blk[3] + 0.03, 0.5, info["y1"]]
    ak = [rbg[2] + 0.03, rbg[2] + 0.03, blk[2] + 0.03, blk[2] + 0.03, isl[2] + 0.03, isl[2] + 0.03]       # left end: R_BIAS (its wide land ends at y -0.55,
    #                                                                   input_stage.build_b), C_BLK, then the island
    a_, b_ = np.interp(y, ak_y, ak), np.interp(y, yk, bk)
    field["lg_mm"] = (0, ramp(x, a_, b_) * (1 - ramp(x, lay["x_cu"] + 1.0, info["x1"])) * up)
    # T1 fold at constant length: the hairpin's bottom moves down by the change (its legs stretch, in the window of the T1 length), node A and everything
    # of stage 05 beyond it move to -x by twice the change (the bottom run shortens: the ramp lies inside it, 0.03 mm from the legs; above and below the
    # run the band x1 + w/2 ... x2 - w/2 is empty board, between the LF loop and the C2 land, the CH land and L2), dying out beyond J1
    w1 = lay["paths"]["T1"][1]
    fold_x = -2 * ramp(x, x1 + w1 / 2 + 0.03, x2 - w1 / 2 - 0.03) * (1 - ramp(x, lay["x_cu"] + 1.0, info["x1"])) * up
    field["d1_mm"] = {0: fold_x, 1: 2 * field["l1_mm"][1]}
    return {n: (field[n] if isinstance(field[n], dict) else {field[n][0]: field[n][1]}) for n in NAMES}


def velocities(mesh, comps):
    """One VectorH1 field per unknown on mesh from the velocity values at its points (comps: name -> {axis: values}, as motion() gives them)."""
    out = []
    for comp in comps.values():
        v = ng.GridFunction(ng.VectorH1(mesh, order=1, autoupdate=False), autoupdate=False)
        v.vec[:] = 0
        for ax, val in comp.items():
            v.components[ax].vec.FV().NumPy()[:] = val
        out.append(v)
    return out


# ---------------------------------------------------------------- the field result of one geometry
def result(program, code, inputs, build, adapt_mesh, motion_at, f_step, f_sweep, f_check, order=ORDER, h=H):
    """The field result of one geometry: read back if stored, else computed in checkpoints of the runs database. code, inputs: what the geometry and
    the method are made of (inputs holds the geometry key). build() -> fem.Model on the start mesh; adapt_mesh(m, run) -> (history, converged), with
    m.mesh adapted; motion_at(points) -> name -> {axis: velocity values}. On the adapted mesh: Z and the adjoint dZ/dp at f_step (fields kept), the
    gradient check at the frequency of f_step nearest f_check by the mesh moved by +-h, Z at the rest of f_sweep. Returns the record (runs.Result)."""
    run = runs.Run(program)

    def compute():
        t0 = time.time()
        m = build()
        start = m.mesh
        hist, ok = adapt_mesh(m, run)
        comps = motion_at(np.array([q.p for q in m.mesh.ngmesh.Points()]))
        vel = velocities(m.mesh, comps)
        base = dict(inputs, mesh=fem.mesh_arrays(m.mesh), order=order, motion=comps)
        k = max(1, fem.per_step(m, order) // 2)                        # frequencies a step holds: solution and gradient inside 2 minutes (src/CLAUDE.md rule 10)

        def solution_and_gradient(f):
            t = time.time(); sol = fem.solve(m, f, order=order); ts = time.time() - t
            t = time.time(); dz = fem.shape_gradient(sol, vel); ta = time.time() - t
            return dict(z=sol.z, dz=dz, ndof=sol.fes.ndof, recip=sol.recip, seconds=dict(solve=ts, gradient=ta))
        parts = [run.step(f"solution and adjoint gradient, {f[0]:.3f} to {f[-1]:.3f} GHz", code, dict(base, freqs=f), lambda f=f: solution_and_gradient(f))
                 for f in [f_step[i:i + k] for i in range(0, len(f_step), k)]]
        z, dz = np.concatenate([q["z"] for q in parts]), np.concatenate([q["dz"] for q in parts])
        ic = min(range(len(f_step)), key=lambda i: abs(f_step[i] - f_check))

        def moved(i):
            out = []
            for d in (h, -h):
                fem.morph(m.mesh, [vel[i]], d)
                out.append(fem.solve(m, [f_step[ic]], order=order, keep=False).z[0])
            m.mesh.UnsetDeformation()
            return dict(z=np.array(out))
        check = []
        for i, n in enumerate(comps):
            q = run.step(f"gradient check: {n} moved by +-{h} mm at {f_step[ic]:.3f} GHz", code, dict(base, unknown=n, h=h, freq=f_step[ic]), lambda i=i: moved(i))["z"]
            cd = (q[0] - q[1]) / (2 * h)
            check.append(float(np.abs(cd - dz[ic, i]).max() / np.abs(cd).max()))
        rest = [f for f in f_sweep if min(abs(f - q) for q in f_step) > 1e-9]
        sw = fem.stored_solve(run, "frequency sweep", m, rest, inputs, code, order=order)
        zs = {**dict(zip(rest, sw["z"])), **dict(zip(f_step, z))}
        fs = sorted(zs)
        return dict(f_sweep=np.array(fs), z_sweep=np.array([zs[f] for f in fs]), f_step=np.array(f_step), z_step=z, dz=dz, unknowns=list(comps),
                    ports=list(m.names), gradient_check=check, f_check=f_step[ic], ndof=int(parts[0]["ndof"]), tets=int(m.mesh.ne),
                    recip=float(max([sw["recip"]] + [q["recip"] for q in parts])), passes=hist, converged=bool(ok), start_mesh=start, mesh=m.mesh,
                    seconds=time.time() - t0, step_seconds=parts[0]["seconds"], per_step=k)
    rec = run.step("field result", code, inputs, compute)
    run.finish()
    return rec


MESH_CODE = [start_model, g.solid, g.sheet, feed_z0, ref_terms, loaded, goal_values, tolerances, goal_pairs, goals, adapt, CONSTANTS]
FIELD_CODE = MESH_CODE + fem.solver_code() + [fem.shape_gradient, fem.morph, fem.displacement, fem.volume_ratio, fem.mesh_arrays, fem.per_step, fem.stored_solve,
                                              motion, velocities, result, canonical, (FREQ, F_SWEEP, H, NAMES)]


def inputs_of(lay):
    """What defines the field of lay besides the code: the geometry key, and the feeds' reference impedances (from their widths)."""
    return dict(geometry=geometry_key(lay), feed_z0=feed_z0(lay))


def solve(lay):
    """The field result of the geometry lay (final_stage.layout), read back or computed."""
    inp = inputs_of(lay)
    return result("field", FIELD_CODE, inp, lambda: start_model(lay), lambda m, run: adapt(m, lay, run, inp), lambda p: motion(p, lay), FREQ, F_SWEEP, FREQ[1])


def load(lay=None):
    """The stored field result of lay (default the stored design, final_stage.layout()), for the post-processing; stops if it is not stored."""
    lay = g.layout() if lay is None else lay
    inp = inputs_of(lay)
    r = runs.stored("field result", FIELD_CODE, inp)
    if r is None:
        sys.exit(f"no field result of this geometry (key {inp['geometry']}) with this solver: run field.py (FEM) first")
    assert r["ports"] == g.PORTS and r["unknowns"] == list(NAMES), "the stored field result is not of this model"
    return r


def main():
    lay = g.layout()
    r = solve(lay)
    worst = max(r["gradient_check"])
    key = inputs_of(lay)["geometry"]
    print(f"geometry {key}: {r['tets']} tetrahedra, {r['ndof']} unknowns, order {ORDER}, adaption {'converged' if r['converged'] else 'NOT CONVERGED'}; "
          f"reciprocity {r['recip']:.1e}\ngradient check at {r['f_check']:.3f} GHz, largest error over its size: "
          + ", ".join(f"{NAMES[n]} {e:.1e}" for n, e in zip(NAMES, r["gradient_check"])) + "\nGRADIENT CHECK " + ("PASS" if worst < 0.01 else "FAIL"))
    json.dump(dict(geometry=key, tets=r["tets"], unknowns=r["ndof"], order=ORDER, converged=r["converged"], reciprocity=r["recip"], f_adapt_ghz=F_ADAPT,
                   reference=REF, tolerances=dict(drain=TOL, input=TOL_IN, drain_to_gate=TOL_GD, floors_ohm=dict(drain_2f=ZI_FLOOR, drain_to_gate=GD_FLOOR)),
                   passes=[{k: v for k, v in p.items() if k != "z"} for p in r["passes"]], gradient_check=dict(zip(NAMES.values(), r["gradient_check"])),
                   seconds=r["seconds"], step_seconds=r["step_seconds"]), open(os.path.join(HERE, "results/field.json"), "w"), indent=1)
    sys.exit(0 if worst < 0.01 else 1)


if __name__ == "__main__":
    main()
