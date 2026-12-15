/* True clock of one core: a chain of dependent 1-cycle integer adds (4 per loop step), timed by the wall clock, independent of the cycle counter.
 * clock_probe seconds -> GHz. Run alone and beside busy cores. */
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + 1e-9 * t.tv_nsec; }
int main(int argc, char **argv) {
    double T = atof(argv[1]), t0 = now(), t; unsigned long x = 1, n = 0;
    do {
        for (int i = 0; i < 1000000; i++) __asm__ volatile("add %0, %0, #1\n add %0, %0, #1\n add %0, %0, #1\n add %0, %0, #1" : "+r"(x));
        n += 4000000;
    } while ((t = now() - t0) < T);
    printf("%.3f\n", n / t / 1e9 + 0 * x);
}
