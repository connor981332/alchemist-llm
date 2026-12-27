#!/usr/bin/env python3
"""Run past the end of a small context, with and without --context-shift.  shift.py CORPUS"""
import sys, urllib.error
from arms import *
corpus = open(sys.argv[1], errors='replace').read()
C = '-c 4096 -b 2048 -ub 1024 -fa on -t 8 -np 1 -ctk q8_0 -ctv q8_0 -lm none --no-webui -lv 4 --jinja --spec-type draft-mtp --spec-draft-n-max 3'
for x in ('--context-shift', '--no-context-shift'):
    a = parse('split,LLAMA_HOT_MIB=1150,COMMON=' + C + ',XARGS=' + x)
    with server(a, '-shift') as s:
        q = dict(prompt='def quicksort(xs):', n_predict=64, temperature=0, cache_prompt=False, ignore_eos=True); ref = http('/completion', q)['content']
        for n, m in ((3000, 2500), (9000, 16)):
            tok = http('/tokenize', dict(content=corpus[:60000]))['tokens'][:n]
            try: o = http('/completion', dict(prompt=tok, n_predict=m, temperature=0, ignore_eos=True)); r = f"{o['tokens_predicted']} tokens, stop {o['stop_type']}, truncated {o['truncated']}, end {o['content'][-60:]!r}"
            except urllib.error.HTTPError as e: r = f'HTTP {e.code} {e.read()[:120]!r}'
            print(f'{x} prompt {n} + {m}: {r}; alive {s["p"].poll() is None}, fixed request same {http("/completion", q)["content"] == ref}', flush=True)
    for l in open(s['log'], errors='replace'):
        if 'ctx_shift' in l or 'context shift' in l: print('  log:', l.strip()[14:150]); break
