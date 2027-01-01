#!/usr/bin/env python3
"""Is a reused graph of a balanced batch planned from its own tensors?  arenas.py OUT.jsonl ARM...    (ARM and env: ink.py)
Cold prompts whose batch sizes alternate, so that #31156 reuses an older graph. Compares each answer and the first token's probabilities with the same prompt
on the first arm, which should be one with LLAMA_GRAPH_ARENAS_DISABLE=1."""
import sys
from ink import *
OUT, arms = sys.argv[1], [parse(a) for a in sys.argv[2:]]; text = '\n\n'.join(p['prompt'] for p in json.load(open(IN + '/train.json'))); SIZES = (1004, 304, 1004, 304, 704, 1004, 304, 704, 54, 1004); ref = None
for arm in arms:
    with server(arm, '-arenas') as s:
        tok = http('/tokenize', dict(content=text))['tokens']; rows = []
        for i, n in enumerate(SIZES):
            r = http('/completion', dict(prompt=tok[i*137:i*137 + n], n_predict=12, temperature=0, ignore_eos=True, cache_prompt=False, n_probs=20))
            p = {x['id']: x['logprob'] for x in r['completion_probabilities'][0]['top_logprobs']}; rows.append((n, r['content'], p)); print(json.dumps(dict(arm=arm['name'], i=i, n=n, prompt_ms=r['timings']['prompt_ms'], text=r['content'], top=p)), file=open(OUT, 'a'), flush=True)
        ref = ref or rows
        d = [max(abs(a[2][k] - b[2][k]) for k in list(a[2])[:5] if k in b[2]) if set(list(a[2])[:5]) & set(b[2]) else 99 for a, b in zip(ref, rows)]
        print(f"{arm['name']:14} same text {sum(a[1] == b[1] for a, b in zip(ref, rows))}/{len(SIZES)}  largest change of the top 5 log probabilities by request", ' '.join(f'{x:.3f}' for x in d), f"peak {s['peak']:.0f} MiB", flush=True)
