/* C += alpha A B for complex double on 128-bit NEON cores with four pipes (Neoverse V1 to V3), A and B not transposed: zgemm_split on one
 * thread, zgemm_tiles on all threads (A and B packed once per depth slice into shared buffers, then small tiles).
 *
 * The zgemm kernel of OpenBLAS (4 x 4) reads both operands with ld2, which takes 8 of 40 vector operations per step, and has 16 sums, just enough to
 * cover two dependent fmla of 4 cycles. Here A is packed with real and imaginary parts in separate vectors, so plain loads are enough, and the
 * block is 4 x 6: 24 sums, 48 fmla in at least 12 cycles, two dependent ones per sum (8 cycles). */
#include <arm_neon.h>
#include <omp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
enum { MR = 4, NR = 6, KC = 256, MC = 192 };             /* A block 192 x 256 = 0.75 MB in the 2 MB L2; strips of A and B 16 + 24 KB in the 64 KB L1 */

/* s[6][8] = sums of one block: per column re0 re1 | re2 re3 | im0 im1 | im2 im3 */
static void zkernel(long k, const double *a, const double *b, double *s) {
#define COLS1(r0, r1, i0, i1, b) /* real part of A times b */ \
    "fmla v" #r0 ".2d, v0.2d, v" #b ".d[0]\n fmla v" #r1 ".2d, v1.2d, v" #b ".d[0]\n fmla v" #i0 ".2d, v0.2d, v" #b ".d[1]\n fmla v" #i1 ".2d, v1.2d, v" #b ".d[1]\n"
#define COLS2(r0, r1, i0, i1, b) /* imaginary part of A times b */ \
    "fmls v" #r0 ".2d, v2.2d, v" #b ".d[1]\n fmls v" #r1 ".2d, v3.2d, v" #b ".d[1]\n fmla v" #i0 ".2d, v2.2d, v" #b ".d[0]\n fmla v" #i1 ".2d, v3.2d, v" #b ".d[0]\n"
#define ZERO(j) "movi v" #j ".2d, #0\n"
    __asm__ volatile(
        ZERO(8) ZERO(9) ZERO(10) ZERO(11) ZERO(12) ZERO(13) ZERO(14) ZERO(15) ZERO(16) ZERO(17) ZERO(18) ZERO(19)
        ZERO(20) ZERO(21) ZERO(22) ZERO(23) ZERO(24) ZERO(25) ZERO(26) ZERO(27) ZERO(28) ZERO(29) ZERO(30) ZERO(31)
        ".p2align 5\n"
        "1:\n"
        "ldp q0, q1, [%[a]]\n ldp q2, q3, [%[a], #32]\n ldp q4, q5, [%[b]]\n ldr q6, [%[b], #32]\n"
        "prfm pldl1keep, [%[a], #1024]\n"
        COLS1(8, 9, 10, 11, 4) COLS1(12, 13, 14, 15, 5) COLS1(16, 17, 18, 19, 6)
        COLS2(8, 9, 10, 11, 4) COLS2(12, 13, 14, 15, 5) COLS2(16, 17, 18, 19, 6)
        "ldp q4, q5, [%[b], #48]\n ldr q6, [%[b], #80]\n"
        "add %[a], %[a], #64\n add %[b], %[b], #96\n subs %[k], %[k], #1\n"
        COLS1(20, 21, 22, 23, 4) COLS1(24, 25, 26, 27, 5) COLS1(28, 29, 30, 31, 6)
        COLS2(20, 21, 22, 23, 4) COLS2(24, 25, 26, 27, 5) COLS2(28, 29, 30, 31, 6)
        "b.ne 1b\n"
        "stp q8, q9, [%[s]]\n stp q10, q11, [%[s], #32]\n stp q12, q13, [%[s], #64]\n stp q14, q15, [%[s], #96]\n"
        "stp q16, q17, [%[s], #128]\n stp q18, q19, [%[s], #160]\n stp q20, q21, [%[s], #192]\n stp q22, q23, [%[s], #224]\n"
        "stp q24, q25, [%[s], #256]\n stp q26, q27, [%[s], #288]\n stp q28, q29, [%[s], #320]\n stp q30, q31, [%[s], #352]\n"
        : [a] "+r"(a), [b] "+r"(b), [k] "+r"(k)
        : [s] "r"(s)
        : "cc", "memory", "v0", "v1", "v2", "v3", "v4", "v5", "v6", "v8", "v9", "v10", "v11", "v12", "v13", "v14", "v15", "v16", "v17", "v18", "v19",
          "v20", "v21", "v22", "v23", "v24", "v25", "v26", "v27", "v28", "v29", "v30", "v31");
#undef COLS1
#undef COLS2
#undef ZERO
}
/* strips of 4 rows, per column re re re re im im im im; missing rows are zero */
static void zpack_a(int m, int k, const double *a, long la, double *p) {
    for (int i = 0; i < m; i += MR) {
        const double *q = a + 2 * i; int r = m - i < MR ? m - i : MR;
        if (r == MR) for (int l = 0; l < k; l++, q += 2 * la, p += 8) {
            float64x2x2_t x = vld2q_f64(q), y = vld2q_f64(q + 4);
            vst1q_f64(p, x.val[0]); vst1q_f64(p + 2, y.val[0]); vst1q_f64(p + 4, x.val[1]); vst1q_f64(p + 6, y.val[1]);
        }
        else for (int l = 0; l < k; l++, q += 2 * la, p += 8) for (int t = 0; t < MR; t++) { p[t] = t < r ? q[2 * t] : 0; p[t + 4] = t < r ? q[2 * t + 1] : 0; }
    }
}
/* strips of 6 columns, per row (re im) x 6, multiplied by alpha; missing columns are zero */
static void zpack_b(int n, int k, const double *al, const double *b, long lb, double *p) {
    const float64x2_t ar = vdupq_n_f64(al[0]), ai = {-al[1], al[1]};
    for (int j = 0; j < n; j += NR) {
        int r = n - j < NR ? n - j : NR; const double *q = b + 2 * lb * j;
        for (int l = 0; l < k; l++, q += 2) for (int t = 0; t < NR; t++, p += 2) {
            float64x2_t x = t < r ? vld1q_f64(q + 2 * lb * t) : vdupq_n_f64(0);
            vst1q_f64(p, vfmaq_f64(vmulq_f64(ar, x), ai, vextq_f64(x, x, 1)));       /* (ar re - ai im, ar im + ai re) */
        }
    }
}
static void zadd(int m, int n, const double *s, double *c, long lc) {
    for (int j = 0; j < n; j++, s += 8, c += 2 * lc) {
        if (m == MR) {
            float64x2x2_t x = vld2q_f64(c), y = vld2q_f64(c + 4);
            x.val[0] = vaddq_f64(x.val[0], vld1q_f64(s)); y.val[0] = vaddq_f64(y.val[0], vld1q_f64(s + 2));
            x.val[1] = vaddq_f64(x.val[1], vld1q_f64(s + 4)); y.val[1] = vaddq_f64(y.val[1], vld1q_f64(s + 6));
            vst2q_f64(c, x); vst2q_f64(c + 4, y);
        } else for (int i = 0; i < m; i++) { c[2 * i] += s[i]; c[2 * i + 1] += s[i + 4]; }
    }
}
/* C(rows, cols) += A B for one packed block of A (mc rows) and the packed strips of B from column j0 to j1. upper: only tiles that hold an
   entry on or above the diagonal of C (row index <= column index, both counted from 0 at C); such tiles write at most 8 rows below it. */
static void zblock(int mc, int i0, int j0, int j1, int n, int kc, const double *pa, const double *pb, double *c, long lc, int upper) {
    double s[NR * 8] __attribute__((aligned(64)));
    for (int j = j0; j < j1; j += NR) for (int r = 0; r < mc; r += MR) {
        if (upper && i0 + r > j + NR - 1) break;
        zkernel(kc, pa + 2 * (long)r * kc, pb + 2 * (long)j * kc, s);
        zadd(mc - r < MR ? mc - r : MR, n - j < NR ? n - j : NR, s, c + 2 * (i0 + r + lc * (long)j), lc);
    }
}

/* MUMPS calls the products with beta 0 or 1 only, and memory for the packed blocks is small: anything else stops the run, with no other path */
static void zstop(const char *what) { fprintf(stderr, "zgemm_split.h: %s\n", what); exit(9); }
static void zbeta_check(const double *be) { if (be[1] != 0 || (be[0] != 0 && be[0] != 1)) zstop("beta neither 0 nor 1"); }
static void *zalloc(size_t bytes) { void *p; if (posix_memalign(&p, 64, bytes)) zstop("no memory for the packed blocks"); return p; }

/* C += alpha A B (beta 0 or 1), A and B not transposed, on all threads of a new parallel region. For each depth slice of KC, A and B are packed
   once into shared buffers (all threads, one strip each), then the threads take tiles of T x T from the packed data: small tiles balance the threads,
   and no tile packs anything. upper: only tiles on or above the diagonal of C (m == n), which write at most 8 rows below it. The waits are the
   barriers of the loops, which sleep (src/CLAUDE.md rule 8). */
static void zgemm_tiles(int m, int n, int k, const double *al, const double *a, long la, const double *b, long lb, const double *be, double *c, long lc,
                       int upper, int T) {
    static double *pa, *pb; static size_t na, nb;
    zbeta_check(be);
    int mr = (m + MR - 1) / MR * MR, nr = (n + NR - 1) / NR * NR, kk = k < KC ? k : KC;
    size_t ga = (size_t)mr * kk * 16 + 64, gb = (size_t)nr * kk * 16 + 64;
    if (ga > na) { free(pa); pa = zalloc(ga); na = ga; }
    if (gb > nb) { free(pb); pb = zalloc(gb); nb = gb; }
    int qi = (m + T - 1) / T, qj = (n + T - 1) / T;
#pragma omp parallel
    {
        if (be[0] == 0) {
#pragma omp for schedule(static)
            for (int j = 0; j < n; j++) memset(c + 2 * lc * (long)j, 0, 16 * (size_t)(upper && j + 9 < m ? j + 9 : m));
        }
        for (int l = 0; l < k; l += KC) {
            int kc = k - l < KC ? k - l : KC;
#pragma omp for schedule(static) nowait
            for (int i = 0; i < m; i += MR) zpack_a(m - i < MR ? m - i : MR, kc, a + 2 * (i + l * la), la, pa + 2 * (long)i * kc);
#pragma omp for schedule(static)
            for (int j = 0; j < n; j += NR) zpack_b(n - j < NR ? n - j : NR, kc, al, b + 2 * (l + lb * (long)j), lb, pb + 2 * (long)j * kc);
#pragma omp for schedule(dynamic) collapse(2)
            for (int tj = qj - 1; tj >= 0; tj--) for (int ti = 0; ti < qi; ti++) {
                int i0 = ti * T, j0 = tj * T, i1 = i0 + T < m ? i0 + T : m, j1 = j0 + T < n ? j0 + T : n;
                if (upper && i0 > j1 - 1) continue;
                zblock(i1 - i0, i0, j0, j1, n, kc, pa + 2 * (long)i0 * kc, pb, c, lc, upper);
            }
        }
    }
}

/* On the calling thread. Each thread keeps its packing buffers. */
static void zgemm_split(int m, int n, int k, const double *al, const double *a, long la, const double *b, long lb, const double *be, double *c, long lc, int upper) {
    static __thread double *pa, *pb; static __thread size_t nb;
    zbeta_check(be);
    size_t need = (size_t)((n + NR - 1) / NR * NR) * (k < KC ? k : KC) * 16 + 64;
    if (!pa) pa = zalloc((size_t)MC * KC * 16);
    if (need > nb) { free(pb); pb = zalloc(need); nb = need; }
    if (be[0] == 0) for (int j = 0; j < n; j++) memset(c + 2 * lc * j, 0, 16 * (size_t)(upper && j + 9 < m ? j + 9 : m));
    for (int l = 0; l < k; l += KC) {
        int kc = k - l < KC ? k - l : KC;
        zpack_b(n, kc, al, b + 2 * l, lb, pb);
        for (int i = 0; i < m; i += MC) {
            int mc = m - i < MC ? m - i : MC;
            if (upper && i > n - 1) break;
            zpack_a(mc, kc, a + 2 * (i + l * la), la, pa);
            zblock(mc, i, upper ? i / NR * NR : 0, n, n, kc, pa, pb, c, lc, upper);
        }
    }
}
