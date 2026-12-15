"""Issue model of the two zgemm inner loops, and a check of the new loop's arithmetic without running it: python3 kernel_model.py <disassembly> <start> <end> [new]

The loop is read from objdump --no-show-raw-insn. Model: 10 instructions per cycle into a window of 320, 4 vector pipes, 3 load pipes, oldest first;
fmla 4 cycles, 2 to a dependent sum if forwarded (LLVM AArch64SchedNeoverseV3.td); ld2 = 2 load + 2 vector operations, 8 cycles; ldp 6 cycles. No cache misses."""
import random
import re
import sys

text, lo, hi = open(sys.argv[1]).read(), int(sys.argv[2], 16), int(sys.argv[3], 16)
loop = [(x.group(2), x.group(3)) for x in re.finditer(r"^\s*([0-9a-f]+):\s+(\S+)\s*([^/\n]*)", text, re.M) if lo <= int(x.group(1), 16) <= hi]
num = lambda a: [int(v) for v in re.findall(r"\b[vq](\d+)", a)]


def cycles(forward, window, queue, n=60):
    ready, ops = {}, []                                     # ops: [vector ops, load ops, sources, sums, targets, latency]
    for _ in range(n):
        for o, a in loop:
            r = num(a)
            if o in ("fmla", "fmls"):
                ops.append((1, 0, r[1:], r[0], r[:1], 4))
            elif o == "ld2":
                ops.append((2, 2, [], None, r, 8))
            elif o == "ldp":
                ops.append((0, 2, [], None, r, 6))
            elif o == "ldr":
                ops.append((0, 1, [], None, r, 6))
            else:
                ops.append((0, 0, [], None, [], 1))
    last, dep = {}, []
    for i, (v, l, src, acc, dst, lat) in enumerate(ops):
        dep.append([(last[x], ops[last[x]][5]) for x in src if x in last] +
                   ([(last[acc], forward if ops[last[acc]][3] is not None else ops[last[acc]][5])] if acc in last else []))
        for x in dst:
            last[x] = i
    start, wait, head, t, done = [None] * len(ops), [], 0, 0, 0
    while done < len(ops):
        for _ in range(10):
            if head < len(ops) and head - done < window and sum(ops[i][0] for i in wait) < queue:
                wait.append(head)
                head += 1
        v, l, keep = 4, 3, []
        for i in wait:
            if ops[i][0] <= v and ops[i][1] <= l and all(start[j] is not None and start[j] + d <= t for j, d in dep[i]):
                start[i] = t
                v -= ops[i][0]
                l -= ops[i][1]
            else:
                keep.append(i)
        wait = keep
        while done < len(ops) and start[done] is not None and start[done] + ops[done][5] <= t:
            done += 1
        t += 1
    return (start[len(loop) * (n - 10)] - start[len(loop) * 20]) / (n - 30)


f = sum(o in ("fmla", "fmls") for o, _ in loop)
for fw in (4, 2):
    for q in (40, 64, 128):
        c = cycles(fw, 320, q)
        print(f"forwarding {fw} cycles, vector queue {q:3d}: {c:5.1f} cycles for {f} fmla, {4 * f / c:4.1f} flops/cycle, {25 * f / c:3.0f} % of peak")

if len(sys.argv) > 4:                                       # the new loop: 4 x 6 block of C = A B against plain arithmetic
    k, rnd = 5, lambda: complex(random.random() - .5, random.random() - .5)
    A, B = [[rnd() for _ in range(4)] for _ in range(k)], [[rnd() for _ in range(6)] for _ in range(k)]
    ma = [u for r in A for u in [z.real for z in r] + [z.imag for z in r]]
    mb = [u for r in B for z in r for u in (z.real, z.imag)]
    V, ptr, mem = {i: [0., 0.] for i in range(32)}, {}, {}
    regs = [re.search(r"\[(x\d+)", a).group(1) for o, a in loop if o == "ldp"]
    mem, ptr = {regs[0]: ma, regs[2]: mb}, {regs[0]: 0, regs[2]: 0}
    for _ in range(k):
        for o, a in loop:
            r = num(a)
            if o in ("ldp", "ldr"):
                x, d = re.search(r"\[(x\d+)(?:, #(\d+))?", a).groups()
                p = (ptr[x] + int(d or 0)) // 8
                for j, q in enumerate(r):
                    V[q] = mem[x][p + 2 * j:p + 2 * j + 2]
            elif o in ("fmla", "fmls"):
                s, e = -1 if o == "fmls" else 1, int(a.strip()[-2])
                w = V[r[2]][e]
                V[r[0]] = [c + s * u * w for c, u in zip(V[r[0]], V[r[1]])]
            elif o == "add":
                x, y, z = re.match(r"(x\d+), (x\d+), #(\w+)", a).groups()
                ptr[x] += int(z, 0)
    err = 0
    for j in range(6):
        v = V[8 + 4 * j] + V[9 + 4 * j] + V[10 + 4 * j] + V[11 + 4 * j]
        for i in range(4):
            err = max(err, abs(complex(v[i], v[i + 4]) - sum(A[l][i] * B[l][j] for l in range(k))))
    print(f"arithmetic of the loop: largest error {err:.1e}")
