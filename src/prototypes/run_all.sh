#!/bin/sh
# Re-run every prototype and refresh results/. Each program runs under the 45 s hard limit of src/CLAUDE.md.
# Order matters: the output network first (it writes |Z(3f)| and its loss), then the drive of the final; the digital IF modulator
# (filter, patterns, ring, chain), which reads the drive; the budget, which reads the drive and the chain; the tuning ranges, which read the
# network's result file; the VCO tank before the PLL loop filter, which reads its Kvco range.
set -e
cd "$(dirname "$0")"
mkdir -p results
for s in microstrip epc2038_sizing epc2038_iv meander_inductor output_network_printed final_stage_drive if_filter digital_if_table diode_ring digital_if_chain efficiency_budget output_network_tuning vrm_spec vco_tank pll_loop_filter fcc_psd; do
  echo "running $s.py"; timeout 45 python3 "$s.py" > "results/$s.txt"
done
