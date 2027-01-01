#!/usr/bin/env python3
"""Everything PLAN.md reports, from runs.jsonl (or the published tasks.jsonl).   analyze.py RUNS.jsonl PLAN.json      Written before the first scored run."""
import collections, json, math, sys
PLAN = json.load(open(sys.argv[2])); R = [json.loads(l) for l in open(sys.argv[1])]; G = {}
for r in R: G[r['inf'], r['task']] = r                            # a paired retry replaces the failed block's record
TASKS = {t['name']: t for t in PLAN['tasks']}; gm = lambda x: math.exp(sum(map(math.log, x))/len(x)) if x else float('nan'); Z = 1.959964
def newcombe(a, b, c, d, z=Z):
    """paired difference of proportions, Newcombe's method 10. a both, b only second, c only first, d none. Second minus first"""
    n = a + b + c + d; p2, p1 = (a + b)/n, (a + c)/n
    def w(p): m = (p + z*z/2/n)/(1 + z*z/n); h = z*math.sqrt(p*(1 - p)/n + z*z/4/n/n)/(1 + z*z/n); return m - h, m + h
    (l2, u2), (l1, u1) = w(p2), w(p1); q = (a + b)*(c + d)*(a + c)*(b + d); x = a*d - b*c; phi = 0 if q == 0 else ((max(x - n/2, 0) if x > 0 else x)/math.sqrt(q)); D = p2 - p1
    return D, D - math.sqrt((p2 - l2)**2 - 2*phi*(p2 - l2)*(u1 - p1) + (u1 - p1)**2), D + math.sqrt((u2 - p2)**2 - 2*phi*(u2 - p2)*(p1 - l1) + (p1 - l1)**2)
def tango(b, c, n, z=Z):
    """Tango's score interval for the same difference, from the discordant counts"""
    def s(D):
        A = 2*n; B = -b - c + (2*n - b + c)*D; C = -c*D*(1 - D); q = (math.sqrt(max(0, B*B - 4*A*C)) - B)/(2*A); v = n*(2*q + D*(1 - D)); return (b - c - n*D)/math.sqrt(v) if v > 0 else math.copysign(99, b - c - n*D)
    def root(t):
        lo, hi = -1 + 1e-9, 1 - 1e-9
        for _ in range(200):
            m = (lo + hi)/2
            if s(m) > t: lo = m
            else: hi = m
        return (lo + hi)/2
    return root(z), root(-z)
def mcnemar(b, c): n = b + c; return 1. if n == 0 else min(1., 2*sum(math.comb(n, k) for k in range(min(b, c) + 1))/2**n)
def table(x, y, names):
    X, Y = ({n for n in names if G[k, n]['correct']} for k in (x, y)); a, b, c = len(X & Y), len(Y - X), len(X - Y); return X, Y, a, b, c, len(names) - a - b - c
def arm(name, v):
    S = lambda k: sum(r[k] or 0 for r in v); t = S('total'); ok = S('correct'); tr = [x for r in v for x in r['trace']]; rep = sum(r['reported'] for r in v); false = sum(r['reported'] and not r['correct'] for r in v); rej = sum(r['rejected'] for r in v)
    print(f"{name:9} solved {ok}/{len(v)} ({100*ok/len(v):.1f}%) | visible passes {rep}, of them wrong {false} ({100*false/len(v):.1f}% of tasks, {100*false/max(1, rep):.1f}% of visible passes) | out of actions {sum(r['status'] == 'actions' for r in v)} out of time {sum(r['status'] == 'time' for r in v)} solved without a visible pass {sum(r['correct'] and not r['reported'] for r in v)} | "
          f"actions {len(tr)} rejected {rej} cut at 4096 {sum(x['gen_n'] >= 4096 for x in tr)}\n{'':10}wall {t:.0f} s, {3600*ok/t:.2f} correct tasks/hour | prompt {S('prompt_tokens')} tok {S('prompt_s'):.0f} s {1e3*S('prompt_s')/max(1, S('prompt_tokens')):.2f} ms/tok | answer {S('gen_tokens')} tok {S('gen_s'):.0f} s {1e3*S('gen_s')/max(1, S('gen_tokens')):.2f} ms/tok | tools {S('tool_s'):.0f} s | "
          f"time on solved {sum(r['total'] for r in v if r['correct']):.0f} s, on failed {sum(r['total'] for r in v if not r['correct']):.0f} s | placement {sorted({r['place'] for r in v})}")
def pair(x, y, label):
    names = [n for n in TASKS if (x, n) in G and (y, n) in G]
    if not names: print(f'\n## {label}: no data'); return None
    X, Y, a, b, c, d = table(x, y, names); D, lo, hi = newcombe(a, b, c, d); tl, th = tango(b, c, len(names)); n = len(names)
    print(f"\n## {label}: {y} minus {x}, {n} tasks\nboth {a}, only {y} {b}, only {x} {c}, none {d}\nDIFFERENCE {100*D:+.1f} points, 95% Tango {100*tl:+.1f} to {100*th:+.1f}, Newcombe {100*lo:+.1f} to {100*hi:+.1f}, exact McNemar p {mcnemar(b, c):.3f}")
    for m in (5, 10, 15): l, h = tango(b, c, n, 1.644854); print(f"  a loss of {m:2} points or more is {'excluded' if tl > -m/100 else 'not excluded'} at 95% two-sided, {'excluded' if l > -m/100 else 'not excluded'} one-sided")
    print(f"  only {x}: {sorted(X - Y)}\n  only {y}: {sorted(Y - X)}")
    J = sorted(X & Y); t = [(G[x, k]['total'], G[y, k]['total']) for k in J]
    if J:
        tok = [(G[x, k]['gen_tokens'], G[y, k]['gen_tokens']) for k in J]; print(f"  jointly solved {len(J)}: {sum(p for p, _ in t):.0f} -> {sum(q for _, q in t):.0f} s, {sum(p for p, _ in t)/sum(q for _, q in t):.3f}x, geometric mean {gm([p/q for p, q in t]):.3f}x; answer tokens {sum(p for p, _ in tok)} -> {sum(q for _, q in tok)}")
        same = [k for k in J if G[x, k]['gen_tokens'] == G[y, k]['gen_tokens'] and G[x, k]['requests'] == G[y, k]['requests']]; print(f"  of them with the same number of actions and answer tokens {len(same)}: {sum(G[x, k]['total'] for k in same):.0f} -> {sum(G[y, k]['total'] for k in same):.0f} s")
    F = [k for k in names if k not in X and k not in Y]; print(f"  failed by both {len(F)}: {sum(G[x, k]['total'] for k in F):.0f} -> {sum(G[y, k]['total'] for k in F):.0f} s")
    rate = lambda z: sum(G[z, k]['correct'] for k in names)/sum(G[z, k]['total'] for k in names); print(f"  correct tasks per hour, failures included: {3600*rate(x):.2f} -> {3600*rate(y):.2f} ({rate(y)/rate(x) if rate(x) else float('nan'):.3f}x)")
    for what, key in (('language', lambda k: TASKS[k]['lang']), ('hidden check', lambda k: 'upstream' if TASKS[k]['hidden_upstream'] else 'own')):
        g = collections.defaultdict(list); [g[key(k)].append(k) for k in names]; print(f"  by {what}: " + ', '.join(f"{q} {sum(k in X for k in v)} -> {sum(k in Y for k in v)} of {len(v)}" for q, v in sorted(g.items())))
    out = []
    for q in sorted({TASKS[k]['repo'] for k in names}): m = [k for k in names if TASKS[k]['repo'] != q]; _, _, a_, b_, c_, d_ = table(x, y, m); out.append(((b_ - c_)/len(m), q))
    print(f"  without one repository the difference is {100*min(out)[0]:+.1f} (without {min(out)[1]}) to {100*max(out)[0]:+.1f} ({max(out)[1]})"); return names
arms = [a for p in PLAN['pairs'].values() for a in p if any(k[0] == a for k in G)]
for a in arms: arm(a, [r for (k, _), r in G.items() if k == a])
L = {'a': 'PRIMARY', 'b': 'neighbour placements', 'c': 'third placements'}
for p, (x, y) in PLAN['pairs'].items():
    if any(k[0] == x for k in G): pair(x, y, L[p])
print('\n## flips between any two arms (tasks whose outcome differs)')
for i, x in enumerate(arms):
    for y in arms[i + 1:]:
        m = [n for n in TASKS if (x, n) in G and (y, n) in G]; X, Y, a, b, c, d = table(x, y, m); print(f"{x:9} {y:9} {'within' if x.split('-')[0] == y.split('-')[0] else 'between'} the method: {b + c}/{len(m)} ({c} only {x}, {b} only {y}); same first action {sum(G[x, k]['trace'][0]['raw_sha'] == G[y, k]['trace'][0]['raw_sha'] if 'raw_sha' in G[x, k]['trace'][0] else G[x, k]['trace'][0]['raw'] == G[y, k]['trace'][0]['raw'] for k in m)}")
ls, ss = [a for a in arms if a.startswith('layers')], [a for a in arms if a.startswith('split')]; full = [n for n in TASKS if all((a, n) in G for a in arms)]
if len(ls) > 1 and full:
    d = [sum(G[a, n]['correct'] for a in ss)/len(ss) - sum(G[a, n]['correct'] for a in ls)/len(ls) for n in full]; m = sum(d)/len(d); sd = math.sqrt(sum((x - m)**2 for x in d)/(len(d) - 1)); h = 2.009*sd/math.sqrt(len(d))
    print(f"\n## secondary, mean over placements, tasks as units ({len(full)}): {100*m:+.1f} points, 95% t interval {100*(m - h):+.1f} to {100*(m + h):+.1f}"); w = [n for n, x in zip(full, d) if x == -1]; v = [n for n, x in zip(full, d) if x == 1]; print(f"solved by every layers arm and no split arm {w}\nsolved by every split arm and no layers arm {v}")
print('\n## outcome of every task (ok, FALSE = visible pass but hidden failure, act = out of actions, time) and seconds'); print(f"{'task':20}{'language':12}" + ''.join(f'{a:>15}' for a in arms))
for n in TASKS:
    f = lambda a: '-' if (a, n) not in G else ('ok' if G[a, n]['correct'] else 'FALSE' if G[a, n]['reported'] else 'act' if G[a, n]['status'] == 'actions' else 'time') + f"{G[a, n]['total']:7.0f}"
    print(f"{n:20}{TASKS[n]['lang']:12}" + ''.join(f'{f(a):>15}' for a in arms))
