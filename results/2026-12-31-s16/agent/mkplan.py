#!/usr/bin/env python3
"""The frozen manifest: blocks, arm order and one record per task with the hashes of everything that is scored.  mkplan.py WORKDIR > plan.json   (needs prepared.json of prepare.py)"""
import hashlib, json, random, sys
sys.dont_write_bytecode = True
from tasks import T, SMOKE
P = json.load(open(sys.argv[1] + '/prepared.json')); h = lambda x: hashlib.sha256(x if isinstance(x, bytes) else json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]
names = [n for n in T if n != SMOKE and P.get(n, {}).get('ok')]; rng = random.Random(20261231); by = {}
for n in names: by.setdefault(T[n]['lang'], []).append(n)
deal = []
for l in sorted(by): rng.shuffle(by[l]); deal += by[l]
K = 6; blocks = [deal[i::K] for i in range(K)]                     # every block gets its share of every language
for b in blocks: rng.shuffle(b)
O = [['layers', 'split', 'split-b', 'layers-b'], ['split', 'layers', 'layers-b', 'split-b'], ['layers-b', 'split-b', 'split', 'layers'], ['split-b', 'layers-b', 'layers', 'split'], ['layers', 'split', 'split-b', 'layers-b'], ['split', 'layers', 'layers-b', 'split-b']]
C = ['layers-c', 'split-c']
task = lambda n: dict(name=n, repo=T[n]['repo'], lang=T[n]['lang'], kind=T[n]['kind'], fix=T[n]['sha'], parent=P[n]['parent'], date=P[n]['date'], files_in_tree=P[n]['files'], hidden_upstream=T[n]['files'], hidden_own=sorted(T[n]['hid']),
                      goal_sha=h(T[n]['goal']), example_sha=h(T[n]['ex']), hidden_sha=h(T[n]['hid']), commands_sha=h([T[n]['test'], T[n]['check'], T[n]['prep']]), visible_s=P[n]['visible_s'])
json.dump(dict(pairs=dict(a=['layers', 'split'], b=['layers-b', 'split-b'], c=C), run=['a', 'b'], smoke=SMOKE, blocks=[dict(block=i + 1, order=O[i] + (C if i % 2 == 0 else C[::-1]), tasks=b) for i, b in enumerate(blocks)], tasks=[task(n) for n in names]), sys.stdout, indent=1); print()
