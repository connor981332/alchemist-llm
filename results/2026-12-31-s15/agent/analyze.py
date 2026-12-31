#!/usr/bin/env python3
"""Tables for PLAN.md.  analyze.py RUNS.jsonl     (rows of Session 6's bench.py, arms layers and split, repeats 0 and 1)"""
import collections, json, math, sys
R = [json.loads(l) for l in open(sys.argv[1])]; ARMS = ('layers', 'split'); G = {(r['inf'], r['rep'], r['task'], r['step']): r for r in R}; keys = sorted({(r['task'], r['step']) for r in R}); reps = sorted({r['rep'] for r in R})
gm = lambda x: math.exp(sum(map(math.log, x))/len(x)) if x else float('nan')
def line(name, v):
    S = lambda k: sum(r[k] for r in v); t = S('total'); ok = S('correct'); tr = [x for r in v for x in r['trace']]; bad = [x for x in tr if str(x['out']).startswith('rejected')]; cut = sum(x['gen_n'] >= 4096 for x in tr)
    print(f"{name:12} steps {len(v):3} correct {ok:3} false-done {sum(r['reported'] and not r['correct'] for r in v):2} gave up {sum(r['status'] == 'actions' for r in v):2} timeouts {sum(r['status'] == 'time' for r in v):2} | wall {t:7.1f} s  CORRECT/HOUR {ok/t*3600:6.2f} | requests {len(tr):4} rejected {len(bad):3} cut at 4096 {cut:2} | prompt {S('prompt_tokens'):7} tok {S('prompt_s'):6.1f} s {1e3*S('prompt_s')/max(1, S('prompt_tokens')):5.2f} ms/tok | answer {S('gen_tokens'):6} tok {S('gen_s'):6.1f} s {1e3*S('gen_s')/max(1, S('gen_tokens')):5.2f} ms/tok | tools {S('tool_s'):5.1f} s")
print('each repeat, then pooled'); sel = lambda a, p=None: [r for r in R if r['inf'] == a and (p is None or r['rep'] == p)]
for a in ARMS:
    for p in reps: line(f'{a} r{p}', sel(a, p))
for a in ARMS: line(a, sel(a))
rate = {a: sum(r['correct'] for r in sel(a))/sum(r['total'] for r in sel(a)) for a in ARMS}; print(f"\nPRIMARY pooled ratio split/layers {rate['split']/rate['layers'] if rate['layers'] else float('nan'):.3f}x; per repeat " + ' '.join(f"{(sum(r['correct'] for r in sel('split', p))/sum(r['total'] for r in sel('split', p)))/(sum(r['correct'] for r in sel('layers', p))/sum(r['total'] for r in sel('layers', p))):.3f}x" for p in reps))
for p in reps:
    A, B = ({k for k in keys if G[a, p, *k]['correct']} for a in ARMS); both = A & B; t = [(G['layers', p, *k]['total'], G['split', p, *k]['total']) for k in both]
    print(f"r{p}: solved layers {len(A)} split {len(B)} both {len(both)} | only layers {sorted(A - B)} | only split {sorted(B - A)} | jointly solved time {sum(x for x, _ in t):.1f} -> {sum(y for _, y in t):.1f} s ({sum(x for x, _ in t)/max(1e-9, sum(y for _, y in t)):.3f}x, geometric mean {gm([x/y for x, y in t]):.3f}x)")
for a in ARMS: print(f"{a}: outcomes equal in both repeats {sum(len({G[a, p, *k]['correct'] for p in reps}) == 1 for k in keys)}/{len(keys)}, answers identical {sum(len({tuple(x['raw'] for x in G[a, p, *k]['trace']) for p in reps}) == 1 for k in keys)}/{len(keys)}")
print('\nstep' + ' '*23 + ''.join(f'{a + " r" + str(p):>14}' for a in ARMS for p in reps) + '   answer tokens')
for k in keys:
    rs = [G[a, p, *k] for a in ARMS for p in reps]; print(f'{k[0] + " " + str(k[1]):27}' + ''.join(f"{('ok' if r['correct'] else 'FALSE' if r['reported'] else 'fail') + format(r['total'], '8.1f'):>14}" for r in rs) + '   ' + ' '.join(str(r['gen_tokens']) for r in rs))
for a in ARMS: h = [r['hw'] for r in sel(a) if r['hw']]; print(a, 'most MiB on the card', max(x['vram_mib'] for x in h), 'rss', max(x['rss_mib'] for x in h), 'median MHz', sorted(x['mhz'] for x in h)[len(h)//2], 'mean gpu', round(sum(x['gpu'] for x in h)/len(h), 2), 'cpu', round(sum(x['cpu'] for x in h)/len(h), 2))
