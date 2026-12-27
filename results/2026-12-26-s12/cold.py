#!/usr/bin/env python3
"""Cold prompts by size, one server per arm, forward then reversed.  cold.py OUT.jsonl CORPUS SIZES REPS ORDERS ARM...   (ARM: see arms.py; env there)"""
import json, statistics as st, sys
from arms import *
OUT, corpus, sizes, REPS, ORDERS = sys.argv[1], open(sys.argv[2], errors='replace').read(), list(map(int, sys.argv[3].split(','))), int(sys.argv[4]), int(sys.argv[5])
arms = [parse(a) for a in sys.argv[6:]]; T = {}
for order in range(ORDERS):
    for arm in (arms if order % 2 == 0 else arms[::-1]):
        with server(arm, f'-cold-{order}') as s:
            tok = http('/tokenize', dict(content=corpus))['tokens']; pos = 0
            for n in (300, 3000): http('/completion', dict(prompt=tok[-n:], n_predict=8, cache_prompt=False, temperature=0))
            for r in range(REPS):
                for n in sizes:
                    if pos + n > len(tok): pos = 7*(r + 1)
                    t = http('/completion', dict(prompt=tok[pos:pos + n], n_predict=1, temperature=0, cache_prompt=False))['timings']; pos += n
                    T.setdefault((arm[0], n), []).append(t['prompt_ms'])
                    print(json.dumps(dict(arm=arm[0], order=order, size=n, ms=t['prompt_ms'], loaded=round(s['loaded']), peak=round(s['peak']))), file=open(OUT, 'a'), flush=True)
            print(f"{arm[0]:14} order {order} loaded {s['loaded']:.0f} peak {s['peak']:.0f} MiB " + ' '.join(f'{n}:{T[arm[0], n][-1]:.0f}' for n in sizes), flush=True)
print('tokens  ' + ''.join(f'{a[0]:>22}' for a in arms))
for n in sizes: print(f'{n:7} ' + ''.join(f'{st.mean(T[a[0], n]):13.0f} ({(st.mean(T[a[0], n])/st.mean(T[arms[0][0], n]) - 1)*100:+5.1f}%)' for a in arms) + '   each ' + ' | '.join(' '.join(f'{x:.0f}' for x in T[a[0], n]) for a in arms))
