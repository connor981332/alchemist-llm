#!/usr/bin/env python3
"""Placement of single experts from routing traces (stdlib only). Shared weights cost their bytes once, every visit of a layer counts.
  place.py TRAIN.ids HELD.ids SIZES.json BUDGET_MIB,... OUTDIR [KEY=VALUE us parameters]
TRAIN and HELD: LLAMA_HOT_TRACE_IDS files, only calls with one token are used. SIZES: {"layer": MiB of one expert}.
Model of a visit with m of 8 experts on the host: max(h0 + h1*m*size/4.27 if m, g1*(8-m)) + fixed. Policies: whole = the control (whole looped layers, then single ones), loop = by count, looped
layers except 6 and 17 first ... see POLICIES. Writes place-POLICY-BUDGET.txt ("place layer expert ..") and prints held-out hits by pass and modeled us per token."""
import array, collections, json, sys
P = dict(h0=20., h1=65., g0=15., g1=22., wait=4.); [P.__setitem__(k, float(v)) for k, v in (a.split('=') for a in sys.argv[6:])]
N, PH = 128, 24
def phys(v): return v if v < 24 else 6 + (v - 24) % 12
def passno(v): return 0 if v < 6 or 18 <= v < 24 else 1 if v < 24 else 2 + (v - 24)//12
def load(f):
    a = array.array('i'); a.frombytes(open(f, 'rb').read()); i = 0; r = []
    while i + 2 <= len(a):
        il, n = a[i], a[i + 1]
        if n == 1 and i + 10 <= len(a): r.append((il, tuple(a[i + 2:i + 10])))
        i += 2 + 8*n
    return r
train, held = load(sys.argv[1]), load(sys.argv[2]); size = {int(k): v for k, v in json.load(open(sys.argv[3])).items()}; out = sys.argv[5]
def cost(m, l): h = P['h0'] + P['h1']*m*size[l]/4.27 if m else 0; g = P['g0'] + P['g1']*(8 - m)*size[l]/4.27 if m < 8 else 0; return max(h, g) + (P['wait'] if m else 0)
def evaluate(res, tr):
    t = 0.; hit = collections.Counter(); n = collections.Counter(); allhit = 0
    for v, ids in tr:
        l = phys(v); m = sum((l, e) not in res for e in ids); t += cost(m, l); hit[passno(v)] += 8 - m; n[passno(v)] += 8; allhit += m == 0
    return t/(len(tr)/48), {p: 100*hit[p]/n[p] for p in sorted(n)}, 100*allhit/len(tr)
count = collections.Counter((phys(v), e) for v, ids in train for e in ids)
def fill(order, budget):
    res = set(); used = 0.
    for x in order:
        if x not in res and used + size[x[0]] <= budget: res.add(x); used += size[x[0]]
    return res
allx = [(l, e) for l in range(PH) for e in range(N)]
def by_count(layers=range(PH)): return sorted((x for x in allx if x[0] in layers), key=lambda x: -count[x]*1.)
def whole(b): return fill([(l, e) for l in [11, 12, 10, 13, 9, 14, 8, 15, 7, 16, 6, 17] for e in range(N)], int(b/size[7]/128 + 1e-9)*size[7]*128 + 1e-6)
def edge(b):  # the control's layers without their coldest experts, which pay for the hottest ones of 6 and 17
    return fill(by_count(range(6, 18)), b)
def makespan(b, seed=None):
    """start from the counts, then swap: marginal value of an expert under the cost model, recomputed in rounds"""
    res = fill(by_count(), b)
    inst = collections.defaultdict(list)
    for i, (v, ids) in enumerate(train):
        for e in ids: inst[phys(v), e].append(i)
    best, bt = set(res), evaluate(res, train)[0]
    step = 0.25
    for _ in range(14):
        miss = [sum((phys(v), e) not in res for e in ids) for v, ids in train]
        gain = {}
        for x, ii in inst.items():
            l = x[0]; gain[x] = sum((cost(miss[i], l) - cost(miss[i] - 1, l)) if x not in res else (cost(miss[i] + 1, l) - cost(miss[i], l)) for i in ii)/size[l]
        ins = sorted((x for x in gain if x not in res), key=lambda x: -gain[x]); outs = sorted(res, key=lambda x: gain.get(x, 0)); k = max(4, int(len(res)*step)); new = set(res)
        for a, o in zip(ins[:k], outs[:k]):
            if gain[a] > gain.get(o, 0): new.discard(o); new.add(a)
        new = fill(sorted(new, key=lambda x: -gain.get(x, 0)) + ins, b); t = evaluate(new, train)[0]
        if t < bt: best, bt, res = set(new), t, new
        else: step /= 2; res = set(best)
    return best
POL = dict(whole=whole, looped=edge, count=lambda b: fill(by_count(), b), makespan=makespan)
print(f'{len(train)//48} training and {len(held)//48} held-out tokens; model {P}')
top = lambda l: sum(sorted((count[l, e] for e in range(N)), reverse=True)[:64])/max(1, sum(count[l, e] for e in range(N)))
print('share of the uses that go to the 64 most used experts, by layer:', ' '.join(f'{l}:{100*top(l):.0f}' for l in range(PH)))
for b in map(float, sys.argv[4].split(',')):
    for n, f in POL.items():
        res = f(b); t, h, a = evaluate(res, held); tt = evaluate(res, train)[0]; per = collections.Counter(l for l, _ in res)
        with open(f'{out}/place-{n}-{b:.0f}.txt', 'w') as o:
            for l in range(PH): print('place', l, *sorted(e for k, e in res if k == l), file=o)
        print(f'{b:6.0f} MiB {n:9} used {sum(size[l] for l, _ in res):6.0f}  held-out {t/1000:6.2f} ms/token of experts (train {tt/1000:6.2f}), hits single {h[0]:3.0f}% passes {h[1]:3.0f} {h[2]:3.0f} {h[3]:3.0f}%, no miss {a:3.0f}% | per layer {" ".join(str(per[l]) for l in range(PH))}')
