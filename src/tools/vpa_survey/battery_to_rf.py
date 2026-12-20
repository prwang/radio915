"""Backlog item 24: battery-to-RF at the design point with each V_PA converter efficiency (efficiency_budget.system, final_stage_drive.at_power).
Reads the stored design's programs; writes nothing into src/prototypes/results (efficiency_budget.py's own main is not run)."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "prototypes"))
import efficiency_budget as eb
from final_stage_drive import at_power, I_DQ
from epc2038_sizing import P_ANT_MIN, V_PA_NOM

r = at_power(P_ANT_MIN, V_PA_NOM, I_DQ, 25.0, {}, 1.0)
cases = {"TPS63070 Fig 14, 110 mA (the budget's figure)": eb.ETA_VRM_READ,
         "TPS63070 Fig 14, 100 mA": {3.0: 0.8469, 3.7: 0.8507, 4.2: 0.8534},
         "TPS61379-Q1 Fig 7-2, 2.2 MHz FPWM (read)": {3.0: 0.8602, 3.7: 0.8590, 4.2: 0.8581}}
est = json.load(open(os.path.join(HERE, "loss_estimate.json")))
for k, v in est.items():
    cases[k + " (estimate)"] = {float(a): b for a, b in v.items()}
for name, e in cases.items():
    print(f"{name:55s} " + "  ".join(f"{v:.1f} V: eta {e[v]*100:5.1f} % -> {eb.system(r, e[v])[2]*100:5.2f} %" for v in (3.0, 3.7, 4.2)))
print(f"slope at 3.7 V: {(eb.system(r, 0.95)[2] - eb.system(r, 0.85)[2]) / 0.10:.3f} points of battery-to-RF per converter point")
