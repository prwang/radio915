/* Error and one-core speed of zgemm_split.h against OpenBLAS.  Run: zgemm_split_test            (about 2 s on one core)
 * gcc -O3 -mcpu=native -I.. -I$HOME/opt/mumps/include zgemm_split_test.c -o /tmp/zst -L$HOME/opt/mumps/lib -Wl,-rpath,$HOME/opt/mumps/lib -lopenblas -lm */
#include <cblas.h>
#include <math.h>
#include <stdio.h>
#include <time.h>
#include "zgemm_split.h"
void openblas_set_num_threads(int);
static double wall(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + 1e-9 * t.tv_nsec; }
int main(void) {
    openblas_set_num_threads(1);
    int size[][3] = {{1, 1, 1}, {3, 5, 7}, {4, 6, 1}, {5, 7, 300}, {197, 13, 33}, {250, 250, 16}, {96, 96, 32}, {120, 120, 128}, {250, 1000, 600}, {1000, 1000, 600}}, bad = 0;
    for (unsigned q = 0; q < sizeof size / sizeof *size; q++) for (int zero = 0; zero < 2; zero++) {
        int m = size[q][0], n = size[q][1], k = size[q][2], la = m + 3, lb = k + 2, lc = m + 5;
        double al[2] = {-1, zero ? 0.25 : 0}, be[2] = {!zero, 0}, *a = malloc(16l * la * k), *b = malloc(16l * lb * n), *c = malloc(16l * lc * n), *d = malloc(16l * lc * n), err = 0, big = 0;
        for (long i = 0; i < 2l * la * k; i++) a[i] = drand48() - .5;
        for (long i = 0; i < 2l * lb * n; i++) b[i] = drand48() - .5;
        for (long i = 0; i < 2l * lc * n; i++) c[i] = d[i] = drand48() - .5;
        int rep = 1 + (int)(4e9 / (8. * m * n * k + 1e5)); rep = rep > 200 ? 200 : rep;
        zgemm_split(m, n, k, al, a, la, b, lb, be, c, lc, 0);
        cblas_zgemm(CblasColMajor, CblasNoTrans, CblasNoTrans, m, n, k, al, a, la, b, lb, be, d, lc);
        for (long i = 0; i < 2l * lc * n; i++) { err = fmax(err, fabs(c[i] - d[i])); big = fmax(big, fabs(d[i])); }
        double t = wall(); for (int r = 0; r < rep; r++) zgemm_split(m, n, k, al, a, la, b, lb, be, c, lc, 0);
        t = wall() - t; double u = wall(); for (int r = 0; r < rep; r++) cblas_zgemm(CblasColMajor, CblasNoTrans, CblasNoTrans, m, n, k, al, a, la, b, lb, be, d, lc);
        u = wall() - u; bad |= !(err < 1e-13 * big * (k + 10));
        printf("%5d %5d %5d beta %g: error %.1e; %6.1f Gflop/s, OpenBLAS %6.1f\n", m, n, k, be[0], err / big, 8e-9 * m * n * k * rep / t, 8e-9 * m * n * k * rep / u);
        free(a); free(b); free(c); free(d);
    }
    puts(bad ? "FAILED" : "all equal"); return bad;
}
