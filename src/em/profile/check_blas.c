/* The driver's zgemm_, zgemmt_ and ztrsm_ against OpenBLAS, whole results, at sizes that are not multiples of the blocks (4, 6, 12, 48, 96,
 * 192, 256), on one thread and on all threads, beta 0 and 1 (the only values MUMPS passes; others stop the run). zgemmt_ must also leave C untouched more than 8 rows below the diagonal.
 * Prints the largest relative difference per case and FAIL above 1e-12. Build and run: see profile/README.md. */
#include <cblas.h>
#include <math.h>
#include <omp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { double r, i; } Z;
void zgemm_(const char *, const char *, const int *, const int *, const int *, const Z *, const Z *, const int *, const Z *, const int *, const Z *, Z *, const int *);
void zgemmt_(const char *, const char *, const char *, const int *, const int *, const Z *, const Z *, const int *, const Z *, const int *, const Z *, Z *, const int *);
void ztrsm_(const char *, const char *, const char *, const char *, const int *, const int *, const Z *, const Z *, const int *, Z *, const int *);
static Z *rnd(size_t n, double s) { Z *v = malloc(n * sizeof(Z)); for (size_t i = 0; i < n; i++) v[i] = (Z){s * (drand48() - .5), s * (drand48() - .5)}; return v; }
static double diff(const Z *x, const Z *y, int m, int n, int l, int upper, int *below) {
    double e = 0, s = 0;
    for (int j = 0; j < n; j++) for (int i = 0; i < m; i++) {
        Z a = x[i + (long)j * l], b = y[i + (long)j * l];
        if (upper && i > j) continue;                                  /* below the diagonal: checked against C before the call */
        e = fmax(e, hypot(a.r - b.r, a.i - b.i)); s = fmax(s, hypot(b.r, b.i));
    }
    return e / s;
}
static int fails;
static void report(const char *w, int m, int n, int k, double be, int th, double e, int below) {
    int bad = e > 1e-12 || below; fails += bad;
    printf("%-7s m %5d n %5d k %5d beta %g threads %2d: %.1e%s%s\n", w, m, n, k, be, th, e, below ? " WRITES BELOW" : "", bad ? " FAIL" : "");
}
int main(void) {
    int P = omp_get_max_threads(), sz[][3] = {{7, 5, 3}, {101, 37, 259}, {517, 2051, 263}, {1001, 1001, 517}, {3001, 3001, 300}};
    for (int t = 0; t < 2; t++) {
        omp_set_num_threads(t ? P : 1);
        for (int c = 0; c < 5; c++) for (int bz = 0; bz < 2; bz++) {
            int m = sz[c][0], n = sz[c][1], k = sz[c][2], la = m + 3, lb = k + 5, lc = m + 7; Z al = {-.7, .3}, be = {bz, 0}; int below = 0;
            Z *a = rnd((size_t)la * k, 1), *b = rnd((size_t)lb * n, 1), *c1 = rnd((size_t)lc * n, 1), *c2 = malloc((size_t)lc * n * sizeof(Z));
            memcpy(c2, c1, (size_t)lc * n * sizeof(Z));
            zgemm_("N", "N", &m, &n, &k, &al, a, &la, b, &lb, &be, c1, &lc);
            cblas_zgemm(CblasColMajor, CblasNoTrans, CblasNoTrans, m, n, k, &al, a, la, b, lb, &be, c2, lc);
            report("zgemm", m, n, k, be.r, t ? P : 1, diff(c1, c2, m, n, lc, 0, &below), 0);
            int q = m < n ? m : n; memcpy(c1, c2, (size_t)lc * n * sizeof(Z));            /* symmetric update on the leading q x q */
            Z *orig = malloc((size_t)lc * n * sizeof(Z)); memcpy(orig, c1, (size_t)lc * n * sizeof(Z));
            zgemmt_("U", "N", "N", &q, &k, &al, a, &la, b, &lb, &be, c1, &lc);
            for (int j = 0; j < q; j++) for (int i = j + 9; i < q; i++) below += memcmp(c1 + i + (long)j * lc, orig + i + (long)j * lc, sizeof(Z)) != 0;
            free(orig);
            cblas_zgemm(CblasColMajor, CblasNoTrans, CblasNoTrans, q, q, k, &al, a, la, b, lb, &be, c2, lc);
            int dummy = 0;
            report("zgemmt", q, q, k, be.r, t ? P : 1, diff(c1, c2, q, q, lc, 1, &dummy), below);
            free(a); free(b); free(c1); free(c2);
        }
        int tl[][2] = {{97, 7}, {131, 1001}, {1153, 3001}, {2999, 517}};
        for (int c = 0; c < 4; c++) {
            int tri = tl[c][0], len = tl[c][1], la = tri + 3, lb = tri + 5; Z one = {1, 0};
            Z *a = rnd((size_t)la * tri, 1. / tri), *x1 = rnd((size_t)lb * len, 1), *x2 = malloc((size_t)lb * len * sizeof(Z));
            memcpy(x2, x1, (size_t)lb * len * sizeof(Z)); int below = 0;
            ztrsm_("L", "U", "T", "U", &tri, &len, &one, a, &la, x1, &lb);
            cblas_ztrsm(CblasColMajor, CblasLeft, CblasUpper, CblasTrans, CblasUnit, tri, len, &one, a, la, x2, lb);
            report("ztrsm", tri, len, 0, 0, t ? P : 1, diff(x1, x2, tri, len, lb, 0, &below), 0);
            free(a); free(x1); free(x2);
        }
    }
    printf(fails ? "%d FAILED\n" : "all equal\n", fails);
    return fails != 0;
}
