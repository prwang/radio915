/* Port solutions of a finite element model over a list of frequencies with MUMPS (complex symmetric, double precision).
 *
 * One process with OpenMP threads, no MPI. Waiting threads sleep: main() sets that itself.
 * MUMPS works on independent subtrees of the elimination tree in parallel; the large fronts at the top depend on a parallel BLAS. The
 * threaded matrix product of OpenBLAS polls while its threads exchange blocks, so zgemm_, zgemmt_ and ztrsm_ are defined here, on our own
 * kernel (zgemm_split.h): on all threads they cut the work into tiles, and the only waits are sleeping barriers. profile/ANALYSIS.md.
 *
 * A(f) = K + c1(f) M + c2(f) S + c3(f) B with the four value arrays on one sparsity pattern (lower triangle, 1-based). The pattern is
 * analysed once (METIS nested dissection); each frequency is one factorisation and one solution with all right-hand sides b (real, dense n x m).
 * Output per frequency: the m x m matrix b' A^-1 b. All solutions go to x.bin.
 * The printed "cores" are CPU time over wall time: with sleeping waits, the number of cores that compute.
 *
 * MUMPS counts complex operations; the printed flops are real ones (4 per complex operation).
 *
 * MUMPS_KEEP="468:1,399:1" in the environment sets entries of MUMPS' KEEP array (1-based) after the initialisation, for experiments.
 *
 * Build: fem.py build_driver()      Run: cache/mumps_ports <dir> <low-rank tolerance> <memory limit, MB> <1: write x.bin>
 * (dir holds head.bin, irn, jcn, K, M, S, B, rhs, coef) */
#include <cblas.h>
#include <math.h>
#include <omp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>
#include <zmumps_c.h>
#include "zgemm_split.h"
#define ICNTL(i) icntl[(i) - 1]
#define INFOG(i) infog[(i) - 1]
#define RINFOG(i) rinfog[(i) - 1]
typedef ZMUMPS_COMPLEX Z;
#define SERIAL 3e5                                               /* products m n k below this (80 us on one core) are not worth waking the threads */
void openblas_set_num_threads(int);
/* MUMPS calls cabs for every entry of its pivot search. The library function guards against overflow, which the scaled matrix does not need. */
double cabs(double _Complex z) { double x = __real__ z, y = __imag__ z; return sqrt(x * x + y * y); }
static double wall(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + 1e-9 * t.tv_nsec; }
#ifdef TRACE                                                     /* one line per matrix product: start, end [s], thread, in a parallel region, kind, m, n, k */
static FILE *trace; static double since;
#define LOG0 double t_log = wall();
#define LOG1(c, m, n, k) { double e = wall(); fprintf(trace, "%.6f,%.6f,%d,%d,%c,%d,%d,%d\n", t_log - since, e - since, omp_get_thread_num(), omp_in_parallel(), c, m, n, k); }
#else
#define LOG0
#define LOG1(c, m, n, k)
#endif
static CBLAS_TRANSPOSE tr(const char *c) { return *c == 'N' || *c == 'n' ? CblasNoTrans : *c == 'T' || *c == 't' ? CblasTrans : CblasConjTrans; }
/* one tile on the calling thread */
static void one(CBLAS_TRANSPOSE x, CBLAS_TRANSPOSE y, int m, int n, int k, const Z *al, const Z *a, int la, const Z *b, int lb, const Z *be, Z *c, int lc) {
    /* own kernel; the small products stay with OpenBLAS, packing dominates there */
    if (x == CblasNoTrans && y == CblasNoTrans && m >= 8 && n >= 6 && k >= 8 &&
        zgemm_split(m, n, k, (const double *)al, (const double *)a, la, (const double *)b, lb, (const double *)be, (double *)c, lc, 0)) return;
    cblas_zgemm(CblasColMajor, x, y, m, n, k, al, a, la, b, lb, be, c, lc);
}
void zgemm_(const char *ta, const char *tb, const int *m, const int *n, const int *k, const Z *al, const Z *a, const int *la, const Z *b, const int *lb, const Z *be, Z *c, const int *lc) {
    LOG0 CBLAS_TRANSPOSE x = tr(ta), y = tr(tb);
    if (omp_in_parallel() || (double)*m * *n * *k < SERIAL) { one(x, y, *m, *n, *k, al, a, *la, b, *lb, be, c, *lc); LOG1('g', *m, *n, *k) return; }
    /* about four tiles per thread, so that the last ones to finish are short; sides of 48 or more keep the packing cost small */
    int p = omp_get_max_threads(), ti, tj; double area = (double)*m * *n / (4 * p), t = sqrt(area);
    if (t < 48) t = 48;
    if (*m <= *n) { ti = *m < 1.5 * t ? *m : (int)t; tj = (int)(area / ti); } else { tj = *n < 1.5 * t ? *n : (int)t; ti = (int)(area / tj); }
    ti = (ti < 48 ? 48 : ti + 11) / 12 * 12; tj = (tj < 48 ? 48 : tj + 11) / 12 * 12;      /* whole blocks of both kernels, 4 x 4 and 4 x 6 */
#pragma omp parallel for collapse(2) schedule(dynamic)
    for (int j = 0; j < *n; j += tj) for (int i = 0; i < *m; i += ti) {
        int mi = *m - i < ti ? *m - i : ti, nj = *n - j < tj ? *n - j : tj;
        one(x, y, mi, nj, *k, al, x == CblasNoTrans ? a + i : a + (long)i * *la, *la, y == CblasNoTrans ? b + (long)j * *lb : b + j, *lb, be, c + i + (long)j * *lc, *lc);
    }
    LOG1('G', *m, *n, *k)
}
/* Upper triangle of C += alpha A B, for a MUMPS built with -DGEMMT_AVAILABLE (src/env/build-mumps.sh); the conda-forge build would never call it.
 * Like the zgemm strips of MUMPS it also writes below the diagonal, at most 8 rows deep. On one thread: one call, A and B packed once. On all
 * threads: A and B packed once per depth slice into shared buffers, then tiles of 96 (balance against packing, profile/syrk_test.c). */
void zgemmt_(const char *ul, const char *ta, const char *tb, const int *n, const int *k, const Z *al, const Z *a, const int *la, const Z *b, const int *lb, const Z *be, Z *c, const int *lc) {
    if ((*ul != 'U' && *ul != 'u') || tr(ta) != CblasNoTrans || tr(tb) != CblasNoTrans) { fprintf(stderr, "zgemmt_: case not written\n"); exit(7); }
    LOG0
    const double *A = (const double *)a, *B = (const double *)b, *AL = (const double *)al, *BE = (const double *)be;
    int done = omp_in_parallel() || (double)*n * *n * *k < 2 * SERIAL ? zgemm_split(*n, *n, *k, AL, A, *la, B, *lb, BE, (double *)c, *lc, 1)
                                                                      : zgemm_tiles(*n, *n, *k, AL, A, *la, B, *lb, BE, (double *)c, *lc, 1, 96);
    if (!done) for (int j = 0; j < *n; j += 8) {                  /* no memory, or beta neither 0 nor 1: strips of 8, at most 7 rows below */
        int w = *n - j < 8 ? *n - j : 8;
        cblas_zgemm(CblasColMajor, CblasNoTrans, CblasNoTrans, j + w, w, *k, al, a, *la, b + (long)j * *lb, *lb, be, c + (long)j * *lc, *lc);
    }
    LOG1('S', *n, *n, *k)
}
enum { TNB = 48 };                                          /* diagonal blocks of the triangular solve */
/* U'(q0:q1, q0:q1) X(q0:q1, :) = X, U' unit lower; v holds U' below the diagonal blocks */
static void tsolve(int q0, int q1, int s, const Z *a, int la, const Z *v, int lv, Z *x, int lx) {
    static const Z mone = {-1, 0}, plus = {1, 0};
    if (q1 - q0 <= TNB) { cblas_ztrsm(CblasColMajor, CblasLeft, CblasUpper, CblasTrans, CblasUnit, q1 - q0, s, &plus, a + q0 + (long)q0 * la, la, x + q0, lx); return; }
    int h = q0 + ((q1 - q0) / 2 + TNB - 1) / TNB * TNB;
    tsolve(q0, h, s, a, la, v, lv, x, lx);
    one(CblasNoTrans, CblasNoTrans, q1 - h, s, h - q0, &mone, v + h + (long)q0 * lv, lv, x + q0, lx, &plus, x + h, lx);
    tsolve(h, q1, s, a, la, v, lv, x, lx);
}
/* The same on all threads for all columns of X: halves of the triangle down to TBASE, each update one shared-packing product (zgemm_tiles),
   the diagonal solves of TBASE in strips of columns. Called outside a parallel region. */
enum { TBASE = 768 };                                       /* sizes from profile/trsm_test.c */
static void tsolve_all(int q0, int q1, int len, const Z *a, int la, const Z *v, int lv, Z *x, int lx) {
    if (q1 - q0 <= TBASE) {
        int p = omp_get_max_threads(), step = ((len + p - 1) / p + 5) / 6 * 6; step = step < 24 ? 24 : step;  /* one strip per thread */
#pragma omp parallel for schedule(dynamic)
        for (int i = 0; i < len; i += step) tsolve(q0, q1, len - i < step ? len - i : step, a, la, v, lv, x + (long)i * lx, lx);
        return;
    }
    int h = q0 + ((q1 - q0) / 2 + TNB - 1) / TNB * TNB; const double mone[2] = {-1, 0}, plus[2] = {1, 0};
    tsolve_all(q0, h, len, a, la, v, lv, x, lx);
    if (!zgemm_tiles(q1 - h, len, h - q0, mone, (const double *)(v + h + (long)q0 * lv), lv, (const double *)(x + q0), lx, plus, (double *)(x + h), lx, 0, 96))
        cblas_zgemm(CblasColMajor, CblasNoTrans, CblasNoTrans, q1 - h, len, h - q0, mone, v + h + (long)q0 * lv, lv, x + q0, lx, plus, x + h, lx);
    tsolve_all(h, q1, len, a, la, v, lv, x, lx);
}
void ztrsm_(const char *sd, const char *ul, const char *ta, const char *dg, const int *m, const int *n, const Z *al, const Z *a, const int *la, Z *b, const int *lb) {
    int left = *sd == 'L' || *sd == 'l', tri = left ? *m : *n, len = left ? *n : *m;
    CBLAS_UPLO u = *ul == 'U' || *ul == 'u' ? CblasUpper : CblasLower; CBLAS_DIAG d = *dg == 'U' || *dg == 'u' ? CblasUnit : CblasNonUnit;
    if (len < 1 || tri < 1) return;
    LOG0
    int p = omp_in_parallel() || (double)tri * tri * len < SERIAL ? 1 : omp_get_max_threads(), step = p > 1 ? len / (4 * p) : 240;
    step = step < 48 ? 48 : step > 240 ? 240 : (step + 5) / 6 * 6;
    static __thread Z *buf; static __thread size_t nbuf;           /* grows only: a new block per call would be zeroed by the kernel each time */
    Z *v = 0;
    if (left && u == CblasUpper && tr(ta) == CblasTrans && d == CblasUnit && al->r == 1 && al->i == 0 && tri >= 2 * TNB && len >= 6) {
        size_t need = (size_t)tri * tri;
        if (need > nbuf) { free(buf); buf = malloc(need * sizeof(Z)); nbuf = buf ? need : 0; }
        v = buf;
    }
    /* MUMPS' panels: U' X = B with U' unit lower. All threads copy U' below its diagonal blocks (in tiles of 64, so that reads and writes stay in
       cache). Then on all threads tsolve_all, on one thread tsolve on strips of X: both halve the triangle, so that the updates have an inner
       dimension of half the remaining triangle, not TNB. */
#pragma omp parallel if (p > 1)
    {
        if (v) {
#pragma omp for schedule(dynamic) collapse(2)
            for (int c0 = 0; c0 < tri; c0 += 64) for (int q0 = 0; q0 < tri; q0 += 64) {
                if (q0 + 64 <= c0) continue;
                for (int c = c0; c < c0 + 64 && c < tri; c++) {
                    int lo = c / TNB * TNB + TNB; lo = lo > q0 ? lo : q0;
                    for (int q = lo; q < q0 + 64 && q < tri; q++) v[q + (long)c * tri] = a[c + (long)q * *la];
                }
            }
        }
        if (!(v && p > 1)) {
#pragma omp for schedule(dynamic)
        for (int i = 0; i < len; i += step) {
            int s = len - i < step ? len - i : step;
            Z *x = left ? b + (long)i * *lb : b + i;
            if (!v) cblas_ztrsm(CblasColMajor, left ? CblasLeft : CblasRight, u, tr(ta), d, left ? *m : s, left ? s : *n, al, a, *la, x, *lb);
            else tsolve(0, tri, s, a, *la, v, tri, x, *lb);
        }
        }
    }
    if (v && p > 1) tsolve_all(0, tri, len, a, *la, v, tri, b, *lb);
    LOG1('t', *m, *n, 0)
}
static double cpu(void) { struct rusage r; getrusage(RUSAGE_SELF, &r); return r.ru_utime.tv_sec + r.ru_stime.tv_sec + 1e-6 * (r.ru_utime.tv_usec + r.ru_stime.tv_usec); }
static void *load(const char *d, const char *n, size_t bytes) {
    char p[4096]; snprintf(p, sizeof p, "%s/%s.bin", d, n);
    FILE *f = fopen(p, "rb"); void *v = malloc(bytes);
    if (!f || !v || fread(v, 1, bytes, f) != bytes) { fprintf(stderr, "cannot read %s\n", p); exit(2); }
    fclose(f); return v;
}
static double job(ZMUMPS_STRUC_C *id, int j, double *cores) {
    double w = wall(), c = cpu();
#ifdef TRACE
    fprintf(trace, "%.6f,%.6f,0,0,J,%d,0,0\n", w - since, w - since, j);
#endif
    id->job = j; zmumps_c(id); w = wall() - w; *cores = (cpu() - c) / w;
#ifdef TRACE
    fprintf(trace, "%.6f,%.6f,0,0,E,%d,0,0\n", wall() - since, wall() - since, j);
#endif
    if (id->INFOG(1) < 0) { fprintf(stderr, "MUMPS error %d %d in job %d\n", id->INFOG(1), id->INFOG(2), j); exit(3); }
    return w;
}
int main(int argc, char **argv) {
    /* Sleeping waits (src/CLAUDE.md rule 8) whatever the caller's environment says. The OpenMP library reads it before main: set it and start again. */
    if (!getenv("KMP_BLOCKTIME") || strcmp(getenv("KMP_BLOCKTIME"), "0")) {
        setenv("KMP_BLOCKTIME", "0", 1); setenv("OMP_WAIT_POLICY", "passive", 1); setenv("GOMP_SPINCOUNT", "0", 1);
        char self[4096]; ssize_t q = readlink("/proc/self/exe", self, sizeof self - 1);         /* by its real name, so that profiles show it */
        if (q > 0) { self[q] = 0; execv(self, argv); }
        perror("restart"); return 8;
    }
#ifdef TRACE
    trace = fopen(argv[5], "w"); since = wall(); fprintf(trace, "start,end,thread,parallel,kind,m,n,k\n");
#endif
    const char *d = argv[1]; double eps = argc > 2 ? atof(argv[2]) : 0.0, ca, cf, cs; int limit = argc > 3 ? atoi(argv[3]) : 20000, keep = argc > 4 ? atoi(argv[4]) : 1;
    long *h = load(d, "head", 4 * sizeof(long)), n = h[0], nz = h[1], m = h[2], nf = h[3];      /* unknowns, entries, right-hand sides, frequencies */
    ZMUMPS_STRUC_C id; memset(&id, 0, sizeof id);
    id.comm_fortran = -987654; id.par = 1; id.sym = 2; id.job = -1; zmumps_c(&id);
    openblas_set_num_threads(1);                                 /* OPENBLAS_NUM_THREADS does not hold outside parallel regions (num_cpu_avail) */
    id.keep[398] = 1;                                            /* distribute the entries without the global OpenMP lock, which spins */
    id.keep[467] = 1;                                            /* search pivots inside the block, not over the whole front: no parallel region per pivot */
    for (const char *q = getenv("MUMPS_KEEP"); q && *q; q = strchr(q, ','), q = q ? q + 1 : q) {
        int i, v; if (sscanf(q, "%d:%d", &i, &v) != 2 || i < 1 || i > 500) { fprintf(stderr, "MUMPS_KEEP: cannot read %s\n", q); return 6; }
        id.keep[i - 1] = v;
    }
    id.n = n; id.nnz = nz; id.irn = load(d, "irn", nz * 4); id.jcn = load(d, "jcn", nz * 4);
    const char *nm[4] = {"K", "M", "S", "B"}; Z *part[4];
    for (int k = 0; k < 4; k++) part[k] = load(d, nm[k], nz * sizeof(Z));
    Z *coef = load(d, "coef", nf * 3 * sizeof(Z)); double *rhs = load(d, "rhs", n * m * 8);
    id.a = malloc(nz * sizeof(Z)); id.rhs = malloc(n * m * sizeof(Z)); id.nrhs = m; id.lrhs = n;
    id.ICNTL(1) = 6; id.ICNTL(2) = 0; id.ICNTL(3) = 0; id.ICNTL(4) = 1;
    id.ICNTL(7) = 5; id.ICNTL(14) = 40;                          /* METIS ordering; workspace reserve in per cent */
    id.ICNTL(48) = 1;                                            /* independent subtrees in parallel */
    if (eps > 0) { id.ICNTL(35) = 2; id.cntl[6] = eps; }         /* block low-rank factors */
    char p[4096]; snprintf(p, sizeof p, "%s/zout.bin", d); FILE *out = fopen(p, "wb");
    snprintf(p, sizeof p, "%s/x.bin", d); FILE *fx = keep ? fopen(p, "wb") : 0;
    for (long q = 0; q < nf; q++) {
        double t0 = wall(); Z *c = coef + 3 * q;
#pragma omp parallel for
        for (long i = 0; i < nz; i++) {
            double re = part[0][i].r, im = part[0][i].i;
            for (int k = 0; k < 3; k++) { Z v = part[k + 1][i]; re += c[k].r * v.r - c[k].i * v.i; im += c[k].r * v.i + c[k].i * v.r; }
            id.a[i].r = re; id.a[i].i = im;
        }
        for (long i = 0; i < n * m; i++) { id.rhs[i].r = rhs[i]; id.rhs[i].i = 0; }
        if (!q) {
            double t = job(&id, 1, &ca);
            printf("analysis %.1f s on %.1f cores: ordering %d (5 = METIS), factor entries %.0f M, %.1f Tflop, largest front %d, estimated memory %d MB\n", t, ca, id.INFOG(7),
                   id.INFOG(20) < 0 ? -(double)id.INFOG(20) : id.INFOG(20) / 1e6, 4 * id.RINFOG(1) / 1e12, id.INFOG(5), id.INFOG(17)); fflush(stdout);
            if (id.INFOG(7) != 5) { fprintf(stderr, "STOP: MUMPS did not use METIS\n"); return 5; }
            if (id.INFOG(17) > limit) { fprintf(stderr, "STOP: estimate above the memory limit of %d MB\n", limit); return 4; } }
        double tf = job(&id, 2, &cf), ts = job(&id, 3, &cs);
        for (long a = 0; a < m; a++) for (long b = 0; b < m; b++) {
            double re = 0, im = 0;
#pragma omp parallel for reduction(+ : re, im)
            for (long i = 0; i < n; i++) { re += rhs[a * n + i] * id.rhs[b * n + i].r; im += rhs[a * n + i] * id.rhs[b * n + i].i; }
            Z s = {re, im}; fwrite(&s, sizeof s, 1, out);
        }
        fflush(out);
        if (fx) fwrite(id.rhs, sizeof(Z), n * m, fx);
        printf("frequency %ld of %ld: %.1f s; factorisation %.1f s on %.1f cores, %.0f Gflop/s; solution %.1f s on %.1f cores; memory used %d MB; %d delayed pivots\n", q + 1, nf, wall() - t0,
               tf, cf, 4 * id.RINFOG(3) / tf / 1e9, ts, cs, id.INFOG(22), id.INFOG(13)); fflush(stdout);
    }
#ifdef TRACE
    fclose(trace);
#endif
    fclose(out); if (fx) fclose(fx);
    id.job = -2; zmumps_c(&id); return 0;
}
