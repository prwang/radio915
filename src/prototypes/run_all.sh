#!/bin/sh
# Re-run every prototype and refresh results/. Each program runs under the 45 s hard limit of src/CLAUDE.md.
# Order matters for stage 05: the output network first (it writes |Z(3f)| and its loss), then the drive, the budget and
# the tuning ranges and the end-to-end run, which read the result files of the network and of its field solution. The network's efficiency floor
# is the break-even that efficiency_budget.py wrote on its last run (results/efficiency_budget.json); it moves with the drive by hundredths of a point.
set -e
cd "$(dirname "$0")"
mkdir -p results
for s in microstrip epc2038_sizing epc2038_iv meander_inductor output_network_printed final_stage_drive efficiency_budget output_network_tuning stage05_end_to_end test_drain_hb vrm_spec pll_loop_filter vco_tank iq_combiner modulator_level dac_sample_rate fcc_psd; do
  echo "running $s.py"; timeout 45 python3 "$s.py" > "results/$s.txt"
done
