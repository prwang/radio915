"""Printed single-layer inductors over a solid ground plane (PRD 05 section 4.4).

Field solver for the printed loops of the output network. The board has two layers and the ground on layer 2 stays
solid, so every inductor is one trace on layer 1 with both terminals reachable without a via. output_network_printed.py
draws each loop with its leads and calls this solver for its inductance, resistance and stray capacitance.
Process limits: 6 mil (0.152 mm) width and gap; they are limits, not targets, because loss falls with width.

Shape functions (centre lines, one layer):
  loop_pts     an open square loop, terminals at a gap in the middle of one side
  folded_pts   the same loop with the middle of every side folded inward (a notch per side)
  serp_pts     a serpentine: parallel legs joined alternately at top and bottom

Method: partial-element (PEEC) solution at one frequency, magneto-quasi-static.
  * The trace is a chain of straight segments in the top copper, 35 um thick, 0.762 mm above a perfectly
    conducting plane. The plane is replaced by the image of every filament carrying the opposite current.
  * Each segment's cross-section is cut into filaments, graded toward the surfaces so that the skin depth
    (2.2 um at 915 MHz) is resolved. A filament has resistance l / (sigma A) and partial inductances to every
    parallel filament: the closed-form Neumann integral of two parallel straight filaments, evaluated at the
    geometric mean distance (GMD) of the two cells. Inside one segment the GMD is exact (closed form for a
    cell with itself, 8-point Gauss quadrature of ln r for neighbours); between segments it is the centre distance.
    Perpendicular filaments do not couple.
  * Filaments of one segment are in parallel, segments are in series. The linear system gives R + j w L at
    the terminals, so skin effect and the proximity of neighbouring segments are in R.
  * Loss in the ground plane (perturbation): the surface current on the plane is twice the tangential field
    of the solved trace currents (Biot-Savart, finite filaments); R_ground = Rs x integral of |K|^2 for 1 A.
  * Capacitance to ground: microstrip capacitance per length of the trace times its length, but not more
    than a solid patch of the outline (with open-end extensions). Equivalent parallel capacitance of an
    inductor with one end at RF ground: one third of it.
Not modelled: copper roughness (PRD 00 puts a factor 1.2 on trace resistance; output_network_printed.py applies it), dielectric loss of the stray capacitance, radiation, current crowding in the corners
(segments are centre lines; corners are counted as full squares).

Run:  timeout 45 python3 meander_inductor.py     validation of the solver against closed forms (a few seconds)
"""
import json
import math
import os
import numpy as np
from scipy.optimize import brentq
import microstrip as ms

MU0, SIGMA = 4e-7 * math.pi, 5.8e7
H_SUB, T_CU = 0.762e-3, 35e-6
F0 = 915e6
MIN_W = MIN_GAP = 0.1524e-3
GLX, GLW = np.polynomial.legendre.leggauss(8)
_XSEC = {}


def skin_depth(f):
    return 1 / math.sqrt(math.pi * f * MU0 * SIGMA)


def graded(width, first, growth=2.0):
    """Cell boundaries across [0, width], graded from both faces: first cell 'first', then growing."""
    half, b, step = width / 2, [0.0], first
    while b[-1] + step < half - 0.3 * step:
        b.append(b[-1] + step)
        step *= growth
    b.append(half)
    return np.array(b + [width - x for x in b[-2::-1]])


def self_gmd(a, b):
    """Geometric mean distance of an a x b rectangle from itself (exact)."""
    return np.exp(np.log(np.hypot(a, b)) - (a * a / (b * b)) / 6 * np.log(np.hypot(1, b / a)) - (b * b / (a * a)) / 6 * np.log(np.hypot(1, a / b))
                  + 2 * a / (3 * b) * np.arctan(b / a) + 2 * b / (3 * a) * np.arctan(a / b) - 25 / 12)


def xsec(w, first, growth):
    """Filament cells of a w x T_CU cross-section and the matrix of geometric mean distances between them."""
    key = (round(w * 1e9), round(first * 1e12), growth)
    if key in _XSEC:
        return _XSEC[key]
    bu, bv = graded(w, min(first, w / 4), growth), graded(T_CU, min(first, T_CU / 4), growth)
    cu, cv = (g.ravel() for g in np.meshgrid((bu[1:] + bu[:-1]) / 2, (bv[1:] + bv[:-1]) / 2))
    wu, wv = (g.ravel() for g in np.meshgrid(np.diff(bu), np.diff(bv)))
    n = len(cu)
    d = np.hypot(cu[:, None] - cu[None, :], cv[:, None] - cv[None, :])
    big = np.maximum(np.maximum(wu[:, None], wv[:, None]), np.maximum(wu[None, :], wv[None, :]))
    ii, jj = np.where((d < 5 * big) & (np.arange(n)[:, None] < np.arange(n)[None, :]))
    wgt = GLW[:, None, None, None] * GLW[None, :, None, None] * GLW[None, None, :, None] * GLW[None, None, None, :] / 16
    for s in range(0, len(ii), 200):
        i, j = ii[s:s + 200], jj[s:s + 200]
        xi, yi = cu[i][:, None] + wu[i][:, None] / 2 * GLX[None, :], cv[i][:, None] + wv[i][:, None] / 2 * GLX[None, :]
        xj, yj = cu[j][:, None] + wu[j][:, None] / 2 * GLX[None, :], cv[j][:, None] + wv[j][:, None] / 2 * GLX[None, :]
        dx = xi[:, :, None, None, None] - xj[:, None, None, :, None]
        dy = yi[:, None, :, None, None] - yj[:, None, None, None, :]
        g = np.exp((0.5 * np.log(dx * dx + dy * dy) * wgt[None]).sum(axis=(1, 2, 3, 4)))
        d[i, j] = g
        d[j, i] = g
    d[np.arange(n), np.arange(n)] = self_gmd(wu, wv)
    _XSEC[key] = (cu - w / 2, cv, wu, wv, d)
    return _XSEC[key]


def _h(u, d):
    return u * np.arcsinh(u / d) - np.sqrt(u * u + d * d)


def mutual(a1, b1, a2, b2, d):
    """Mutual inductance of two parallel straight filaments [a1,b1] and [a2,b2] on parallel axes a distance d apart."""
    return MU0 / (4 * math.pi) * (_h(b2 - a1, d) - _h(b2 - b1, d) - _h(a2 - a1, d) + _h(a2 - b1, d))


# ---------------------------------------------------------------- shapes: centre-line polylines -> segments
def segments(pts, w):
    """Axis-parallel polyline -> list of (axis, sign, a, b, transverse position, width)."""
    seg = []
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        if abs(y1 - y0) < 1e-12:
            seg.append((0, 1 if x1 > x0 else -1, min(x0, x1), max(x0, x1), y0, w))
        else:
            seg.append((1, 1 if y1 > y0 else -1, min(y0, y1), max(y0, y1), x0, w))
    return seg


def loop_pts(a, w, t_gap=0.3e-3):
    """Open square loop, centre-line side a; terminals at a gap (edge to edge t_gap) in the middle of the top side."""
    g = (w + t_gap) / 2
    return [(a / 2 - g, a), (0, a), (0, 0), (a, 0), (a, a), (a / 2 + g, a)]


def folded_pts(a, w, slot, depth):
    """Square loop of centre-line side a with a notch in the middle of every side: 'slot' = clear width of the notch
    between its two walls, 'depth' = centre-line depth. The terminals are the two wall ends of the top notch."""
    s = slot + w
    m1, m2, d = (a - s) / 2, (a + s) / 2, depth
    return [(m1, a - d), (m1, a), (0, a), (0, m2), (d, m2), (d, m1), (0, m1), (0, 0), (m1, 0), (m1, d), (m2, d), (m2, 0),
            (a, 0), (a, m1), (a - d, m1), (a - d, m2), (a, m2), (a, a), (m2, a), (m2, a - d)]


def folded_max_depth(a, w, slot, gap):
    """Deepest notch that keeps 'gap' between a notch wall and the neighbouring notch."""
    return (a - slot - w) / 2 - (w + gap)


def serp_pts(n, leg, w, gap):
    p, pts = w + gap, [(0.0, 0.0)]
    for i in range(n):
        pts.append((i * p, leg if i % 2 == 0 else 0.0))
        if i < n - 1:
            pts.append(((i + 1) * p, leg if i % 2 == 0 else 0.0))
    return pts


def length_of(pts):
    return sum(abs(x1 - x0) + abs(y1 - y0) for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]))


def outline_of(pts, w):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return max(xs) - min(xs) + w, max(ys) - min(ys) + w


# ---------------------------------------------------------------- solver
def impedance(seg, f, first=0.3, growth=2.0, currents=None):
    """Terminal impedance of the chain of segments at f. first: surface cell in skin depths. If 'currents' is a
    list, the solved filament currents for 1 A are appended as (axis, a, b, transverse position, height, current)."""
    z_total = 0j
    for axis in (0, 1):
        blocks, n_seg = [], 0
        for s in (s for s in seg if s[0] == axis):
            _, sign, a, b, c, w = s
            cu, cv, wu, wv, g = xsec(w, first * skin_depth(f), growth)
            blocks.append((sign, a, b, c + cu, H_SUB + cv, wu, wv, g))
            n_seg += 1
        if not blocks:
            continue
        sizes = [len(bk[3]) for bk in blocks]
        off = np.concatenate(([0], np.cumsum(sizes)))
        n = off[-1]
        sg = np.concatenate([np.full(sz, bk[0]) for bk, sz in zip(blocks, sizes)])
        a = np.concatenate([np.full(sz, bk[1]) for bk, sz in zip(blocks, sizes)])
        b = np.concatenate([np.full(sz, bk[2]) for bk, sz in zip(blocks, sizes)])
        c, z, wu, wv = (np.concatenate([bk[k] for bk in blocks]) for k in (3, 4, 5, 6))
        d = np.maximum(np.hypot(c[:, None] - c[None, :], z[:, None] - z[None, :]), 1e-7)       # collinear filaments of different segments: finite limit
        for k, bk in enumerate(blocks):
            d[off[k]:off[k + 1], off[k]:off[k + 1]] = bk[7]
        lp = mutual(a[:, None], b[:, None], a[None, :], b[None, :], d)
        lp -= mutual(a[:, None], b[:, None], a[None, :], b[None, :], np.hypot(c[:, None] - c[None, :], z[:, None] + z[None, :]))
        lp *= sg[:, None] * sg[None, :]
        zmat = 1j * 2 * math.pi * f * lp
        zmat[np.arange(n), np.arange(n)] += (b - a) / (SIGMA * wu * wv)
        inc = np.zeros((n, n_seg))
        for k in range(n_seg):
            inc[off[k]:off[k + 1], k] = 1.0
        y = np.linalg.solve(zmat, inc)
        z_seg = np.linalg.inv(inc.T @ y)                               # segment voltages = z_seg @ segment currents
        z_total += z_seg.sum()                                         # every segment carries the same current
        if currents is not None:
            currents.append((axis, a, b, c, z, sg * (y @ (z_seg @ np.ones(n_seg)))))
    return z_total


def ground_loss(currents, f, step=H_SUB / 10, margin=5.0):
    """Resistance added by the finite conductivity of the ground plane, for the solved currents (1 A at the terminals)."""
    rs = math.sqrt(math.pi * f * MU0 / SIGMA)
    ext = {0: [], 1: []}
    for ax, a, b, c, z, i in currents:
        ext[ax] += [a.min(), b.max()]
        ext[1 - ax] += [c.min(), c.max()]
    gx = np.arange(min(ext[0]) - margin * H_SUB, max(ext[0]) + margin * H_SUB, step)
    gy = np.arange(min(ext[1]) - margin * H_SUB, max(ext[1]) + margin * H_SUB, step)
    px, py = (g.ravel() for g in np.meshgrid(gx, gy))
    k = [np.zeros(len(px), complex), np.zeros(len(px), complex)]
    for ax, a, b, c, z, i in currents:
        along, across = (px, py) if ax == 0 else (py, px)
        # collapse the filaments of each (segment, column across the width) onto one line: the plane is 0.76 mm away
        key = np.round(np.stack([a, b, c], axis=1) * 1e9).astype(np.int64)
        _, idx, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        cur = np.bincount(inv.ravel(), weights=i.real) + 1j * np.bincount(inv.ravel(), weights=i.imag)
        a2, b2, c2 = a[idx], b[idx], c[idx]
        z2 = np.full(len(idx), H_SUB + T_CU / 2)
        for j in range(0, len(cur), 48):
            sl = slice(j, j + 48)
            rho2 = (across[:, None] - c2[None, sl]) ** 2 + z2[None, sl] ** 2
            t = (b2[None, sl] - along[:, None]) / np.sqrt((b2[None, sl] - along[:, None]) ** 2 + rho2) - \
                (a2[None, sl] - along[:, None]) / np.sqrt((a2[None, sl] - along[:, None]) ** 2 + rho2)
            k[ax] -= ((z2[None, sl] / (2 * math.pi * rho2)) * t) @ cur[sl]      # image current: opposite to the trace current
    return rs * (np.abs(k[0]) ** 2 + np.abs(k[1]) ** 2).sum() * step * step


def lq(seg, f=F0, first=0.3, growth=2.0):
    """Inductance, resistance (trace + ground plane) and Q at f."""
    cur = []
    z = impedance(seg, f, first, growth, cur)
    r = z.real + ground_loss(cur, f)
    return z.imag / (2 * math.pi * f), r, z.imag / r


def l_fast(seg):
    """Inductance with one filament per segment (uniform current): used only to bracket a dimension."""
    tot = 0.0
    for axis in (0, 1):
        s = [x for x in seg if x[0] == axis]
        if not s:
            continue
        sg, a, b, c, w = (np.array(v, float) for v in zip(*[(x[1], x[2], x[3], x[4], x[5]) for x in s]))
        d = np.maximum(np.abs(c[:, None] - c[None, :]), 1e-7)
        d[np.arange(len(s)), np.arange(len(s))] = self_gmd(w, np.full(len(s), T_CU))
        lp = mutual(a[:, None], b[:, None], a[None, :], b[None, :], d) - mutual(
            a[:, None], b[:, None], a[None, :], b[None, :], np.hypot(c[:, None] - c[None, :], 2 * H_SUB + T_CU))
        tot += (lp * sg[:, None] * sg[None, :]).sum()
    return tot


def capacitance(pts, w):
    """Stray capacitance to ground: trace length x microstrip C', capped by a solid patch of the outline."""
    z0, ee = ms.z0_eeff(w)
    c_line = math.sqrt(ee) / (ms.C0 * z0) * length_of(pts)
    x, y = outline_of(pts, w)
    z0p, eep = ms.z0_eeff(x)
    dl = 0.412 * H_SUB * (eep + 0.3) * (x / H_SUB + 0.264) / ((eep - 0.258) * (x / H_SUB + 0.8))
    return min(c_line, math.sqrt(eep) / (ms.C0 * z0p) * (y + 2 * dl))


def solve_size(make, l_target, lo, hi):
    """Scale parameter p of shape make(p) -> (pts, w) so that L(915 MHz) = l_target. Returns a result dict or None."""
    g = lambda p: l_fast(segments(*make(p))) - l_target
    try:
        if g(lo) > 0 or g(hi) < 0:
            return None
        p = brentq(g, lo, hi, xtol=2e-6)
        for _ in range(2):                                   # correct the uniform-current estimate with the full solution
            l, r, q = lq(segments(*make(p)))
            if abs(l / l_target - 1) < 0.004:
                break
            p = min(max(p * (l_target / l) ** 0.85, lo), hi)
        l, r, q = lq(segments(*make(p)))
    except (ValueError, ZeroDivisionError):
        return None
    pts, w = make(p)
    x, y = outline_of(pts, w)
    c = capacitance(pts, w)
    return dict(p=p, w=w, L=l, R=r, Q=q, x=x, y=y, area=x * y, length=length_of(pts), C=c, srf=1 / (2 * math.pi * math.sqrt(l * c / 3)))


def pucel_r(w, f):
    """Series resistance per metre of a microstrip of width w, smooth copper, ground loss included (Pucel, Masse, Hartwig 1968)."""
    rs = math.sqrt(math.pi * f * MU0 / SIGMA)
    we = w + T_CU / math.pi * (math.log(2 * H_SUB / T_CU) + 1)
    z0 = ms.z0_eeff(we)[0] * math.sqrt(ms.z0_eeff(we)[1])            # impedance of the air line
    if w / H_SUB <= 1 / (2 * math.pi):
        we = w + T_CU / math.pi * (math.log(4 * math.pi * w / T_CU) + 1)
        k = 1 + H_SUB / we + H_SUB / (math.pi * we) * (math.log(4 * math.pi * w / T_CU) + T_CU / w)
    else:
        k = 1 + H_SUB / we + H_SUB / (math.pi * we) * (math.log(2 * H_SUB / T_CU) - T_CU / H_SUB)
    return 2 * z0 * rs / (2 * math.pi * z0 * H_SUB) * (1 - (we / (4 * H_SUB)) ** 2) * k


if __name__ == "__main__":
    res = {}
    print(f"Board: h = {H_SUB*1e3:.3f} mm, copper {T_CU*1e6:.0f} um, sigma = {SIGMA:.2e} S/m; skin depth at 915 MHz {skin_depth(F0)*1e6:.2f} um")

    print("\n1. Validation on a straight microstrip: per-length values from the difference of a 40 mm and a 20 mm line")
    print("   width      L' here    L' Hammerstad-Jensen (width + thickness correction)    R' at 1 kHz / DC exact    R' 915 MHz: trace + ground = total    Pucel's formula")
    for w in (MIN_W, 0.4e-3, 1.0e-3):
        zz = []
        for ln in (20e-3, 40e-3):
            cur = []
            z = impedance(segments([(0, 0), (0, ln)], w), F0, currents=cur)
            zz.append((z, ground_loss(cur, F0)))
        dl = (zz[1][0].imag - zz[0][0].imag) / (2 * math.pi * F0) / 20e-3
        dr, dg = (zz[1][0].real - zz[0][0].real) / 20e-3, (zz[1][1] - zz[0][1]) / 20e-3
        r_lf = impedance(segments([(0, 0), (0, 20e-3)], w), 1e3).real / 20e-3
        z0, ee = ms.z0_eeff(w + T_CU / math.pi * (math.log(2 * H_SUB / T_CU) + 1))
        print(f"   {w*1e3:.3f} mm   {dl*1e6:.3f} nH/mm   {z0*math.sqrt(ee)/ms.C0*1e6:.3f} nH/mm                                        {r_lf:.3f} / {1/(SIGMA*w*T_CU):.3f} ohm/m       "
              f"{dr:5.1f} + {dg:3.1f} = {dr+dg:5.1f} ohm/m             {pucel_r(w, F0):5.1f} ohm/m")
    print("   Mesh convergence on a folded loop (side 3.0 mm, trace 0.4 mm, slot 0.4 mm, full depth):")
    tst = segments(folded_pts(3.0e-3, 0.4e-3, 0.4e-3, folded_max_depth(3.0e-3, 0.4e-3, 0.4e-3, MIN_GAP)), 0.4e-3)
    for first, growth in ((0.6, 2.0), (0.3, 2.0), (0.3, 1.6)):
        l, r, q = lq(tst, first=first, growth=growth)
        print(f"     surface cell {first:.1f} skin depths, growth {growth}: L = {l*1e9:.3f} nH, R = {r:.4f} ohm, Q = {q:.1f}")

    # The survey of shapes, widths and gaps that stood here was a list scan of about 6 minutes (src/CLAUDE.md, section 3). Its results are in
    # PRD 05 section 4.7. Widths and sizes are now continuous variables of output_network_printed.py, which calls this solver.
    os.makedirs("results", exist_ok=True)
