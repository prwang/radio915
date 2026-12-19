"""Test that the field layer (field.py) is decoupled from the design: its key depends on the copper geometry and the solver only. No field solution.

  1. Importing field.py does not import the post-processing (network.py, lengths.py, analyse.py).
  2. The code of the field key (field.FIELD_CODE) holds functions of field.py, fem.py and final_stage.py only, and files of src/em/ only (the solver's
     C sources): no design program, result file, part model (src/em/cap0402/) or parts list.
  3. The key of the field result of the stored design is unchanged when a capacitor value of the stored design is changed (final_stage.FIELD_PARTS pointed at a
     copy with other values), when the driver level (input_stage.I_DRV_MA) and parameters of drain_hb.py (V_PA_NOM, L_S, R_G) are changed, and when
     network.py's terminations are changed; the geometry is built again after each change.
  4. The key is the same in a process that loads field.py alone, one that loads the post-processing (lengths.py) first, and one that runs field.py as
     its main program.
  5. Every printed length of the step (field.NAMES), changed by 0.01 mm, changes the geometry key; layout() and layout(trim()) give the same key.
Run: timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python test_field_key.py
"""
import inspect, json, os, subprocess, sys, tempfile, time
t0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
code = "import sys; sys.path.insert(0, %r); import field; print(sorted(m for m in ('network', 'lengths', 'analyse', 'calibrate') if m in sys.modules))" % HERE
out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout.strip().splitlines()[-1]
ok1 = out == "[]"
print(f"1. modules of the post-processing loaded by 'import field': {out}")

import field, runs
g = field.g
EM = os.path.dirname(os.path.dirname(HERE))


def flat(v):
    return [q for x in v for q in flat(x)] if isinstance(v, (list, tuple)) else [v]


items = flat(field.FIELD_CODE)
files = [q for q in items if isinstance(q, str) and os.path.isfile(q)]
mods = sorted({inspect.getmodule(q).__name__ for q in items if callable(q)})
ok2 = all(os.path.abspath(f).startswith(EM + os.sep) and "cap0402" not in f for f in files) and set(mods) <= {"field", "fem", "final_stage"}
print(f"2. files in the field code: {[os.path.relpath(f, EM) for f in files]}; modules of its functions: {mods}")


def key():
    return runs.key("field result", field.FIELD_CODE, field.inputs_of(g.layout()))


k0 = key()
same = {}
parts, stored_parts = g.field_parts(), g.FIELD_PARTS
g.FIELD_PARTS = os.path.join(tempfile.mkdtemp(prefix="field_key_"), "final_stage_field_parts.json")       # a copy with other values: the stored file is not touched
json.dump({**parts, "CH": parts["CH"] * 1.5, "C_BLK": 33.0}, open(g.FIELD_PARTS, "w"))
same["a capacitor value"] = key() == k0 and g.field_parts()["CH"] != parts["CH"]
g.FIELD_PARTS = stored_parts
inp, hb = g.inp, sys.modules["drain_hb"]
for label, mod, name, val in (("the driver level", inp, "I_DRV_MA", [30.0, 50.0]), ("drain_hb V_PA_NOM", hb, "V_PA_NOM", 7.0), ("drain_hb L_S", hb, "L_S", 0.4e-9),
                              ("drain_hb R_G", hb, "R_G", 1.0)):
    old = getattr(mod, name)
    setattr(mod, name, val)
    same[label] = key() == k0
    setattr(mod, name, old)
import network as nw
nw.SITES["C3"] = 4.7
nw.RESISTORS["R_EN"] = 2200.0
same["network.py's terminations"] = key() == k0
ok3 = all(same.values()) and key() == k0
print("3. field key unchanged: " + ", ".join(f"{k} {v}" for k, v in same.items()))

probe = ("import sys; sys.path.insert(0, %r); %s; import field, runs; print(runs.key('field result', field.FIELD_CODE, field.inputs_of(field.g.layout())))")
keys = {k0}
for pre in ("pass", "import lengths"):
    keys.add(subprocess.run([sys.executable, "-c", probe % (HERE, pre)], capture_output=True, text=True, cwd=HERE).stdout.strip().splitlines()[-1])
main = "import runpy, sys; sys.path.insert(0, %r); f = runpy.run_path(%r, run_name='as_main'); import runs; print(runs.key('field result', f['FIELD_CODE'], f['inputs_of'](f['g'].layout())))"
keys.add(subprocess.run([sys.executable, "-c", main % (HERE, os.path.join(HERE, "field.py"))], capture_output=True, text=True, cwd=HERE).stdout.strip().splitlines()[-1])
ok4 = len(keys) == 1
print(f"4. key of the field result in a process with field.py alone, after lengths.py, and with field.py run by path: {len(keys)} distinct value(s)")

t = g.trim()
k_geo = field.geometry_key(g.layout(t))
changed = {n: field.geometry_key(g.layout({**t, n: t[n] + 0.01})) != k_geo for n in field.NAMES}
ok5 = all(changed.values()) and k_geo == field.geometry_key(g.layout())
print("5. geometry key changed by +0.01 mm: " + ", ".join(f"{field.NAMES[n]} {v}" for n, v in changed.items()) + f"; layout() and layout(trim()) the same: {k_geo == field.geometry_key(g.layout())}")
ok = ok1 and ok2 and ok3 and ok4 and ok5
print(f"Whole test {time.time() - t0:.0f} s")
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 2)
