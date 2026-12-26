#!/usr/bin/env python3
"""Hot-set policies on routes recorded with LLAMA_HOT_TRACE_IDS (one-token graphs). usage: policy.py COUNTS HELDOUT.bin MIB...
Uploads are charged at 18.8 GB/s (finding 32) of GPU time; a miss costs the CPU about 24 us, partly hidden by the GPU's own experts."""
import struct, sys, heapq, collections
NE = 256; size = lambda l: SZ[l]
b = open(sys.argv[2], 'rb').read(); o = 0; steps = []; cur = []
while o < len(b):
    il, nt = struct.unpack_from('<2i', b, o); o += 8; ids = struct.unpack_from(f'<{8*nt}i', b, o); o += 32*nt
    if nt != 1: continue
    if il == 0 and cur: steps.append(cur); cur = []
    cur.append((il, ids))
steps.append(cur)
cnt = {int(l.split()[0]): list(map(int, l.split()[1:])) for l in open(sys.argv[1])}
SZ = {l: 2.0 for l in cnt}  # MiB, all layers alike within 10%
pri = {(l, e): c/sum(cnt[l]) for l in cnt for e, c in enumerate(cnt[l])}
held = collections.Counter((l, e) for s in steps for l, ids in s for e in ids); T = len(steps)
print(f'{T} one-token steps, {len(cnt)*8} lookups each')
def report(name, hit, up): m = len(cnt)*8*(1 - hit); print(f'  {name:34} hits {hit:6.1%}  misses/token {m:6.1f} ({m*.024:5.2f} ms CPU)  uploads/token {up:5.2f} ({up*2.0*1.048576/18.8:5.2f} ms GPU)')
for mib in map(int, sys.argv[3:]):
    cap = int(mib/2.0); print(f'{mib} MiB, {cap} of {NE*len(cnt)} experts')
    top = lambda sc: set(sorted(sc, key=sc.get, reverse=True)[:cap])
    n = T*len(cnt)*8
    for name, S in (('static, training profile', top(pri)), ('static, oracle for these prompts', top(held))): report(name, sum(c for k, c in held.items() if k in S)/n, 0)
    lru = collections.OrderedDict((k, 1) for k in top(pri)); h = u = 0
    for s in steps:
        for l, ids in s:
            for e in ids:
                k = (l, e)
                if k in lru: lru.move_to_end(k); h += 1
                else: lru[k] = 1; u += 1; lru.popitem(last=False)
    report('LRU', h/n, u/T)
    for hl, K, margin in ((64, 1, 2.0), (64, 2, 1.5), (256, 1, 1.5), (256, 4, 1.25)):
        d = .5**(1/hl); sc = {k: v*8*hl/.693*.5 for k, v in pri.items()}; S = top(sc); h = u = 0  # score in expected uses over the window, seeded with the profile
        for s in steps:
            miss = []
            for l, ids in s:
                for e in ids:
                    k = (l, e); h += k in S
                    if k not in S: miss.append(k)
            for k in sc: sc[k] *= d
            for l, ids in s:
                for e in ids: sc[(l, e)] += 1
            best = heapq.nlargest(K, set(miss), key=sc.get); worst = heapq.nsmallest(K, S, key=sc.get)
            for a, w in zip(best, worst):
                if sc[a] > margin*sc[w] + 1: S.remove(w); S.add(a); u += 1
        report(f'decayed counts hl {hl} max {K} x{margin}', h/n, u/T)
