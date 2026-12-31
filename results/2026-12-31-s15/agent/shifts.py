#!/usr/bin/env python3
"""How far do the log odds of the two choices move between servers?  shifts.py agent-diag.txt margins-b.txt margins-ref.txt      (steps where a probability rounds to 0 are left out)"""
import math, re, sys
from statistics import mean, median
V = {}
for f, names in zip(sys.argv[1:], (('layers', 'split'), ('layers-b', 'split-b'), ('layers-ub512', 'cpu'))):
    for l in open(f):
        m = re.match(r'(\S+)\s+(\d)\s+(\d+) \|\s+(\S+)\s+(\S+) \|\s+(\S+)\s+(\S+) \| tops', l)
        if not m or '<' in l: continue
        p = [float(x) for x in m.groups()[3:]]
        for n, a, b in zip(names, p[::2], p[1::2]): V.setdefault(n, {})[m[1], m[2]] = math.log(a/b) if a and b else None
keys = [k for k in V['layers'] if all(v.get(k) is not None for v in V.values())]; n = list(V); print(len(keys), 'steps')
for i, a in enumerate(n):
    for b in n[i + 1:]:
        d = [abs(V[a][k] - V[b][k]) for k in keys]
        print(f'{a:13}{b:13} change of log odds: median {median(d):.2f} mean {mean(d):.2f} max {max(d):.2f}, other choice preferred in {sum(V[a][k]*V[b][k] < 0 for k in keys)}')
