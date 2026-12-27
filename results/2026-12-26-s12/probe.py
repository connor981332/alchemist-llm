#!/usr/bin/env python3
"""The one answer of the soak that differed in case: rebuild its prompt from the seed, ask it again on fresh context with token probabilities.  probe.py CORPUS SOAK.jsonl ARM..."""
import json, random, sys
sys.argv, (corpus, soak, *arms) = sys.argv[:1], sys.argv[1:]
from arms import *
corpus = open(corpus, errors='replace').read()
words = 'amber basil cedar delta ember flint grove hazel ivory jade koala lemon maple nylon ocean pearl quartz raven sable tulip'.split()
rows = [json.loads(l) for l in open(soak)]; ac = [r for r in rows if r['phase'] == 'after-cancel']; k = next(i for i, r in enumerate(ac) if not r['ok'])
rng = random.Random(1)
for i in range(5*k + 2): v = rng.random()          # phases mix,cancel,sample,restore,pause: one draw each
r = random.Random(v)
def text(r, n): i = r.randrange(len(corpus) - n - 1); return corpus[i:i + n]
for _ in range(6): n = r.choice([300, 4000, 30000]); r.choice([.05, .3, 1, 2.5]); text(r, n); r.random()
c = f'{r.choice(words)}-{r.randrange(1000, 9999)}-{r.choice(words)}'; a = text(r, 1500); j = r.randrange(len(a) + 1)
print('round', k, 'code', c, 'expected', ac[k]['want']); assert c == ac[k]['want']
msg = f'{a[:j]}\n\nThe code word is {c}.\n\n{a[j:]}\n\nWhat is the code word in the text above? Answer with the code word only.'
print('capitalised words near:', [w for w in ('Amber',) if w in a])
for arm in arms:
    with server(parse(arm), '-probe') as s:
        for cache in (False, False, True):
            o = http('/v1/chat/completions', dict(messages=[dict(role='user', content=msg)], max_tokens=48, temperature=0, cache_prompt=cache, reasoning_effort='off', logprobs=True, top_logprobs=4))
            t = o['choices'][0]['logprobs']['content'][0]; print(arm, 'cache', cache, repr(o['choices'][0]['message']['content']), [(x['token'], round(x['logprob'], 3)) for x in t['top_logprobs']], flush=True)
