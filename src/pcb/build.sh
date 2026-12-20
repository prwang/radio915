#!/bin/sh
# Builds the KiCad project of the TX915 front end from design.py and placement.py, then checks it.
# Footprints need the venv python (VCO tank geometry from src/prototypes); the rest runs with the system python3
# (pcbnew), gen_board.py the venv python with KiCad's pcbnew appended. Routing takes about two minutes; it runs at nice 19.
set -e
cd "$(dirname "$0")"
mkdir -p build
gcc -O2 -shared -fPIC -o build/libastar.so astar.c
~/opt/ngsolve-venv/bin/python gen_footprints.py
python3 gen_schematic.py
nice -n 19 ~/opt/ngsolve-venv/bin/python gen_board.py all     # the venv: pa_unit (shapely) places the PA unit
kicad-cli sch erc --severity-all -o build/erc.rpt tx915_frontend.kicad_sch
nice -n 19 kicad-cli pcb drc --schematic-parity --severity-all -o build/drc.rpt tx915_frontend.kicad_pcb
nice -n 19 kicad-cli pcb drc --schematic-parity --severity-all --format json -o build/drc.json tx915_frontend.kicad_pcb
python3 report.py
python3 render.py pictures/top_copper_silk.png F.Cu,F.Silkscreen,F.Fab,Edge.Cuts 600
python3 render.py pictures/l2_ground.png B.Cu,Edge.Cuts 150
kicad-cli pcb render --side top --width 1800 --height 1300 --quality high -o pictures/render_3d_top.png tx915_frontend.kicad_pcb
