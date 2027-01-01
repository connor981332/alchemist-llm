#!/usr/bin/env python3
"""Is the resident set what we think.  placed.py ARM...   Two fixed greedy requests per arm: expert buffer on the card, hit counts of the log, peak, text and top log probability. The same set gives the same hits and text."""
import hashlib, sys
from ink import *
q = json.load(open(IN + '/heldout.json'))
for a in map(parse, sys.argv[1:]):
    a['env']['GGML_VK_ALLOC_LOG'] = '1'
    with server(a, '-placed') as s:
        h = hashlib.sha256()
        for p in (q[0], q[-1]): r = http('/v1/chat/completions', dict(messages=[dict(role='user', content=p['prompt'])], max_tokens=150, temperature=0, seed=1, reasoning_effort='none', ignore_eos=True, logprobs=True, top_logprobs=3)); h.update(json.dumps([(x['token'], round(x['logprob'], 4)) for x in r['choices'][0]['logprobs']['content']]).encode())
    t = open(s['log'], errors='replace').read(); al = [float(x) for x in re.findall(r'vkalloc (\d+\.\d+) MiB', t)]
    print(f"{a['name']:12} loaded {s['loaded']:.0f} peak {s['peak']:.0f} MiB, samples {s['n']} longest gap {1e3*s['gap']:.0f} ms, text+probabilities {h.hexdigest()[:10]}, buffers 2500-3300 MiB {sorted({x for x in al if 2500 < x < 3300})} |", *[re.search(r'\d+ ids, [\d.]+% hits', l)[0] for l in t.splitlines() if ' hot: ' in l and '% hits' in l][:1], flush=True)
