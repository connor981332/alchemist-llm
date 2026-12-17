#!/usr/bin/env python3
"""Per-pass and per-request-size summary of replay.jsonl"""
import collections, json, statistics as st, sys
R = [json.loads(l) for l in open(sys.argv[1])]
P = collections.defaultdict(list)
for r in R: P[r['conf'], r['rep']].append(r)
for k, v in sorted(P.items(), key=lambda x: x[0][1]):
    print(f"pass {k[1]} {k[0]:9} requests {len(v)} prompt {sum(r['pn'] for r in v)} tok {sum(r['pms'] for r in v)/1e3:7.1f} s  gen {sum(r['gn'] for r in v)} tok {sum(r['gms'] for r in v)/1e3:6.1f} s  total {sum(r['pms']+r['gms'] for r in v)/1e3:7.1f} s  accepted {sum(r['da'] or 0 for r in v)}/{sum(r['dn'] or 0 for r in v)}")
print('\nprompt seconds by evaluated tokens per request (mean of passes)')
B = [(0, 64), (64, 256), (256, 1024), (1024, 4096), (4096, 10**9)]
for a, b in B:
    row = []
    for c in sorted({k[0] for k in P}):
        v = [r for k, x in P.items() if k[0] == c for r in x if a <= r['pn'] < b]; n = len({k[1] for k in P if k[0] == c})
        row.append(f"{c} {len(v)//n:4} req {sum(r['pn'] for r in v)//n:7} tok {sum(r['pms'] for r in v)/1e3/n:7.1f} s")
    print(f'{a:5}-{b:<10}', ' | '.join(row))
