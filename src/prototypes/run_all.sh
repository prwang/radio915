#!/bin/sh
# Re-run every prototype and refresh results/. Each program runs under the 45 s hard limit of src/CLAUDE.md.
# Order matters for stage 05: the output network first (it writes |Z(3f)| and its loss), then the drive, the budget and
# the tuning ranges, which read the network's result file.
set -e
cd "$(dirname "$0")"
mkdir -p results
for s in microstrip epc2038_sizing epc2038_iv meander_inductor output_network_printed final_stage_drive efficiency_budget output_network_tuning vrm_spec pll_loop_filter vco_tank iq_combiner modulator_level dac_sample_rate fcc_psd digital_if if_filter digital_if_table digital_if_active diode_ring digital_if_final; do
  echo "running $s.py"; timeout 45 python3 "$s.py" > "results/$s.txt"
done
for k in 78 156 182; do
  echo "running digital_if_switch.py $k"; timeout 45 python3 digital_if_switch.py $k > "results/digital_if_switch_$k.txt"
done
