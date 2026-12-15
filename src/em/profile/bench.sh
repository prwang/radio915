#!/bin/bash
# One line per variant of the MUMPS driver on the matrix in src/em/cache/bench: factorisation, cores, rate, delayed pivots, difference to the reference result.
# Usage: bench.sh <label> <binary> [MUMPS_KEEP]      The first label "ref" stores the reference. Run alone on the machine.
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=$(nproc) OPENBLAS_NUM_THREADS=1 OMP_WAIT_POLICY=passive GOMP_SPINCOUNT=0 KMP_BLOCKTIME=0
out=$(MUMPS_KEEP=$3 "$2" cache/bench 0 50000 0 2>&1) || { echo "$1 FAILED: $out"; exit 1; }
[ "$1" = ref ] && cp cache/bench/zout.bin cache/bench/ref.bin
echo "$1 | $(echo "$out" | sed -n 's/^analysis \([0-9.]* s\).*/analysis \1/p') |$(echo "$out" | sed -n 's/^frequency.*; factorisation/ factorisation/p') | difference $(python3 -c "
import numpy as n; a,b=[n.fromfile(f,complex) for f in ('cache/bench/ref.bin','cache/bench/zout.bin')]; print('%.1e'%(abs(a-b).max()/abs(a).max()))")"
