"""Copper of the last build in which every stage was routed inside (commit 35890e7, 19 December 2026, first floor
plan, 0 open connections inside stages), saved in board coordinates so that `routing.py` can carry each stage block's
internal routing over as a rigid unit (`units.py`). Run once: python3 extract_units.py  (needs git)."""
import json
import os
import subprocess
import tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
COMMIT = "35890e7"
OX, OY = 40.0, 40.0


def main():
    src = subprocess.run(["git", "show", f"{COMMIT}:src/pcb/tx915_frontend.kicad_pcb"], cwd=HERE, check=True,
                         capture_output=True).stdout
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "b.kicad_pcb")
        open(p, "wb").write(src)
        b = pcbnew.LoadBoard(p)
    mm = lambda v: round(pcbnew.ToMM(v), 4)
    tracks, fps = [], {}
    for t in b.GetTracks():
        if t.GetClass() != "PCB_TRACK":
            continue                              # vias: all ground, made again by routing.gnd_vias
        s, e = t.GetStart(), t.GetEnd()
        tracks.append([t.GetNetname(), mm(s.x) - OX, mm(s.y) - OY, mm(e.x) - OX, mm(e.y) - OY, mm(t.GetWidth())])
    for f in b.GetFootprints():
        pos = f.GetPosition()
        fps[f.GetReference()] = [mm(pos.x) - OX, mm(pos.y) - OY, round(f.GetOrientationDegrees(), 3)]
    out = os.path.join(HERE, "units", f"copper_{COMMIT}.json")
    json.dump({"commit": COMMIT, "footprints": fps, "tracks": tracks}, open(out, "w"), indent=0)
    print(out, len(tracks), "tracks,", len(fps), "footprints")


if __name__ == "__main__":
    main()
