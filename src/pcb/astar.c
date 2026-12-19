/* A* search on an 8-connected grid for the single-layer router of src/pcb/routing.py.
 * State = (cell, direction of arrival); a turn costs turn_pen per 45 degrees and turns sharper than 90 degrees are not
 * allowed, so the tracks have no acute corners. Sources and targets are cell masks; the heuristic is the octile
 * distance to the nearest of a few target points. Build: gcc -O2 -shared -fPIC -o libastar.so astar.c */
#include <stdint.h>
#include <stdlib.h>
#include <math.h>
#include <float.h>

typedef struct { float f; int32_t s; } item;

static item *heap; static int hn, hcap;
static void push(float f, int32_t s) {
    if (hn == hcap) { hcap = hcap ? 2 * hcap : 1 << 16; heap = realloc(heap, sizeof(item) * hcap); }
    int i = hn++;
    while (i > 0) { int p = (i - 1) / 2; if (heap[p].f <= f) break; heap[i] = heap[p]; i = p; }
    heap[i].f = f; heap[i].s = s;
}
static item pop(void) {
    item top = heap[0], last = heap[--hn];
    int i = 0;
    for (;;) {
        int c = 2 * i + 1; if (c >= hn) break;
        if (c + 1 < hn && heap[c + 1].f < heap[c].f) c++;
        if (heap[c].f >= last.f) break;
        heap[i] = heap[c]; i = c;
    }
    heap[i] = last;
    return top;
}

static const int DX[8] = {1, 1, 0, -1, -1, -1, 0, 1};
static const int DY[8] = {0, 1, 1, 1, 0, -1, -1, -1};

static float heur(int x, int y, const int *hx, const int *hy, int nh) {
    float best = FLT_MAX;
    for (int k = 0; k < nh; k++) {
        float dx = fabsf((float)(x - hx[k])), dy = fabsf((float)(y - hy[k]));
        float h = (dx > dy) ? dx + 0.41421356f * dy : dy + 0.41421356f * dx;
        if (h < best) best = h;
    }
    return best;
}

/* returns the path length in cells (written to out as cell indices, target first) or -1 */
int astar(int nx, int ny, const uint8_t *blocked, const uint8_t *src, const uint8_t *dst, const uint8_t *penalty,
          const int *hx, const int *hy, int nh, float turn_pen, float *g, int32_t *from, int32_t *out, int max_out,
          long max_expand) {
    long n = (long)nx * ny;
    for (long i = 0; i < 8 * n; i++) { g[i] = FLT_MAX; from[i] = -1; }
    hn = 0;
    for (long c = 0; c < n; c++) {
        if (!src[c] || blocked[c]) continue;
        int x = c % nx, y = c / nx;
        float h = heur(x, y, hx, hy, nh);
        for (int d = 0; d < 8; d++) { g[c * 8 + d] = 0; push(h, (int32_t)(c * 8 + d)); }
    }
    long expanded = 0;
    while (hn > 0) {
        item it = pop();
        int32_t s = it.s;
        long c = s / 8; int d = s % 8;
        int x = c % nx, y = c / nx;
        float gs = g[s];
        if (it.f > gs + heur(x, y, hx, hy, nh) + 1e-3f) continue;   /* stale */
        if (dst[c]) {
            int len = 0; int32_t t = s;
            while (t >= 0 && len < max_out) { out[len++] = t / 8; t = from[t]; }
            return len;
        }
        if (++expanded > max_expand) return -1;
        for (int nd = 0; nd < 8; nd++) {
            int turn = abs(nd - d); if (turn > 4) turn = 8 - turn;
            if (turn > 2 && !src[c]) continue;
            int x2 = x + DX[nd], y2 = y + DY[nd];
            if (x2 < 0 || y2 < 0 || x2 >= nx || y2 >= ny) continue;
            long c2 = (long)y2 * nx + x2;
            if (blocked[c2]) continue;
            if (nd % 2) {   /* diagonal: both side cells free, so the track does not cut a blocked corner */
                if (blocked[(long)y * nx + x2] || blocked[(long)y2 * nx + x]) continue;
            }
            float step = (nd % 2) ? 1.41421356f : 1.0f;
            float cost = gs + step * (1.0f + penalty[c2] * 0.1f) + (src[c] ? 0 : turn_pen * turn);
            int32_t s2 = (int32_t)(c2 * 8 + nd);
            if (cost < g[s2]) {
                g[s2] = cost; from[s2] = s;
                push(cost + heur(x2, y2, hx, hy, nh), s2);
            }
        }
    }
    return -1;
}
