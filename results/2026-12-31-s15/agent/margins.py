#!/usr/bin/env python3
"""At the first token where the arms differ in each step: how close was the choice?  margins.py PROMPTS.gz    env: env.sh, ARM_LAYERS, ARM_SPLIT"""
import gzip, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/..')
from ink import parse, server, http
D = {}
for l in gzip.open(sys.argv[1], 'rt'):
    inf, arm, task, step, rep, i, force, prompt, raw = json.loads(l)
    if rep == 0: D.setdefault((task, step), {}).setdefault(inf, []).append((prompt, raw))
Q = []
for k, d in D.items():
    for (p, a), (q, b) in zip(d['layers'], d['split']):
        if p != q: print(k, 'prompts differ before the answers do'); break
        if a != b: Q.append((k, p, a, b)); break
print(len(Q), 'steps with a first difference, of', len(D), flush=True); R = {}
tok = lambda s: http('/tokenize', dict(content=s, add_special=False, parse_special=False))['tokens']
for e in ('ARM_LAYERS', 'ARM_SPLIT'):
    with server(parse(os.environ[e]), '-margins') as s:
        for k, p, a, b in Q:
            ta, tb = tok(a), tok(b); n = 0
            while n < min(len(ta), len(tb)) and ta[n] == tb[n]: n += 1
            pre = http('/tokenize', dict(content=p, add_special=True, parse_special=True))['tokens'] + ta[:n]
            r = http('/completion', dict(prompt=pre, n_predict=1, temperature=0, n_probs=20, cache_prompt=True))
            t = {x['id']: x['logprob'] for x in r['completion_probabilities'][0]['top_logprobs']}
            end = lambda t_: t_[n] if n < len(t_) else None
            R.setdefault(k, [n]).append((t.get(end(ta)), t.get(end(tb)), max(t, key=t.get) == end(ta), max(t, key=t.get) == end(tb)))
f = lambda x: '   <top20' if x is None else f'{math.exp(x):9.3f}'
print('step                 token | layers server: P(layers choice) P(split choice) | split server: the same')
for k, (n, L, S) in R.items(): print(f'{k[0]:17}{k[1]} {n:6} | {f(L[0])} {f(L[1])} | {f(S[0])} {f(S[1])}', '| tops', *['layers' if x[2] else 'split' if x[3] else 'other' for x in (L, S)])
