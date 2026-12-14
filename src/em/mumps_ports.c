/* Port solutions of a finite element model over a list of frequencies with parallel MUMPS (complex symmetric, double precision).
 *
 * A(f) = K + c1(f) M + c2(f) S + c3(f) B with the four value arrays on one sparsity pattern (lower triangle, 1-based). The
 * pattern is analysed once; each frequency is one factorisation and one solution with all right-hand sides b (real, dense n x m).
 * Output per frequency: the m x m matrix b' A^-1 b, then the relative residual estimate and the peak memory.
 *
 * Build: mpicc -O2 mumps_ports.c -o cache/mumps_ports -lzmumps -lmumps_common -lm
 * Run:   mpirun -n <ranks> cache/mumps_ports <dir> <low-rank tolerance> <memory limit, MB>     (dir holds head.bin, irn, jcn, K, M, S, B, rhs, coef) */
#include <math.h>
#include <mpi.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <zmumps_c.h>
#define ICNTL(i) icntl[(i) - 1]
#define INFOG(i) infog[(i) - 1]
typedef ZMUMPS_COMPLEX Z;
static void *load(const char *d, const char *n, size_t bytes) {
    char p[4096]; snprintf(p, sizeof p, "%s/%s.bin", d, n);
    FILE *f = fopen(p, "rb"); void *v = malloc(bytes);
    if (!f || !v || fread(v, 1, bytes, f) != bytes) { fprintf(stderr, "cannot read %s\n", p); MPI_Abort(MPI_COMM_WORLD, 2); }
    fclose(f); return v;
}
int main(int argc, char **argv) {
    int rank; MPI_Init(&argc, &argv); MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    const char *d = argv[1]; double eps = argc > 2 ? atof(argv[2]) : 0.0; int limit = argc > 3 ? atoi(argv[3]) : 20000;
    long h[4] = {0, 0, 0, 0};                                   /* unknowns, entries, right-hand sides, frequencies */
    if (!rank) { long *p = load(d, "head", sizeof h); memcpy(h, p, sizeof h); free(p); }
    MPI_Bcast(h, 4, MPI_LONG, 0, MPI_COMM_WORLD);
    long n = h[0], nz = h[1], m = h[2], nf = h[3];
    Z *part[4] = {0}, *coef = 0; double *rhs = 0;
    ZMUMPS_STRUC_C id; memset(&id, 0, sizeof id);
    id.comm_fortran = -987654; id.par = 1; id.sym = 2; id.job = -1; zmumps_c(&id);
    if (!rank) {
        id.n = n; id.nnz = nz;
        id.irn = load(d, "irn", nz * 4); id.jcn = load(d, "jcn", nz * 4);
        const char *nm[4] = {"K", "M", "S", "B"};
        for (int k = 0; k < 4; k++) part[k] = load(d, nm[k], nz * sizeof(Z));
        coef = load(d, "coef", nf * 3 * sizeof(Z)); rhs = load(d, "rhs", n * m * 8);
        id.a = malloc(nz * sizeof(Z)); id.rhs = malloc(n * m * sizeof(Z)); id.nrhs = m; id.lrhs = n;
    }
    id.ICNTL(1) = 6; id.ICNTL(2) = 0; id.ICNTL(3) = 0; id.ICNTL(4) = 1;
    id.ICNTL(7) = 5; id.ICNTL(14) = 40;                          /* METIS ordering; workspace reserve in per cent */
    if (eps > 0) { id.ICNTL(35) = 2; id.cntl[6] = eps; }         /* block low-rank factors */
    FILE *out = 0; char p[4096];
    if (!rank) { snprintf(p, sizeof p, "%s/zout.bin", d); out = fopen(p, "wb"); }
    for (long q = 0; q < nf; q++) {
        double t0 = MPI_Wtime();
        if (!rank) {
            Z *c = coef + 3 * q;
            for (long i = 0; i < nz; i++) {
                double re = part[0][i].r, im = part[0][i].i;
                for (int k = 0; k < 3; k++) { Z v = part[k + 1][i]; re += c[k].r * v.r - c[k].i * v.i; im += c[k].r * v.i + c[k].i * v.r; }
                id.a[i].r = re; id.a[i].i = im;
            }
            for (long i = 0; i < n * m; i++) { id.rhs[i].r = rhs[i]; id.rhs[i].i = 0; }
        }
        if (!q) { id.job = 1; zmumps_c(&id);
            if (!rank) printf("analysis %.1f s: ordering %d, factor entries %.0f M, estimated memory %d MB in all\n", MPI_Wtime() - t0, id.INFOG(7), id.INFOG(20) < 0 ? -(double)id.INFOG(20) : id.INFOG(20) / 1e6, id.INFOG(17));
            fflush(stdout);
            if (id.INFOG(17) > limit) { if (!rank) fprintf(stderr, "STOP: estimate above the memory limit of %d MB\n", limit); MPI_Abort(MPI_COMM_WORLD, 4); } }
        if (id.INFOG(1) >= 0) { id.job = 5; zmumps_c(&id); }
        if (id.INFOG(1) < 0) { if (!rank) fprintf(stderr, "MUMPS error %d %d\n", id.INFOG(1), id.INFOG(2)); MPI_Abort(MPI_COMM_WORLD, 3); }
        if (!rank) {
            for (long a = 0; a < m; a++) for (long b = 0; b < m; b++) {
                Z s = {0, 0};
                for (long i = 0; i < n; i++) { s.r += rhs[a * n + i] * id.rhs[b * n + i].r; s.i += rhs[a * n + i] * id.rhs[b * n + i].i; }
                fwrite(&s, sizeof s, 1, out);
            }
            fflush(out);
            if (!q) { snprintf(p, sizeof p, "%s/x0.bin", d); FILE *f = fopen(p, "wb"); fwrite(id.rhs, sizeof(Z), n * m, f); fclose(f); }
            printf("frequency %ld of %ld: %.1f s, memory used %d MB in all\n", q + 1, nf, MPI_Wtime() - t0, id.INFOG(22)); fflush(stdout);
        }
    }
    if (!rank) fclose(out);
    id.job = -2; zmumps_c(&id); MPI_Finalize(); return 0;
}
