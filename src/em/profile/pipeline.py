"""Pipeline, branch and cache counters of one factorisation, by code area: python3 pipeline.py <folder with g1.data ... g10.data>

The machine gives two programmable counters beside the cycles, so the same factorisation is recorded ten times (pipeline.sh), each run with one
pair, sampled at 499 Hz; every ratio uses the cycles of its own run. Only the
solver process is read: symbols of the sudo and env wrappers take perf report minutes to resolve. Slots: 10 per cycle on this core (ops issued + empty slots = 10.0 in every area).
Event numbers: r80C1 fixed-width floating-point operations, r3D/r3E slots left empty by the back end / front end, r3F all empty slots."""
import collections, re, subprocess, sys
EV = {1: ("op_spec", "op_retired"), 2: ("r3D", "r3E"), 3: ("br_retired", "stall_frontend"), 4: ("stall_backend_mem", "l1d_cache_refill"),
      5: ("l2d_cache_lmiss_rd", "dtlb_walk"), 6: ("r80C1", "l1i_cache_refill"), 7: ("r3F", "br_mis_pred_retired"), 8: ("stall_backend", "l2d_cache_refill"),
      9: ("inst_retired", "mem_access"), 10: ("stall", "bus_cycles")}
W = 10


def area(s):
    if any(q in s for q in ("zgemm_split", "zkernel", "zadd", "zpack_", "zblock", "zgemm_tiles", "tsolve")): return "own kernel"
    if "NEOVERSEN2" in s: return "OpenBLAS"
    if any(q in s for q in ("kmp", "futex", "syscall", "pthread", "lll_")): return "OpenMP"
    if "metis" in s.lower(): return "METIS"
    if "mumps" in s.lower(): return "MUMPS other"
    return "other"


per = collections.defaultdict(lambda: collections.defaultdict(float))
for i, (a, b) in EV.items():
    out = subprocess.run(["perf", "report", "-i", f"{sys.argv[1]}/g{i}.data", "--stdio", "--group", "--sort", "sym", "-F", "period,sym", "--percent-limit", "0", "--comm", "exe,mumps_ports"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        m = re.match(r"\s*(\d+)\s+(\d+)\s+(\d+)\s+\[.\]\s+(.*)", line)
        if m:
            for k in (area(m[4]), "all"):
                per[k][f"c{i}"] += float(m[1]); per[k][a] += float(m[2]); per[k][b] += float(m[3])
run = {e: i for i, ab in EV.items() for e in ab}
cyc = lambda d: sum(d[f"c{i}"] for i in EV) / len(EV)
val = lambda d, e: d[e] / d[f"c{run[e]}"] if d[f"c{run[e]}"] else float("nan")
names = ["all", "own kernel", "OpenBLAS", "MUMPS other", "METIS", "OpenMP"]
print(f"{'':30s}" + "".join(f"{n:>12s}" for n in names))
print(f"{'share of cycles, %':30s}" + "".join(f"{100 * cyc(per[n]) / cyc(per['all']):12.1f}" for n in names))
rows = [("flops per cycle (peak 16)", "r80C1", 1), ("instructions per cycle", "inst_retired", 1), ("slots: retiring, %", "op_retired", 100 / W),
        ("slots: bad speculation, %", "bad", 1), ("slots: front end, %", "r3E", 100 / W), ("slots: back end, %", "r3D", 100 / W),
        ("cycles with nothing issued, %", "stall", 100), ("  back end, %", "stall_backend", 100), ("    of it memory, %", "stall_backend_mem", 100),
        ("  front end, %", "stall_frontend", 100), ("branches per 1000 cycles", "br_retired", 1000), ("mispredicted per 1000", "br_mis_pred_retired", 1000),
        ("L1D refills per 1000 cycles", "l1d_cache_refill", 1000), ("L2 refills per 1000", "l2d_cache_refill", 1000), ("L2 misses per 1000", "l2d_cache_lmiss_rd", 1000),
        ("TLB walks per 1000", "dtlb_walk", 1000), ("L1I refills per 1000", "l1i_cache_refill", 1000)]
for lab, e, f in rows:
    v = [100 * (val(per[n], "op_spec") - val(per[n], "op_retired")) / W for n in names] if e == "bad" else [f * val(per[n], e) for n in names]
    print(f"{lab:30s}" + "".join(f"{x:12.2f}" for x in v))
d = per["all"]
print(f"\ndata beyond L2 (64 B lines): {d['l2d_cache_lmiss_rd'] * 64 / 1e9:.0f} GB, into L2: {d['l2d_cache_refill'] * 64 / 1e9:.0f} GB, over the whole run "
      f"(analysis, factorisation and solution, about 17 s): a few GB/s at most")
