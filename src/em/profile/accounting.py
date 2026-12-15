"""Where the 16 cores of the traced factorisation spend their time: python3 accounting.py (reads calls.csv.gz and trace_run.txt, seconds on one core).

Every core-second is put in one row, from the start and end of each BLAS call of MUMPS: subtrees (one front per thread), then the top of the
tree (one front on all threads). "At peak" uses 16 flops per cycle at 3.26 GHz, 52.2 Gflop/s per core: the clock measured with perf under load on
all 16 cores (cycles divided by task clock, ANALYSIS.md). The rows J and E of the trace mark the start and end of each MUMPS job (2: factorisation)."""
import gzip, os, re
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
t = open(os.path.join(HERE, "trace_run.txt")).read()
WALL, CPU, RATE = (float(q) for q in re.search(r"factorisation ([\d.]+) s on ([\d.]+) cores, (\d+) Gflop", t).groups())
CORES, PEAK = 16, 52.2
r = [q.split(",") for q in gzip.open(os.path.join(HERE, "calls.csv.gz"), "rt").read().split()[1:]]
job = {(q[4], q[5]): float(q[0]) for q in r if q[4] in "JE"}
r = [q for q in r if q[4] not in "JE"]
s, e, th, par = (np.array([float(q[i]) for q in r]) for i in range(4))
kind = np.array([q[4] for q in r])
low, d = par == 1, e - s
t2 = e[kind == "S"].max()                                  # the last symmetric update ends the factorisation; triangular solves after it belong to the solution
fac = e <= t2 + 1e-9
low, top = low & fac, (par == 0) & fac
t0, t1 = s[low].min(), s[top].min()
busy, tail = d[low].sum(), sum(t1 - e[low & (th == q)].max() for q in range(CORES))
gap = CORES * (t2 - t1 - d[top].sum())
rows = [("useful flops at peak", WALL * RATE / PEAK), ("BLAS below peak, packing, tiles, barriers", busy + CORES * d[top].sum() - WALL * RATE / PEAK),
        ("subtrees: outside BLAS (assembly, copies, pivots)", CORES * (t1 - t0) - busy - tail), ("subtrees: waiting for the last thread", tail),
        ("top of the tree: between BLAS calls", gap), ("before the subtrees: scaling, entries into the fronts", CORES * (t0 - job["J", "2"])),
        ("after the last front", CORES * (job["E", "2"] - t2))]
print(f"factorisation {WALL} s, {RATE:.0f} Gflop/s on {CPU} cores; phases: before and after {WALL-(t2-t0):.2f} s, subtrees {t1-t0:.2f} s, top {t2-t1:.2f} s (BLAS {d[top].sum():.2f} s)")
for n, v in rows:
    print(f"{n:52s} {v:6.1f} core-s {100*v/CORES/WALL:5.1f} %")
print(f"{'sum':52s} {sum(v for _, v in rows):6.1f} core-s; idle by CPU time {(CORES-CPU)*WALL:.1f}")
