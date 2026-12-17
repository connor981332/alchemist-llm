"""Per-op difference between two GGML_VK_PERF_LOGGER runs: median over decode graphs. us per token."""
import re, sys, statistics as st
from collections import defaultdict
L = re.compile(r"(.+?): (\d+) x ([\d.e+]+) us = ([\d.e+]+) us")
def load(f):
    out = defaultdict(list); graphs = open(f, errors='ignore').read().split('Total time:')[2:-1]
    for g in graphs:
        for l in g.split('----------------')[-1].splitlines():
            m = L.match(l)
            if m: out[m[1]].append((int(m[2]), float(m[4])))
    return {k: (v[0][0], st.median(x[1] for x in v)) for k, v in out.items()}, len(graphs)
a, na = load(sys.argv[1]); b, nb = load(sys.argv[2])
print('graphs', na, nb, 'total', round(sum(v[1] for v in a.values())), round(sum(v[1] for v in b.values())))
rows = sorted(set(a) | set(b), key=lambda k: -abs(b.get(k, (0, 0))[1]-a.get(k, (0, 0))[1]))
for k in rows[:int(sys.argv[3]) if len(sys.argv) > 3 else 12]:
    print(f"{b.get(k,(0,0))[1]-a.get(k,(0,0))[1]:+9.1f}  {a.get(k)} -> {b.get(k)}  {k[:120]}")
