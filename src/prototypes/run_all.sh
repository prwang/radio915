#!/bin/sh
# Re-run every prototype and refresh results/. Each program runs under the 45 s hard limit of src/CLAUDE.md.
# Order matters. The output network first (it chooses the network, the driver's current and the LO level at the mixer, and writes |Z(3f)| and
# its loss), then the drive of the final; the digital IF modulator (filter, patterns, ring, chain): the ring's table against the LO level, and the
# chain at the network's LO level, which writes the driver's input against the LO level and checks the masks; the budget, which reads the drive,
# the chain and the network's driver current and LO level; the input stage, which reads the drive and the budget; the tuning ranges and the
# end-to-end run, which read the result files of the network and of its field solution; the VCO tank before the PLL loop filter, which reads its
# Kvco range. The V_PA converter's power-save check (vpa_pfm) reads the budget, the chain, the network and the PLL's Kvco, and writes the bursts that vrm_spec reads. The network reads the driver's input table and the budget's break-even (information) as digital_if_chain.py and
# efficiency_budget.py wrote them on their last run (results/digital_if_chain.json, results/efficiency_budget.json).
set -e
cd "$(dirname "$0")"
mkdir -p results
for s in microstrip epc2038_sizing epc2038_iv meander_inductor output_network_printed final_stage_drive if_filter digital_if_table diode_ring digital_if_chain efficiency_budget input_stage output_network_tuning stage05_end_to_end test_drain_hb vco_tank pll_loop_filter vpa_pfm vrm_spec fcc_psd; do
  echo "running $s.py"; timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python "$s.py" > "results/$s.txt"
done
