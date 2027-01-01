#!/usr/bin/env python3
"""The resident set that LLAMA_HOT_MIB=auto chooses, rebuilt outside the server (the same order as llama-hot.cpp), and neighbours of it.
autoplace.py COUNTS SIZES.json (MiB per expert and layer) MIB DROP > PLACE    DROP: leave out that many of the lowest ranked resident experts. Prints counts, MiB and the id of the set on stderr."""
import hashlib, json, sys
counts, sizes, mib, drop = sys.argv[1], json.load(open(sys.argv[2])), float(sys.argv[3]), int(sys.argv[4]); share = {}
for l in open(counts):
    v, *c = map(int, l.split()); il = v if v < 24 else 6 + (v - 24) % 12; s = sum(c)
    for e, x in enumerate(c): share[il, e] = share.get((il, e), 0.) + (x/s if s else 0.)
size = {int(k): round(float(v)*2**20) for k, v in (sizes.items() if isinstance(sizes, dict) else enumerate(sizes))}; n = 1 + max(e for _, e in share)
order = sorted(share, key=lambda k: (-(share[k] + 1e-9*(n - k[1])/n)/size[k[0]], k)); used = 0; hot = []
for k in order:
    if used + size[k[0]] <= mib*2**20: used += size[k[0]]; hot.append(k)
if drop: hot = hot[:-drop]
place = {il: sorted(e for i, e in hot if i == il) for il in sorted(size)}; text = ''.join(' '.join(map(str, ['place', il, *es])) + '\n' for il, es in place.items())
print(text, end=''); print(f'{len(hot)} experts, {sum(size[i] for i, _ in hot)/2**20:.1f} MiB, id {hashlib.sha256(text.encode()).hexdigest()[:12]}', file=sys.stderr)
