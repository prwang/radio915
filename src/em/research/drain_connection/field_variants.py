import sys, math, inspect, time, numpy as np
sys.path[:0] = ["/home/ubuntu/tx915_stage_PRDs/src/em/stage05/ngsolve", "/home/ubuntu/tx915_stage_PRDs/src/em"]
import field, fem, network as nw
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
g, net = nw.g, nw.net
L0, B0 = g.layout, net.build
src = inspect.getsource(B0)
def build_with(chx):
    ns = net.__dict__.copy(); s = src.replace('(("CH", 1.1, -0.5', f'(("CH", {chx}, -0.5'); assert chx == 1.1 or s != src
    exec(s, ns); return ns["build"]
dpar = g.PAR["bump_pad_mm"] / math.sqrt(2)
taper = Polygon([(g.B - dpar/2, -dpar/2), (g.B, -dpar), (0.47, -0.42), (0.62, -0.5), (0.62, 0.5), (0.47, 0.42), (g.B, dpar), (g.B - dpar/2, dpar/2)])
new_vias = [(x, s * 0.80) for s in (1, -1) for x in (-0.45, 0.05)]
def variant(neck, vias, chx):
    net.build = build_with(chx)
    def lay(lengths=None):
        l = L0(lengths)
        if neck: l["copper"] = unary_union([l["copper"], taper]).simplify(1e-6)
        if vias: l["vias"] = [(x, math.copysign(1.30, y)) if abs(abs(y) - 1.05) < 1e-6 and abs(x) < .5 else (x, y) for x, y in l["vias"]] + new_vias
        return l
    g.layout = lay
for name, a in (("as drawn", (0, 0, 1.1)), ("wide neck", (1, 0, 1.1)), ("8 source vias, 4 near the bumps", (0, 1, 1.1)), ("CH at x 0.8", (0, 0, 0.8)), ("all three", (1, 1, 0.8))):
    t = time.time()
    try:
        variant(*a); lay = g.layout(); m = field.start_model(lay)
        s = fem.solve(m, [1.83], order=3, keep=False); z = s.z[0]; w = 2 * math.pi * 1.83; h = nw.PORTS.index("CH"); sg = np.sign(z[0, h].imag * z[0, 0].imag)
        bad = net.clearances(lay["shapes"], lay["touch"], lay["paths"])
        gap = min(taper.distance(box(-.125, .2, .125, .65)), taper.distance(box(-.7, .6, .3, 1.5))) if a[0] else None
        print(f">> {name:34s} shared {(z[0,0]-sg*z[0,h]).imag/w:.3f} nH, CH branch {(z[h,h]-sg*z[0,h]).imag/w:.3f} nH, mutual {sg*z[0,h].imag/w:.3f}, clearance {bad} taper gap {gap} {time.time()-t:.0f}s", flush=True)
    except (SystemExit, Exception) as e: print(">>", name, "failed", repr(e)[:200], flush=True)
