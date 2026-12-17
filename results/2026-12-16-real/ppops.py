"""Sum GGML_VK_PERF_LOGGER time per op over the large graphs of a prefill. ppops.py FILE [top]"""
import re, sys
from collections import defaultdict
L = re.compile(r"(.+?): (\d+) x ([\d.e+]+) us = ([\d.e+]+) us")
tot = defaultdict(lambda: [0, 0.0])
for l in open(sys.argv[1], errors='ignore'):
    m = L.match(l)
    if m: t = tot[re.sub(r'\b(n|m)=(8192|819\d|409\d)\b', r'\1=U', m[1])]; t[0] += int(m[2]); t[1] += float(m[4])
s = sum(t[1] for t in tot.values())
print(f'{sys.argv[1].split("/")[-1]} total {s/1e6:.2f} s')
for k, (n, t) in sorted(tot.items(), key=lambda x: -x[1][1])[:int(sys.argv[2]) if len(sys.argv) > 2 else 22]: print(f'{t/1e3:9.0f} ms {100*t/s:5.1f}% {n:5} x {k[:150]}')
