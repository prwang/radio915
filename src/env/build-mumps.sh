#!/bin/bash
# MUMPS from source with symmetric updates through zgemmt_ (src/em/mumps_ports.c), static libraries into ~/opt/mumps-gemmt/lib. Takes about a minute.
# Needs install-mumps.sh (METIS, OpenBLAS). mumps-arrowheads.patch: each thread used to scan every matrix entry to find its own.
# Symmetric updates through zgemmt_ save the 15 % of work above the diagonal (src/em/profile/ANALYSIS.md).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
P=$HOME/opt/mumps; Q=$HOME/opt/mumps-gemmt; SRC=$HOME/opt/src/MUMPS_5.8.2
[ -d "$SRC" ] || { mkdir -p "$HOME/opt/src"; curl -sSfL https://mumps-solver.org/MUMPS_5.8.2.tar.gz | tar xz -C "$HOME/opt/src"; }
rm -rf "$Q"; mkdir -p "$Q"; cp -r "$SRC" "$Q/build"; cd "$Q/build"
patch -p1 < "$HERE/mumps-arrowheads.patch"            # entries distributed in one parallel pass (ANALYSIS.md)
cat > Makefile.inc <<END
LPORDDIR = \$(topdir)/PORD/lib/
IPORD = -I\$(topdir)/PORD/include/
LPORD = -L\$(LPORDDIR) -lpord
ORDERINGSF = -Dpord -Dmetis
ORDERINGSC = \$(ORDERINGSF)
LORDERINGS = -L$P/lib -lmetis \$(LPORD)
IORDERINGSC = -I$P/include \$(IPORD)
LIBEXT_SHARED = .so
SONAME = -soname
SHARED_OPT = -shared
FPIC_OPT = -fPIC
LIBEXT = .a
OUTC = -o # keep the space
OUTF = -o # keep the space
RM = /bin/rm -f
CC = gcc
FC = gfortran
FL = gfortran
AR = ar vr # keep the space
RANLIB = ranlib
INCSEQ = -I\$(topdir)/libseq
LIBSEQ = -L\$(topdir)/libseq -lmpiseq
LIBBLAS = -L$P/lib -lopenblas
CDEFS = -DAdd_
OPTF = -O3 -mcpu=native -fopenmp -fallow-argument-mismatch -DGEMMT_AVAILABLE
OPTC = -O3 -mcpu=native -fopenmp -I.
OPTL = -O3 -fopenmp
INCS = \$(INCSEQ)
LIBS = \$(LIBSEQ)
LIBSEQNEEDED = libseqneeded
END
make -j"$(nproc)" prerequisites
make -j"$(nproc)" -C src z
mkdir -p "$Q/lib"; cp lib/libzmumps.a lib/libmumps_common.a lib/libpord.a libseq/libmpiseq.a "$Q/lib"
[ "$(nm "$Q/lib/libzmumps.a" | grep -c 'U zgemmt_')" -gt 0 ]
echo BUILD_OK
