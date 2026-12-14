"""Digitize the EPC2038 datasheet figures (revised July 3, 2023) from 3x screenshots of pages 2 and 3.

Record of how data/epc2038_datasheet_curves.json was made on 11 December 2026. The screenshots are the vendor's
figures and are not part of this package: to re-run, open the datasheet, capture Figures 1, 2, 3, 4, 5a, 6 and 8
at 3x as fig1.png ... fig8.png in the working directory, and check the axis pixel positions below against them.
The output was then cleaned by hand where a curve leaves the plot or is hidden under another one; those edits
are noted inside the JSON file. Output: curves.json (typical curves only).
"""
import cv2, numpy as np, json

def load(f):
    im = cv2.imread(f + ".png"); return im, cv2.cvtColor(im, cv2.COLOR_BGR2HSV)

def curve(hsv, hue_lo, hue_hi, x_px, y_px, mask_boxes=(), smin=90, vmin=0, vmax=255):
    """Centre of a coloured line in each pixel column. x_px, y_px: (pixel, value) pairs of two axis points."""
    h, s, v = hsv[..., 0].astype(int), hsv[..., 1], hsv[..., 2]
    if hue_lo <= hue_hi: m = (h >= hue_lo) & (h <= hue_hi)
    else: m = (h >= hue_lo) | (h <= hue_hi)
    m &= (s >= smin) & (v >= vmin) & (v <= vmax)
    for (xa, ya, xb, yb) in mask_boxes: m[ya:yb, xa:xb] = False
    (xp0, xv0), (xp1, xv1) = x_px; (yp0, yv0), (yp1, yv1) = y_px
    m[:, :xp0 + 3] = False; m[:, xp1 - 2:] = False                      # inside the frame only
    out = []
    for x in range(xp0 + 3, xp1 - 2):
        ys = np.where(m[:, x])[0]
        if len(ys) < 3: continue
        # keep the largest connected run (the line itself), drop strays
        runs = np.split(ys, np.where(np.diff(ys) > 2)[0] + 1); r = max(runs, key=len)
        if len(r) < 3: continue
        xv = xv0 + (x - xp0) * (xv1 - xv0) / (xp1 - xp0)
        yv = yv0 + (r.mean() - yp0) * (yv1 - yv0) / (yp1 - yp0)
        out.append((xv, yv))
    c = np.array(out)
    # reject strays (grid crossings, legend, other curves): keep points close to the local median
    full = abs(yv1 - yv0); keep = np.ones(len(c), bool)
    for _ in range(3):
        k = c[keep]
        med = np.array([np.median(k[max(0, i - 12): i + 13, 1]) for i in range(len(k))])
        good = np.abs(k[:, 1] - med) < 0.012 * full
        idx = np.where(keep)[0]; keep[idx[~good]] = False
    return c[keep]

def sample(c, xs, gap=None):
    out = []
    for x in xs:
        i = np.searchsorted(c[:, 0], x)
        ok = 0 < i < len(c) and (gap is None or c[i, 0] - c[i - 1, 0] < gap)
        out.append(round(float(np.interp(x, c[:, 0], c[:, 1])), 4) if ok else None)
    return out

res = {}
# Figure 1: output characteristics at 25 C. x: 137 px = 0 V, 1117 px = 3.0 V; y: 844 px = 0 A, 98 px = 0.5 A
im, hsv = load("fig1"); ax = ((137, 0.0), (1117, 3.0)); ay = ((844, 0.0), (98, 0.5)); box = [(770, 260, 980, 485)]
vds = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2, 2.5, 3.0]
f1 = {"5": curve(hsv, 170, 6, ax, ay, box, vmax=200), "4": curve(hsv, 70, 90, ax, ay, box), "3": curve(hsv, 30, 48, ax, ay, box)}
res["fig1_output_25C"] = {"vds_V": vds, **{f"id_A_vgs{k}V": sample(c, vds) for k, c in f1.items()}}
# Figure 2: transfer at VDS = 3 V. x: 137 px = 0.5 V, 909 px = 5.0 V; y: 648 px = 0 A, 62 px = 0.5 A
im, hsv = load("fig2"); ax = ((137, 0.5), (909, 5.0)); ay = ((648, 0.0), (62, 0.5)); box = [(280, 160, 425, 315)]
vgs = [2.0, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 3.0, 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 4.0, 4.2, 4.4, 4.6, 4.8]
f2 = {"25C": curve(hsv, 98, 112, ax, ay, box), "125C": curve(hsv, 174, 4, ax, ay, box)}
res["fig2_transfer_vds3V"] = {"vgs_V": vgs, **{f"id_A_{k}": sample(c, vgs) for k, c in f2.items()}}
# Figure 3: RDS(on) vs VGS. x: 118 px = 2.5 V, 890 px = 5.0 V; y: 659 px = 0, 100 px = 8 ohm
im, hsv = load("fig3"); ax = ((118, 2.5), (890, 5.0)); ay = ((659, 0.0), (100, 8.0)); box = [(650, 155, 835, 325)]
vg3 = [3.0, 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.8, 4.0, 4.25, 4.5, 4.75, 4.95]
f3 = {"0.05A": curve(hsv, 95, 108, ax, ay, box), "0.10A": curve(hsv, 70, 90, ax, ay, box), "0.15A": curve(hsv, 30, 48, ax, ay, box), "0.20A": curve(hsv, 170, 6, ax, ay, box, vmax=200)}
res["fig3_ron_25C"] = {"vgs_V": vg3, **{f"ron_ohm_id{k}": sample(c, vg3) for k, c in f3.items()}}
# Figure 4: RDS(on) vs VGS, 25 and 125 C, 0.05 A. x: 140 px = 2.5 V, 911 px = 5.0 V
im, hsv = load("fig4"); ax = ((140, 2.5), (911, 5.0)); ay = ((659, 0.0), (100, 8.0)); box = [(680, 165, 835, 310)]
f4 = {"25C": curve(hsv, 98, 112, ax, ay, box), "125C": curve(hsv, 174, 4, ax, ay, box)}
res["fig4_ron_0A05"] = {"vgs_V": vg3, **{f"ron_ohm_{k}": sample(c, vg3) for k, c in f4.items()}}
# Figure 5a: capacitance. x: 116 px = 0 V, 875 px = 100 V; y: 80 px = 8 pF, 72 px per pF
im, hsv = load("fig5a"); ax = ((116, 0.0), (875, 100.0)); ay = ((656, 0.0), (80, 8.0)); box = [(535, 265, 755, 395)]
vd5 = [0.5, 1, 2, 3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 25, 30, 40, 50, 60, 80, 99]
f5 = {"coss": curve(hsv, 170, 6, ax, ay, box, vmax=200), "ciss": curve(hsv, 70, 90, ax, ay, box), "crss": curve(hsv, 30, 48, ax, ay, box)}
res["fig5a_capacitance"] = {"vds_V": vd5, **{f"{k}_pF": sample(c, vd5) for k, c in f5.items()}}
# Figure 6: gate charge. x: 116 px = 0 pC, 872 px = 50 pC; y: 647 px = 0 V, 71 px = 5 V
im, hsv = load("fig6"); ax = ((116, 0.0), (872, 50.0)); ay = ((647, 0.0), (71, 5.0))
qg = [2, 5, 10, 15, 19, 20, 22, 24, 25, 30, 35, 40, 43]
f6 = curve(hsv, 70, 90, ax, ay)
res["fig6_gate_charge"] = {"qg_pC": qg, "vgs_V": sample(f6, qg)}
# Figure 8: normalised RDS(on) vs temperature. x: 211 px = 0 C, 781 px = 150 C; y: 505 px = 1.0, 142 px = 2.0
im, hsv = load("fig8"); ax = ((211, 0.0), (781, 150.0)); ay = ((505, 1.0), (142, 2.0))
tj = [0, 25, 50, 75, 100, 125, 150]
f8 = curve(hsv, 98, 112, ax, ay)
res["fig8_ron_norm_vs_T"] = {"tj_C": tj, "ron_norm": sample(f8, [max(t, 1) if t == 0 else min(t, 149) for t in tj])}
json.dump(res, open("curves.json", "w"), indent=1)
for k, v in res.items():
    print(k)
    for kk, vv in v.items(): print("   ", kk, vv)
