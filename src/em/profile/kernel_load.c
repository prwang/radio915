/* The kernel on its own data, repeated: kernel_load m n k seconds. Run one copy, then 16 copies at once, to see what running all cores costs.
 * m = 192, n = 96, k = 256 stays in the 2 MB L2 of each core (A 0.75 MB, B 0.38 MB, C 0.29 MB); 1000 1000 600 does not. */
#include <omp.h>
#include <stdio.h>
#include <stdlib.h>
#include "../zgemm_split.h"
int main(int argc, char **argv) {
    int m = atoi(argv[1]), n = atoi(argv[2]), k = atoi(argv[3]); double T = atof(argv[4]), al[2] = {-1, 0}, be[2] = {1, 0};
    double *a = malloc(16. * m * k), *b = malloc(16. * k * n), *c = calloc((size_t)m * n, 16);
    for (long i = 0; i < 2L * m * k; i++) a[i] = drand48(); for (long i = 0; i < 2L * k * n; i++) b[i] = drand48();
    long r = 0; double t0 = omp_get_wtime(), t;
    do { zgemm_split(m, n, k, al, a, m, b, k, be, c, m, 0); r++; } while ((t = omp_get_wtime() - t0) < T);
    printf("%.1f\n", 8. * m * n * k * r / t / 1e9);
}
