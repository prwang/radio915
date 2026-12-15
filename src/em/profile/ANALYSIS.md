# Speed of the MUMPS factorisation

Matrix: stage 05 field model, order 3, 1,789,842 unknowns, 76.0 M entries, 915 MHz. 16 cores Neoverse-V3. Peak of one core: 4 vector pipes × 2 doubles × 2 (fused
multiply-add) = 16 flops per cycle at 3.26 GHz, 52.2 Gflop/s; **834 Gflop/s in all**. The clock is measured, not taken from a data sheet: `perf stat` cycles divided
by task clock gives 3.26 GHz for one kernel alone and for 16 kernels at once.

**Now: 8.7 s, 524 Gflop/s on 15.0 cores, 63 % of the peak, 15.6 GB** (median of 3 runs; runs of one build differ by up to 4 Gflop/s). With the conda-forge MUMPS and the
kernels of OpenBLAS the same matrix takes 16.7 s at 305 Gflop/s.

## What gives the speed

Measured one after the other (`bench.sh`, median of 3), each row with all rows above it. Difference: largest change of the 8 × 8 port result against the first row.

| Step | Factorisation | Gflop/s | Difference |
|---|---|---|---|
| conda-forge MUMPS, OpenBLAS kernels, our tiling over threads | 16.7 s | 305 | |
| Cheap `cabs` in the pivot search; OpenBLAS held on one thread, so it does not poll | 16.5 s | 308 | 3·10⁻¹¹ |
| Own matrix-product kernel, `zgemm_split.h` | 13.4 s | 380 | 1·10⁻¹⁰ |
| `KEEP(399)` = 1: entries distributed without the global OpenMP lock, which spins | 13.1 s | 388 | 1·10⁻¹⁰ |
| `KEEP(468)` = 1: pivots searched inside the block, no parallel region per pivot; no delayed pivots, 10 % less work | 11.4 s | 399 | 4·10⁻¹⁰ |
| MUMPS from source with symmetric updates (`zgemmt_`), `src/env/build-mumps.sh` | 10.5 s | 433 | 6·10⁻¹⁰ |
| Triangular solves of the panels on the same kernel | 9.7 s | 472 | 7·10⁻¹⁰ |
| Panel solves by halves of the triangle (updates with an inner dimension of half the triangle, not 24); the transposed triangle copied by all threads | 9.1 s | 498 | 7·10⁻¹⁰ |
| Matrix entries into the fronts in one parallel pass (`src/env/mumps-arrowheads.patch`; each of the 16 threads used to read every entry to find its own) | 9.1 s | 503 | 7·10⁻¹⁰ |
| Symmetric updates at the top of the tree: A and B packed once per depth slice into shared buffers, then tiles of 96 (`zgemm_tiles`) | 8.9 s | 514 | 7·10⁻¹⁰ |
| Panel solves at the top: one strip of columns per thread through the whole triangle, no barrier; buffer of the transposed triangle kept per thread (a new block per call was zeroed by the kernel each time); OpenBLAS for fewer than 16 columns, where copying the triangle costs more than it saves | 8.7 s | 524 | 7·10⁻¹⁰ |

The rows from "Triangular solves" on were measured on the same machine type after a restart: the previous build gave 472 Gflop/s there, as before.

No effect, measured: block sizes `KEEP(420)` = 96, 192, 256 and inner panel widths `KEEP(6)` = 48, 64, 96 of MUMPS; GNU instead of LLVM OpenMP; prefetching C in the
kernel; kernel blocks (KC, MC) = (384, 192), (512, 128), (384, 288), (192, 256), and A blocks small enough for L1, (128, 24), (192, 16), (128, 48), instead of (256, 192); tiles of 360 or 480 for the symmetric updates (worse, 490);
packing once per call for every product inside the subtrees (464); shared-buffer tiles for the parallel general products; one-thread panel solves over all columns
at once; the top-level panel solves by halves on all threads with shared packing (1 to 3 % slower than one strip per thread, `trsm_test.c`); an own
row-by-row solve for 8 columns (half the speed of OpenBLAS); MUMPS' diagonal scaling instead of its automatic choice (`ICNTL(8)` = 1). Without any scaling (`ICNTL(8)` = 0) the factorisation is 0.15 s shorter; it is
not used, because scaling protects the pivots of matrices other than this one.

**The kernel.** OpenBLAS reads complex numbers with `ld2`, whose extra vector operations compete with the arithmetic, and its 4 × 4 block reaches 30.5 Gflop/s on one core.
`zgemm_split.h` packs real and imaginary parts separately and uses a 4 × 6 block: 47.1 Gflop/s alone on one core, **90 % of the peak of a core**; 16 copies at once
on 16 cores 41.5 Gflop/s each, 80 % (`zgemm_split_test.c`; issue model: `kernel_model.py`). Results equal OpenBLAS within rounding (`check_blas.c`).

**What 16 busy cores can do.** The cores slow down when many of them compute at once, with nothing shared between them. Measured with `fma_probe.c` (24
independent `fmla` per step, optionally 64 bytes loaded per step from a buffer of the given size), `kernel_load.c` (the kernel on its own data) and `clock_probe.c`
(a chain of dependent integer adds, the true clock independent of the cycle counter), per core, in % of the peak at the measured 3.29 GHz:

| Busy cores | 1 | 2 | 4 | 6 | 8 | 10 | 12 | 14 | 16 |
|---|---|---|---|---|---|---|---|---|---|
| `fmla` with loads from a 32 KB buffer (in L1) | 100 | 100 | 100 | 100 | 100 | 94 | 91 | 88 | 86 |
| `fmla` with loads from a 1 MB buffer (in L2) | 97 | 97 | 93 | 86 | 83 | 81 | 79 | 78 | 77 |
| The kernel on 96 × 48 × 128 (in L2) | 89 | 89 | 89 | | 87 | | 80 | | 77 |

- It is not memory: the kernel case reads 0.2 lines per 1000 cycles from beyond L2, and the L1 case nothing; each core's L1 and L2 are its own.
- It is not the clock: the integer chain runs at 3.29 GHz alone and 3.28 GHz beside 15 busy kernels, and the cycle counter gives 3.26 GHz in both cases.
- It is not stolen time: the steal counter of `/proc/stat` stays at 0.
- It is not the arithmetic alone: `fmla` without loads holds 90 % on all 16 cores. With loads, the back end stalls three times as often on 16 cores (15.6
  against 5.3 cycles in 100), and not on memory (`stall_backend_mem` 0.05 in 100).
- It repeats to 0.1 %: five runs of the L1 case on 16 cores gave 86.2 to 86.3 %.

- The kernel's loads hit L1: on 16 cores, 0.06 lines per kernel step (4 × 6 block, one step of depth, about 5 loads) are demand misses of L1, about 1 % of the loads,
  because the prefetches bring A into L1 before it is used. L2 serves 1.6 lines per step, which is that prefetch stream. Blocks of A small enough to stay in L1
  (24 rows × 128) do not lower the L2 accesses (1.5 lines per step), raise the demand misses to 0.23 and run at 74 to 77 % on 16 cores, the same. So whether less
  L2 traffic would lift the kernel toward the 86 % of the L1 case is not shown: no blocking tried lowers it.

So the machine limits the activity of its cores when more than 4 to 8 of them load and compute at full rate, below the clock and outside our process; the cause
is not visible from inside the virtual machine (the chip's power management or the host). **For this kind of work, 16 cores deliver about 77 to 86 % of the
834 Gflop/s, 640 to 720 Gflop/s, not 834.** No program on this machine can go above that.

**One version.** Every call MUMPS makes has one route, fixed by its shape from the measurements above; there are no switches and no fallback paths.
- `zgemm_`: inside a parallel region or below 3·10⁵ (m n k), one thread; otherwise tiles over all threads. Each tile: our kernel if neither operand is
  transposed and m ≥ 8, n ≥ 6, k ≥ 8, OpenBLAS otherwise (packing costs more than it saves on smaller blocks).
- `zgemmt_` (upper triangle): one call on one thread inside a parallel region or below 6·10⁵; otherwise `zgemm_tiles`, tiles of 96 on all threads.
- `ztrsm_`: MUMPS' panel solve (left, upper, transposed, unit, alpha 1) with a triangle of 96 or more and 16 or more columns goes through the copied triangle by
  halves, one strip of columns per thread; every other solve is OpenBLAS.
- Beta other than 0 or 1, or no memory for the packed blocks, stops the run with a message; MUMPS passes only 0 and 1. The driver links our MUMPS build by the path of
  its libraries, so a missing build stops the build of the driver instead of linking another MUMPS.

**Correctness of the driver's products.** `check_blas.c` compares `zgemm_`, `zgemmt_` and `ztrsm_` in full against OpenBLAS at sizes that are no multiples of the
blocks, on one and on 16 threads, beta 0 and 1: largest relative difference 2.2·10⁻¹⁵, and `zgemmt_` writes no entry more than 8 rows below the diagonal
(`check_blas.txt`). Through the field solver (`check_field.py`, Murata's fixture, 46,239 unknowns, three frequencies): Z11 at 915 MHz 2.483099 − 132.532854j, reciprocity
1.3·10⁻¹⁵. On the large matrix the port result equals the reference of the first row of the table above (conda-forge MUMPS, OpenBLAS products) to 7·10⁻¹⁰.

**Waits.** The driver sets the sleeping-wait environment itself and restarts once, because the OpenMP library reads it before `main`; without it 10 % of the cycles were
spent polling when a caller dropped the variables. No wait loop is above 0.3 % of the cycles (`flat.txt`).

## Where the rest goes

The 16 cores over the factorisation, from the start and end of every BLAS call (`accounting.py`, trace `calls.csv.gz`, `trace_run.txt`):

| | core-s | |
|---|---|---|
| Useful flops at the peak | 87.0 | 62.5 % |
| BLAS below the peak: kernel at 80 % of the peak under load, packing, tiles, barriers | 32.3 | 23.2 % |
| Subtrees: outside BLAS (assembly, copies, pivots) | 5.0 | 3.6 % |
| Subtrees: waiting for the last thread | 2.6 | 1.9 % |
| Top of the tree: between BLAS calls | 7.3 | 5.2 % |
| Before the subtrees: scaling, entries into the fronts | 5.1 | 3.7 % |
| After the last front | 0.3 | 0.2 % |

Hardware counters of the same factorisation, by code area (`pipeline.sh` records it ten times with two counters each; `pipeline.py` → `pipeline.txt`). The
core issues 10 slots per cycle; the counts are in user mode, so sleeping threads (1.0 of 16 cores) do not appear in them.

| | All | Own kernel | OpenBLAS | MUMPS, other | METIS |
|---|---|---|---|---|---|
| Share of the cycles | 100 % | 78.0 % | 5.6 % | 10.9 % | 3.7 % |
| Flops per cycle (peak 16) | 10.2 | **12.6** | 6.5 | 0.2 | 0.05 |
| Slots retiring / bad speculation | 38 / 1.0 % | 42 / 0 % | 40 / 0.4 % | 20 / 1.9 % | 15 / 21 % |
| Slots empty for the front end / back end | 19 / 42 % | 19 / 39 % | 30 / 29 % | 10 / 69 % | 30 / 34 % |
| Cycles with nothing issued, of them waiting for memory | 25 %, 8 % | 17 %, 3 % | 22 %, 9 % | 68 %, 36 % | 40 %, 12 % |
| Mispredicted branches per 1000 cycles | 1.2 | 0.06 | 0.2 | 1.7 | 25 |
| L2 refills / misses per 1000 cycles | 15 / 1.2 | 10 / 0.4 | 18 / 2.0 | 47 / 5.2 | 16 / 3.5 |

- **The largest loss is the kernel inside MUMPS**: 12.6 flops per cycle, 79 % of the peak, on 78 % of the cycles. That is what 16 busy cores allow (77 to 86 %,
  above), not caches shared between cores. Isolated tests of the products MUMPS calls at the top (`syrk_test.c`, `trsm_test.c`) reach 37 to 40 Gflop/s per core,
  which is what they do inside MUMPS. Within the BLAS calls the losses are: symmetric updates at 74 to 76 % (22 core-s lost against the peak, of which the limit of
  the machine takes most), panel solves at 57 to 70 % (11 core-s against the peak; 5 core-s against the 41 Gflop/s per core that 16 busy cores allow,
  spread over 200,000 small calls, half of them with 8 columns, where OpenBLAS is used), small products (3 core-s).
- **Mispredicted branches and pipeline flushes are not the problem**: 1.0 % of the slots in all. METIS mispredicts much (21 % of its slots), but it is 4 % of the cycles.
- **Memory**: 35 GB come from beyond L2 over the whole run, a few GB/s, far below what the machine delivers. MUMPS' own code (11 % of the cycles) waits for memory
  in 36 % of its cycles, 4 % of all cycles. It is not a chain of dependent loads: the assembly (`ZMUMPS_LDLT_ASM_NIV12`) reads the index array and the child's block
  in order and **stores** into the parent front at the indexed places, and the copies (`ZMUMPS_COPY_CB_LEFT_TO_RIGHT`, `ZMUMPS_PERFORM_COPIES`) move contribution
  blocks. Each written line is used once and first has to be fetched into the cache; the core stalls when its store buffer is full of such lines. The kernel of the
  operating system takes 1.1 % of the samples, 0.4 % zeroing new pages.
- **Who waits for whom in the algorithm**: a front can be factored only after all its children have been assembled into it, so the top of the tree is a chain of
  fronts, each on all 16 threads. Within a front, every parallel product ends at a barrier that waits for its slowest tile, and about 3000 products and solves at the
  top are too small to fill 16 cores (half of them have 8 columns). Waking a sleeping thread costs about as much as such a product.
- **Before the subtrees** (0.34 s): MUMPS' iterative scaling (0.15 s on about 10 cores) and the distribution of the entries into the fronts (0.18 s).

Against what the machine can deliver on 16 cores (about 680 Gflop/s for work that loads from L2, the middle of the range above), the factorisation reaches 77 %.
What remains is spread thin: the panel solves (5 core-s against that limit), the barriers and small products at the top (5 %), scaling (2 %), assembly and copies inside MUMPS
(4 %). **Estimated ceiling for this matrix without changing MUMPS' algorithm: about 65 % of the 834 Gflop/s.**

## Open

- METIS orders on one core: 6.9 s, once per mesh. With one frequency per mesh it is the largest serial part of a solve.
- Whether `KEEP(468)` = 1 stays accurate for every matrix: the port result is compared here for one. The reciprocity error printed by `fem.py` watches it.
