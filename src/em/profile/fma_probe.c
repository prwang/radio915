/* Vector FMA throughput of one core with no memory access: 24 independent fmla chains (4 pipes x latency 4, with margin), by element and with varied sources as in the kernel. fma_probe seconds [KB] -> flops
 * per ns; with KB, 64 bytes are loaded per 24 fmla from a buffer of that size. Alone it shows the peak of a core; with all cores busy it shows whether the chip throttles vector work without lowering the clock. */
#include <arm_neon.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + 1e-9 * t.tv_nsec; }
int main(int argc, char **argv) {
    double T = atof(argv[1]), t0 = now(), t; long n = 0, kb = argc > 2 ? atol(argv[2]) : 0, off = 0, len = kb * 1024;
    char *buf = aligned_alloc(64, len > 0 ? len : 64); for (long i = 0; i < (len > 0 ? len : 64); i++) buf[i] = 1;
    __asm__ volatile("fmov v0.2d, #1.0\n fmov v1.2d, #0.5\n fmov v2.2d, #1.0\n fmov v3.2d, #0.5\n fmov v4.2d, #1.0\n fmov v5.2d, #0.5\n fmov v6.2d, #1.0\n fmov v7.2d, #0.5" ::: "v0", "v1", "v2", "v3", "v4", "v5", "v6", "v7");
    do {
        for (int r = 0; r < 100000; r++) {
            if (kb) {                                           /* with 64 bytes loaded per 24 fmla, from a buffer of kb KB, as the kernel loads its operands */
                __asm__ volatile("ldp q0, q1, [%0]\n ldp q2, q3, [%0, #32]" :: "r"(buf + off) : "v0", "v1", "v2", "v3");
                off = off + 64 < len ? off + 64 : 0;
            }
            __asm__ volatile("fmla v8.2d, v0.2d, v4.d[0]\n" "fmla v9.2d, v1.2d, v4.d[1]\n" "fmla v10.2d, v2.2d, v4.d[0]\n" "fmla v11.2d, v3.2d, v4.d[1]\n" "fmla v12.2d, v0.2d, v4.d[0]\n" "fmla v13.2d, v1.2d, v4.d[1]\n" "fmla v14.2d, v2.2d, v5.d[0]\n" "fmla v15.2d, v3.2d, v5.d[1]\n" "fmla v16.2d, v0.2d, v5.d[0]\n" "fmla v17.2d, v1.2d, v5.d[1]\n" "fmla v18.2d, v2.2d, v5.d[0]\n" "fmla v19.2d, v3.2d, v5.d[1]\n" "fmla v20.2d, v0.2d, v6.d[0]\n" "fmla v21.2d, v1.2d, v6.d[1]\n" "fmla v22.2d, v2.2d, v6.d[0]\n" "fmla v23.2d, v3.2d, v6.d[1]\n" "fmla v24.2d, v0.2d, v6.d[0]\n" "fmla v25.2d, v1.2d, v6.d[1]\n" "fmla v26.2d, v2.2d, v7.d[0]\n" "fmla v27.2d, v3.2d, v7.d[1]\n" "fmla v28.2d, v0.2d, v7.d[0]\n" "fmla v29.2d, v1.2d, v7.d[1]\n" "fmla v30.2d, v2.2d, v7.d[0]\n" "fmla v31.2d, v3.2d, v7.d[1]\n"  ::: "v8", "v9", "v10", "v11", "v12", "v13", "v14", "v15", "v16", "v17", "v18", "v19", "v20", "v21", "v22", "v23",
                             "v24", "v25", "v26", "v27", "v28", "v29", "v30", "v31");
        }
        n += 100000L * 24 * 4;
    } while ((t = now() - t0) < T);
    double s = 0;
    printf("%.1f\n", n / t / 1e9 + 0 * s);
}
