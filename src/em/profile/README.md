# Profile of one MUMPS factorisation

Matrix, machine and findings: `ANALYSIS.md`. Program: `src/em/mumps_ports.c`.

| File | Content |
|---|---|
| `bench.sh` | One line per variant of the driver on the matrix in `src/em/cache/bench` (a copy of `src/em/cache/sys` after a solve): time, cores, rate, difference to the reference |
| `trace_run.txt`, `calls.csv.gz`, `accounting.py` | Every BLAS call of MUMPS in one factorisation (build with `-DTRACE`): start, end, OpenMP thread, inside a parallel region or not, kind (g product on one thread, G tiled over threads, S symmetric update, t triangular solve), m, n, k; and where the core-seconds go |
| `pipeline.sh`, `pipeline.py`, `pipeline.txt` | Pipeline slots, stalls, branches and cache refills by code area, from ten recordings with two counters each |
| `flat.txt`, `counters.txt` | Cycles by function, sampled at 997 Hz; flops, cycles, instructions and context switches of the whole run (three counters at once: perf rotates them, which adds about 5 s of system time and 0.7 s to the factorisation; the ratios hold) |
| `zgemm_split_test.c`, `kernel_model.py` | Test and issue model of the kernel `../zgemm_split.h` |
| `syrk_test.c`, `trsm_test.c` | One symmetric update and one panel solve as MUMPS calls them at the top of the tree, on all threads, through the driver: Gflop/s per core (and the residual of the solve) in a tenth of a second, to tune tiles and blocks without a factorisation |
| `fma_probe.c`, `kernel_load.c`, `clock_probe.c` | What 16 busy cores can do: vector multiply-adds with and without loads, the kernel on its own data, and the true clock from a chain of integer adds; run 1 to 16 copies at once (`ANALYSIS.md`) |
| `check_blas.c`, `check_blas.txt` | The driver's `zgemm_`, `zgemmt_`, `ztrsm_` against OpenBLAS in full, at sizes that are no multiples of the blocks, on 1 and 16 threads; `zgemmt_` must not write more than 8 rows below the diagonal |
| `check_field.py` | The same small field model (Murata's fixture, three frequencies) through two drivers: reciprocity and the difference of Z |
| `zgemm_t1_*`, `zgemm_t16_*`, `zgemm_peak.c` | Counters of a plain 1500 × 1500 `zgemm` of OpenBLAS on 1 and 16 cores: 29.4 and 432 Gflop/s |

The C tests link the driver as a library (`main` renamed), from `src/em`:

    P=~/opt/mumps; Q=~/opt/mumps-gemmt; L="$Q/lib/libzmumps.a $Q/lib/libmumps_common.a $Q/lib/libpord.a $Q/lib/libmpiseq.a -L$P/lib -Wl,-rpath,$P/lib -lmetis -lopenblas -lgfortran -lm"
    gcc -O3 -mcpu=native -fopenmp -I. -I$P/include -Dmain=driver_main -c mumps_ports.c -o cache/mp_lib.o
    gcc -O3 -mcpu=native -fopenmp -I$P/include profile/check_blas.c cache/mp_lib.o -o cache/check_blas $L     # likewise syrk_test.c, trsm_test.c
    KMP_BLOCKTIME=0 OMP_WAIT_POLICY=passive timeout 45 cache/check_blas
