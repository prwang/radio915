#!/bin/bash
# METIS, OpenBLAS and the MUMPS headers for src/em/mumps_ports.c, into ~/opt/mumps; build-mumps.sh then builds MUMPS itself. No root, no MPI. Prebuilt for arm64 by conda-forge: one process, OpenMP, METIS ordering
# (the MUMPS package of Ubuntu has neither threads nor METIS). OpenBLAS is called with one thread per call (see mumps_ports.c).
set -euo pipefail
P=$HOME/opt/mumps; M=$HOME/opt/micromamba
if [ ! -x "$M/bin/micromamba" ]; then
  mkdir -p "$M"; curl -sSfL https://micro.mamba.pm/api/micromamba/linux-aarch64/latest | tar xj -C "$M" bin/micromamba
fi
"$M/bin/micromamba" create -y -q -r "$M" -p "$P" -c conda-forge --override-channels mumps-seq=5.8.2 'libopenblas=0.3.34=*openmp*' openblas=0.3.34
ls "$P"/lib/libzmumps_seq* "$P"/include/zmumps_c.h
echo INSTALL_OK
