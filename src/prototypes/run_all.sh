#!/bin/sh
# Re-run every prototype and refresh results/. Each program runs under the 45 s hard limit of src/CLAUDE.md.
# Order matters. The output network first (it writes |Z(3f)| and its loss), then the drive of the final; the digital IF modulator (filter,
# patterns, ring, chain), which reads the drive and writes the driver's input from the SAWs; the budget, which reads the drive and the chain;
# the input stage, which reads the drive and the budget; the tuning ranges and the end-to-end run, which read the result files of the network
# and of its field solution; the VCO tank before the PLL loop filter, which reads its Kvco range. The network's efficiency floor and the
# driver's input are those that efficiency_budget.py and digital_if_chain.py wrote on their last run (results/efficiency_budget.json,
# results/digital_if_chain.json); the floor moves with the drive by hundredths of a point.
set -e
cd "$(dirname "$0")"
mkdir -p results
for s in microstrip epc2038_sizing epc2038_iv meander_inductor output_network_printed final_stage_drive if_filter digital_if_table diode_ring digital_if_chain efficiency_budget input_stage output_network_tuning stage05_end_to_end test_drain_hb vrm_spec vco_tank pll_loop_filter fcc_psd; do
  echo "running $s.py"; timeout 45 nice -n 19 ~/opt/ngsolve-venv/bin/python "$s.py" > "results/$s.txt"
done
