/* One symmetric update as MUMPS calls it at the top of the tree (upper triangle of C += A B, n x n, depth k) on all threads, through the
 * driver's zgemmt_: Gflop/s per core, to compare with 16 independent kernels (zgemm_split_test). Build: see profile/README.md. */
#include <complex.h>
#include <omp.h>
#include <stdio.h>
#include <stdlib.h>
typedef struct { double r, i; } Z;
void zgemmt_(const char *, const char *, const char *, const int *, const int *, const Z *, const Z *, const int *, const Z *, const int *, const Z *, Z *, const int *);
int main(int argc, char **argv) {
    int n = argc > 1 ? atoi(argv[1]) : 3066, k = argc > 2 ? atoi(argv[2]) : 968, ld = n + 8;
    Z *a = malloc(sizeof(Z) * (size_t)ld * k), *b = malloc(sizeof(Z) * (size_t)k * ld), *c = malloc(sizeof(Z) * (size_t)ld * n), al = {-1, 0}, be = {1, 0};
    for (size_t i = 0; i < (size_t)ld * k; i++) { a[i] = (Z){drand48(), drand48()}; b[i] = (Z){drand48(), drand48()}; }
    for (size_t i = 0; i < (size_t)ld * n; i++) c[i] = (Z){0, 0};
    double best = 1e9;
    for (int r = 0; r < 5; r++) { double t = omp_get_wtime(); zgemmt_("U", "N", "N", &n, &k, &al, a, &ld, b, &k, &be, c, &ld); t = omp_get_wtime() - t; if (t < best) best = t; }
    printf("n %d k %d: %.3f s, %.1f Gflop/s per core on %d threads\n", n, k, best, 4. * n * (n + 1) * k / best / 1e9 / omp_get_max_threads(), omp_get_max_threads());
}
