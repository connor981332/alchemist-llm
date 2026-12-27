#!/usr/bin/env python3
"""Load each arm, send one prompt of N tokens, report VRAM.  load.py CORPUS N ARM..."""
import sys
from arms import *
for a in map(parse, sys.argv[3:]):
    with server(a, '-load') as s:
        n = int(sys.argv[2]); t = http('/completion', dict(prompt=http('/tokenize', dict(content=open(sys.argv[1]).read()[:n*5 + 100]))['tokens'][:n], n_predict=16, temperature=0))['timings'] if n else {}
        print(a[0], 'loaded %.0f peak %.0f MiB' % (s['loaded'], max(s['peak'], fdinfo(s['p'].pid))), {k: round(t[k]) for k in ('prompt_ms', 'predicted_ms') if t}, flush=True)
