/* Port solutions of a finite element model over a list of frequencies with MUMPS (complex symmetric, double precision).
 *
 * One process with OpenMP threads, no MPI. Waiting threads sleep: run with OMP_WAIT_POLICY=passive GOMP_SPINCOUNT=0 OPENBLAS_NUM_THREADS=1.
 * MUMPS works on independent subtrees of the elimination tree in parallel; the large fronts at the top depend on a parallel BLAS. The
 * threaded matrix product of OpenBLAS polls while its threads exchange blocks, so zgemm_ and ztrsm_ are defined here: they cut
 * the product into tiles, each a one-threaded OpenBLAS call, and the only wait is the sleeping barrier at the end of the loop.
 *
 * A(f) = K + c1(f) M + c2(f) S + c3(f) B with the four value arrays on one sparsity pattern (lower triangle, 1-based). The pattern is
 * analysed once (METIS nested dissection); each frequency is one factorisation and one solution with all right-hand sides b (real, dense n x m).
 * Output per frequency: the m x m matrix b' A^-1 b. All solutions go to x.bin.
 * The printed "cores" are CPU time over wall time: with sleeping waits, the number of cores that compute.
 *
 * MUMPS counts complex operations; the printed flops are real ones (4 per complex operation).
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
#include <zmumps_c.h>
#define ICNTL(i) icntl[(i) - 1]
#define INFOG(i) infog[(i) - 1]
#define RINFOG(i) rinfog[(i) - 1]
typedef ZMUMPS_COMPLEX Z;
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
void zgemm_(const char *ta, const char *tb, const int *m, const int *n, const int *k, const Z *al, const Z *a, const int *la, const Z *b, const int *lb, const Z *be, Z *c, const int *lc) {
    LOG0 CBLAS_TRANSPOSE x = tr(ta), y = tr(tb);
    if (omp_in_parallel() || (double)*m * *n * *k < 2e6) { cblas_zgemm(CblasColMajor, x, y, *m, *n, *k, al, a, *la, b, *lb, be, c, *lc); LOG1('g', *m, *n, *k) return; }
    /* about four tiles per thread, so that the last ones to finish are short; sides of 48 or more keep the packing cost small */
    int p = omp_get_max_threads(), ti, tj; double area = (double)*m * *n / (4 * p), t = sqrt(area);
    if (t < 48) t = 48;
    if (*m <= *n) { ti = *m < 1.5 * t ? *m : (int)t; tj = (int)(area / ti); } else { tj = *n < 1.5 * t ? *n : (int)t; ti = (int)(area / tj); }
    ti = (ti < 48 ? 48 : ti + 7) / 8 * 8; tj = (tj < 48 ? 48 : tj + 7) / 8 * 8;
#pragma omp parallel for collapse(2) schedule(dynamic)
    for (int j = 0; j < *n; j += tj) for (int i = 0; i < *m; i += ti) {
        int mi = *m - i < ti ? *m - i : ti, nj = *n - j < tj ? *n - j : tj;
        cblas_zgemm(CblasColMajor, x, y, mi, nj, *k, al, x == CblasNoTrans ? a + i : a + (long)i * *la, *la, y == CblasNoTrans ? b + (long)j * *lb : b + j, *lb, be, c + i + (long)j * *lc, *lc);
    }
    LOG1('G', *m, *n, *k)
}
void ztrsm_(const char *sd, const char *ul, const char *ta, const char *dg, const int *m, const int *n, const Z *al, const Z *a, const int *la, Z *b, const int *lb) {
    int left = *sd == 'L' || *sd == 'l', tri = left ? *m : *n, len = left ? *n : *m;
    CBLAS_UPLO u = *ul == 'U' || *ul == 'u' ? CblasUpper : CblasLower; CBLAS_DIAG d = *dg == 'U' || *dg == 'u' ? CblasUnit : CblasNonUnit;
    int step = omp_in_parallel() || (double)tri * tri * len < 2e6 ? len : 128;
    if (len < 1 || tri < 1) return;
    LOG0
#pragma omp parallel for schedule(dynamic) if (step < len)
    for (int i = 0; i < len; i += step) {
        int s = len - i < step ? len - i : step;
        cblas_ztrsm(CblasColMajor, left ? CblasLeft : CblasRight, u, tr(ta), d, left ? *m : s, left ? s : *n, al, a, *la, left ? b + (long)i * *lb : b + i, *lb);
    }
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
    double w = wall(), c = cpu(); id->job = j; zmumps_c(id); w = wall() - w; *cores = (cpu() - c) / w;
    if (id->INFOG(1) < 0) { fprintf(stderr, "MUMPS error %d %d in job %d\n", id->INFOG(1), id->INFOG(2), j); exit(3); }
    return w;
}
int main(int argc, char **argv) {
#ifdef TRACE
    trace = fopen(argv[5], "w"); since = wall(); fprintf(trace, "start,end,thread,parallel,kind,m,n,k\n");
#endif
    const char *d = argv[1]; double eps = argc > 2 ? atof(argv[2]) : 0.0, ca, cf, cs; int limit = argc > 3 ? atoi(argv[3]) : 20000, keep = argc > 4 ? atoi(argv[4]) : 1;
    long *h = load(d, "head", 4 * sizeof(long)), n = h[0], nz = h[1], m = h[2], nf = h[3];      /* unknowns, entries, right-hand sides, frequencies */
    ZMUMPS_STRUC_C id; memset(&id, 0, sizeof id);
    id.comm_fortran = -987654; id.par = 1; id.sym = 2; id.job = -1; zmumps_c(&id);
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
        printf("frequency %ld of %ld: %.1f s; factorisation %.1f s on %.1f cores, %.0f Gflop/s; solution %.1f s on %.1f cores; memory used %d MB\n", q + 1, nf, wall() - t0,
               tf, cf, 4 * id.RINFOG(3) / tf / 1e9, ts, cs, id.INFOG(22)); fflush(stdout);
    }
#ifdef TRACE
    fclose(trace);
#endif
    fclose(out); if (fx) fclose(fx);
    id.job = -2; zmumps_c(&id); return 0;
}
