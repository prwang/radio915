/* One panel solve as MUMPS calls it at the top of the tree (U' X = B, U' unit lower, tri x tri, X tri x len) on all threads, through the driver's
 * ztrsm_: Gflop/s per core and the error of the solution. Build: see profile/README.md. */
#include <math.h>
#include <omp.h>
#include <stdio.h>
#include <stdlib.h>
typedef struct { double r, i; } Z;
void ztrsm_(const char *, const char *, const char *, const char *, const int *, const int *, const Z *, const Z *, const int *, Z *, const int *);
int main(int argc, char **argv) {
    int tri = argc > 1 ? atoi(argv[1]) : 1120, len = argc > 2 ? atoi(argv[2]) : 3138, la = tri + 8, lb = tri + 8;
    Z *a = malloc(sizeof(Z) * (size_t)la * tri), *x = malloc(sizeof(Z) * (size_t)lb * len), *b = malloc(sizeof(Z) * (size_t)lb * len), one = {1, 0};
    for (size_t i = 0; i < (size_t)la * tri; i++) a[i] = (Z){(drand48() - .5) / tri, (drand48() - .5) / tri};
    for (size_t i = 0; i < (size_t)lb * len; i++) x[i] = b[i] = (Z){drand48(), drand48()};
    double best = 1e9;
    for (int r = 0; r < (getenv("REP") ? atoi(getenv("REP")) : 5); r++) {
        for (size_t i = 0; i < (size_t)lb * len; i++) x[i] = b[i];
        double t = omp_get_wtime(); ztrsm_("L", "U", "T", "U", &tri, &len, &one, a, &la, x, &lb); t = omp_get_wtime() - t; if (t < best) best = t;
    }
    double e = 0;                                                    /* residual of column 0: U' x - b, with U'(q, c) = a(c, q) for c < q */
    for (int q = 0; q < tri; q++) {
        double r = x[q].r - b[q].r, i = x[q].i - b[q].i;
        for (int c = 0; c < q; c++) { Z u = a[c + (long)q * la], v = x[c]; r += u.r * v.r - u.i * v.i; i += u.r * v.i + u.i * v.r; }
        e = fmax(e, hypot(r, i));
    }
    printf("tri %d len %d: %.4f s, %.1f Gflop/s per core on %d threads, residual %.1e\n", tri, len, best, 4. * tri * tri * len / best / 1e9 / omp_get_max_threads(), omp_get_max_threads(), e);
}
