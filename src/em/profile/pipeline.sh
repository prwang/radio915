#!/bin/bash
# Ten recordings of one factorisation, two counters beside the cycles each (more are not available on this machine), into $1/g1.data ... g10.data.
# Then: timeout 45 python3 pipeline.py $1. Run alone on the machine; needs sudo for perf.
cd "$(dirname "$0")/.."; o=${1:-cache}; X="$PWD/cache/mumps_ports $PWD/cache/bench 0 50000 0"; i=0
for g in op_spec,op_retired r3D,r3E br_retired,stall_frontend stall_backend_mem,l1d_cache_refill l2d_cache_lmiss_rd,dtlb_walk r80C1,l1i_cache_refill \
         r3F,br_mis_pred_retired stall_backend,l2d_cache_refill inst_retired,mem_access stall,bus_cycles; do
    i=$((i + 1)); sudo -n perf record -q -F 499 -e "{cycles,$g}:u" -o "$o/g$i.data" -- sudo -n -u "$USER" env OMP_NUM_THREADS=$(nproc) $X > /dev/null
done
sudo -n chown "$USER" "$o"/g*.data
