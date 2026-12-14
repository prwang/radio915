# Profile of one MUMPS factorisation

Matrix: stage 05 field model, order 3, 950,373 unknowns, 40.2 M entries, one frequency. 16 cores Neoverse-V3, about 3.1 GHz under load, 4 × 128-bit SIMD:
theoretical peak 16 flops per cycle, about 50 Gflop/s per core and 800 Gflop/s in all. Program `src/em/mumps_ports.c`, settings in `fem.py` (`THREADS`).

| File | Content |
|---|---|
| `trace_run.txt`, `calls.csv.gz` | Undisturbed run: 5.1 s factorisation, 258 Gflop/s on 13.2 cores. Every `zgemm_` / `ztrsm_` call of MUMPS: start, end, OpenMP thread, inside a parallel region or not, kind (g one-threaded, G tiled over threads, t ztrsm), m, n, k. Build with `-DTRACE` |
| `samples.csv.gz` | 997 Hz samples: thread, time, function. `flat.txt`: the same by function; `callgraph.txt`: 99 Hz with callers; `kernel_annotate.txt`: hot instructions of the `zgemm` kernel |
| `mumps_set*.txt` | Counters of the whole run: cycles, instructions, r80C1 fixed-width flops, r80C0 SVE flops, r74 SIMD instructions, r3D/r3F stalled and issued slots, stalls, r03 L1D refills, r17 L2D refills, r13 memory accesses. The counter groups slow the run down to 11.6 s: use ratios, not times |
| `zgemm_t1_*`, `zgemm_t16_*`, `zgemm_peak.c` | The same counters for a plain 1500 × 1500 `zgemm` on 1 and 16 cores: 29.4 and 432 Gflop/s |
| `sched.txt` | Context switches, futex calls |
