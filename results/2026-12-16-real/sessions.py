#!/usr/bin/env python3
"""Persistent sessions through llama-server with MTP: what is reused, what it costs, and whether the answer equals a fresh evaluation.
sessions.py WORKDIR OUT.jsonl CONF[,CONF]   TOKENS=ids.json (ordinary source text)
Each case leaves the server in some state, then sends a request twice: from the cache, and fresh (cache_prompt false).
Answers are compared token by token. At the first difference the gap between the two best candidates is recorded: a small gap is rounding between
different batch cuts (checkpoint restore itself is bitwise exact, state-q8-*.txt), a large gap would be wrong state."""
import json, os, sys, time
OUT, CONF = sys.argv[2], sys.argv[3].split(',')
sys.argv = ['bench.py', sys.argv[1], '/dev/null', 'deployed']
import bench
ids = json.load(open(os.environ['TOKENS'])); GEN = 64
def ask(p, cache=True, n=GEN):
    r = bench.post('completion', prompt=p, n_predict=n, temperature=0, cache_prompt=cache, n_probs=2, return_tokens=True); t = r['timings']
    return dict(tok=r['tokens'], probs=r.get('completion_probabilities', []), n=t['prompt_n'], ms=t['prompt_ms'])
def gap(x, i):
    try: c = x['probs'][i]; c = c.get('top_logprobs') or c.get('top_probs'); v = [y.get('logprob', y.get('prob')) for y in c]; return round(abs(v[0]-v[1]), 4)
    except (IndexError, KeyError, TypeError): return None
def case(conf, name, base, p, rss):
    a = ask(p); b = ask(p, False)
    d = next((i for i, (x, y) in enumerate(zip(a['tok'], b['tok'])) if x != y), None)
    row = dict(conf=conf, case=name, base=base, length=len(p), evaluated=a['n'], cached_s=round(a['ms']/1e3, 3), fresh_s=round(b['ms']/1e3, 3), first_difference=d, gap=None if d is None else [gap(a, d), gap(b, d)], rss_mib=rss())
    print(row, flush=True)
    with open(OUT, 'a') as f: print(json.dumps(row), file=f)
for conf in CONF:
    bench.INF = conf
    with bench.Server() as s:
        rss = lambda: s.samples[-1][5] if s.samples else None
        for N in (6000, 16000):
            A, o = ids[:N], ids[N:N+3000]; new = ids[36000:]
            ask(A, False);                     case(conf, 'append 300', N, A+o[:300], rss)
            ask(A, False); ask(A+o[:300]);     case(conf, 'undo last turn, other turn', N, A+new[:300], rss)
            ask(A, False); r = ask(A);         case(conf, 'retry the same prompt', N, A, rss)
            ask(A, False); g = ask(A)['tok'];  case(conf, 'tool result after the answer', N, A+g+new[:200], rss)
            ask(A, False)
            for k in range(1, 7): ask(A+o[:300*k], n=8)
            case(conf, 'undo three of six turns', N, A+o[:900]+new[:300], rss)
            ask(A, False);                     case(conf, 'edit in the middle', N, A[:N//2]+new[:50]+A[N//2+50:], rss)
            ask(A, False)
            for k in range(3): ask(new[k*4000:k*4000+6000], n=8)
            case(conf, 'return after three other conversations', N, A+o[:300], rss)
        L = ids[:6000]
        for k in range(30): L = L+ids[6000+250*k:6250+250*k]; L = L+ask(L, n=24)['tok']
        case(conf, 'thirty turns, then one more', 6000, L+new[:200], rss)
