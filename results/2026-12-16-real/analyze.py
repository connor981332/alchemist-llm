#!/usr/bin/env python3
"""Tables for the evaluation plan (PLAN.md). analyze.py RUNS.jsonl [repeat filter]"""
import collections, json, math, statistics as st, sys
R = [json.loads(l) for l in open(sys.argv[1])]
if len(sys.argv) > 2: R = [r for r in R if r['rep'] == int(sys.argv[2])]
G = collections.defaultdict(dict)
for r in R: G[r['inf'], r['arm']][r['task'], r['step'], r['rep']] = r
gm = lambda x: math.exp(sum(map(math.log, x))/len(x)) if x else float('nan')
print('configuration          steps correct false-done  wall s  correct/h  median s  p90 s  first edit  prompt tok  prompt s  gen tok  gen s  tool s  requests')
for c, d in sorted(G.items()):
    v = list(d.values()); n = len(v); ok = sum(r['correct'] for r in v); t = sum(r['total'] for r in v); s = sorted(r['total'] for r in v); f = [r['first'] for r in v if r['first']]
    S = lambda k: sum(r[k] for r in v)
    print(f"{c[0]+'+'+c[1]:22} {n:5} {ok:7} {sum(r['reported'] and not r['correct'] for r in v):10} {t:7.0f} {ok/t*3600:10.1f} {st.median(s):9.1f} {s[min(n-1, int(.9*n))]:6.1f} {st.median(f) if f else 0:11.1f} {S('prompt_tokens'):11} {S('prompt_s'):9.0f} {S('gen_tokens'):8} {S('gen_s'):6.0f} {S('tool_s'):7.0f} {S('requests'):9}")
def pair(a, b, label):
    if a not in G or b not in G: return
    k = sorted(set(G[a]) & set(G[b])); A = [G[a][x] for x in k]; B = [G[b][x] for x in k]
    ta, tb = sum(r['total'] for r in A), sum(r['total'] for r in B); oa, ob = sum(r['correct'] for r in A), sum(r['correct'] for r in B)
    both = [(x['total'], y['total']) for x, y in zip(A, B) if x['correct'] and y['correct']]
    rate = (ob/tb)/(oa/ta) if oa else float('nan')
    print(f"{label:42} n {len(k):3}  correct {oa:2} -> {ob:2}  wall {ta:6.0f} -> {tb:6.0f} s  correct per hour {rate:5.2f}x  both solved {len(both):2}, time ratio sum {sum(x for x, _ in both)/max(1e-9, sum(y for _, y in both)):5.2f}x, geometric mean {gm([x/y for x, y in both]):5.2f}x")
P = [(('deployed','explore'),('ubatch','index'),'PRIMARY combined'), (('deployed','explore'),('ubatch','explore'),'inference, explore agent'), (('deployed','guided'),('ubatch','guided'),'inference, guided agent'),
     (('deployed','index'),('ubatch','index'),'inference, index agent'), (('deployed','explore'),('deployed','guided'),'protocol, deployed'), (('ubatch','explore'),('ubatch','guided'),'protocol, ubatch'),
     (('deployed','guided'),('deployed','index'),'representation, deployed'), (('ubatch','guided'),('ubatch','index'),'representation, ubatch'), (('deployed','explore'),('ubatch','guided'),'combined without the index')]
print(); [pair(*p) for p in P]
print('\nby category: deployed+explore -> ubatch+index, then -> ubatch+guided')
cat = collections.defaultdict(set)
for r in R:
    cat[r['kind']].add((r['task'], r['step'], r['rep'])); cat['lang '+r['lang']].add((r['task'], r['step'], r['rep']))
full = dict(G)
for k in sorted(cat):
    for c in full: G[c] = {x: y for x, y in full[c].items() if x in cat[k]}
    pair(*P[0][:2], k); pair(*P[-1][:2], '')
G.update(full)
print('\nstep                        ' + ' '.join(f'{a[0][:3]+"+"+a[1]:>14}' for a in sorted(G)))
for k in sorted({x for d in G.values() for x in d}):
    print(f"{k[0]+' '+str(k[1])+' r'+str(k[2]):27}", *(f"{('ok ' if G[a][k]['correct'] else 'WRONG ' if G[a][k]['reported'] else 'fail ')+format(G[a][k]['total'], '.1f'):>14}" if k in G[a] else f"{'-':>14}" for a in sorted(G)))
h = [r['hw'] for r in R]
for c, d in sorted(G.items()):
    h = [r['hw'] for r in d.values()]
    print(c, {k: round(st.mean(x[k] for x in h), 3) for k in h[0]}, 'max', {k: max(x[k] for x in h) for k in ('rss_mib', 'vram_mib', 'throttled')})
