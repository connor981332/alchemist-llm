"""Expert cache hit rates from a LLAMA_MOE_CACHE_TRACE file (one-token lookups only). usage: route.py TRACE"""
import struct, sys, collections
b = open(sys.argv[1], 'rb').read(); o = 4
nl, nu, ng = struct.unpack_from('<3I', b, o); o += 12
nexp = 0; size = {}
for g in range(ng):
    dev, ne, n = struct.unpack_from('<3I', b, o); o += 12
    ls = struct.unpack_from(f'<{n}I', b, o); o += 4*n + 16 + 24
    nt, = struct.unpack_from('<I', b, o); o += 4
    by = sum(struct.unpack_from(f'<{nt}Q', b, o)); o += 8*nt; nexp = ne
    for l in ls: size[l] = by
recs = []
while o < len(b):
    il, u, n = struct.unpack_from('<3i', b, o); o += 12
    recs.append((il, struct.unpack_from(f'<{n}i', b, o))); o += 4*n
one = [(l, ids) for l, ids in recs if len(ids) == nu]
layers = sorted({l for l, _ in one}); L = len(layers); T = len(one)//L
gb = sum(size[l]*nexp for l in layers)
print(f'{L} layers, {nexp} experts, {T} one-token steps, {gb/2**20:.0f} MiB experts, per expert {min(size.values())/2**20:.2f}-{max(size.values())/2**20:.2f} MiB')
half = len(one)//2
# skew: share of uses covered by the most used experts of each layer (second half), ranked in the first half
use = collections.defaultdict(collections.Counter)
for l, ids in one[:half]: use[l].update(ids)
for frac in (.25, .5, .75):
    k = int(nexp*frac); top = {l: {e for e, _ in use[l].most_common(k)} for l in layers}
    hit = tot = full = 0
    for l, ids in one[half:]:
        h = sum(e in top[l] for e in ids); hit += h; tot += nu; full += h == nu
    print(f'static top {frac:.0%} per layer, ranked on the first half: hit {hit/tot:.1%}, lookups with no miss {full/(len(one)-half):.1%}, misses/token {(tot-hit)/(T-T//2):.0f} of {L*nu}')
for frac in (.25, .5, .75):
    cap = int(L*nexp*frac); lru = collections.OrderedDict(); hit = tot = full = 0
    for i, (l, ids) in enumerate(one):
        h = 0
        for e in ids:
            if (l, e) in lru: lru.move_to_end((l, e)); h += 1
            else:
                lru[(l, e)] = 1
                if len(lru) > cap: lru.popitem(last=False)
        if i >= half: hit += h; tot += nu; full += h == nu
    print(f'global LRU {frac:.0%}: hit {hit/tot:.1%}, no miss {full/(len(one)-half):.1%}, misses/token {(tot-hit)/(T-T//2):.0f}')
