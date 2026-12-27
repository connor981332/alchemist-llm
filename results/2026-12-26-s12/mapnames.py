#!/usr/bin/env python3
"""Which named mappings hold resident memory after a few prompts.  mapnames.py CORPUS ARM..."""
import os, re, sys
argv = sys.argv; sys.argv = argv[:1]
from arms import *
corpus = open(argv[1], errors='replace').read()
def top(pid):
    k = {}; n = ''
    for l in open(f'/proc/{pid}/smaps'):
        m = re.match(r'[0-9a-f]+-[0-9a-f]+ (\S+) \S+ \S+ \d+\s*(.*)', l)
        if m: n = (os.path.basename(m[2]) or 'anonymous') + ' ' + m[1]
        elif l.startswith('Rss:'): k[n] = k.get(n, 0) + int(l.split()[1])//1024
        elif l.startswith('Private_Dirty:') : k[n + ' dirty'] = k.get(n + ' dirty', 0) + int(l.split()[1])//1024
    return sorted(((v, a) for a, v in k.items() if v > 20), reverse=True)[:8]
for a in argv[2:]:
    with server(parse(a), '-maps') as s:
        print(a, 'loaded', top(s['p'].pid))
        for i in range(12): http('/completion', dict(prompt=corpus[i*20000:i*20000 + 6000], n_predict=60, temperature=0, cache_prompt=False, ignore_eos=True))
        print(a, 'after 12', top(s['p'].pid), flush=True)
