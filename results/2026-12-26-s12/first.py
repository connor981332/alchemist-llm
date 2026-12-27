#!/usr/bin/env python3
"""First answer token on fresh code-word prompts, each arm against the first arm (the CPU).  first.py CORPUS N OUT.json ARM..."""
import json, math, random, sys
argv = sys.argv; sys.argv = argv[:1]
from arms import *
corpus = open(argv[1], errors='replace').read(); N = int(argv[2]); W = 'amber basil cedar delta ember flint grove hazel ivory jade koala lemon maple nylon ocean pearl quartz raven sable tulip'.split()
r = random.Random(1212); Q = []
for i in range(N):
    c = f'{r.choice(W)}-{r.randrange(1000, 9999)}-{r.choice(W)}'; n = r.choice([1500, 1500, 3000, 6000]); a = r.randrange(len(corpus) - n - 1); a = corpus[a:a + n]; j = r.randrange(n)
    Q.append((c, f'{a[:j]}\n\nThe code word is {c}.\n\n{a[j:]}\n\nWhat is the code word in the text above? Answer with the code word only.'))
res = {}
for arm in argv[4:]:
    name = arm.split(',')[0]
    with server(parse(arm), '-first') as s:
        v = []
        for c, m in Q:
            o = http('/v1/chat/completions', dict(messages=[dict(role='user', content=m)], max_tokens=24, temperature=0, cache_prompt=False, reasoning_effort='off', logprobs=True, top_logprobs=20)); x = o['choices'][0]
            v.append(dict(ok=c in x['message']['content'], loose=c in x['message']['content'].lower(), n=o['timings']['prompt_n'], top={t['token']: t['logprob'] for t in x['logprobs']['content'][0]['top_logprobs']}))
    res[name] = v; json.dump(res, open(argv[3], 'w'))
    ref = res[argv[4].split(',')[0]]; kl = []; good = []
    for (c, _), a, b in zip(Q, ref, v):
        fl = min(b['top'].values()); kl.append(sum(math.exp(p) * (p - b['top'].get(t, fl)) for t, p in a['top'].items()))
        good.append(max([p for t, p in b['top'].items() if t and c.startswith(t)] or [fl]))
    k = sorted(kl); print(f"{name:18} exact {sum(q['ok'] for q in v)}/{N} ignoring case {sum(q['loose'] for q in v)}/{N}  KL from the first arm mean {sum(k)/N:.4f} median {k[N//2]:.4f} max {k[-1]:.3f}  log p(right first token) mean {sum(good)/N:.4f} worst {min(good):.3f}  top token as reference {sum(max(a['top'], key=a['top'].get) == max(b['top'], key=b['top'].get) for a, b in zip(ref, v))}/{N}", flush=True)
