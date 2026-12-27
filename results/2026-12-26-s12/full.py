#!/usr/bin/env python3
"""One prompt that fills the context, with a needle, then an extension of it.  full.py CORPUS TOKENS ARM..."""
import sys
from arms import *
corpus = open(sys.argv[1], errors='replace').read(); N = int(sys.argv[2])
for a in map(parse, sys.argv[3:]):
    with server(a, '-full') as s:
        tok = http('/tokenize', dict(content=corpus))['tokens']; needle = http('/tokenize', dict(content='\n\nThe code word is quartz-4711-heron.\n\n'))['tokens']
        q = http('/tokenize', dict(content='\n\nQuestion: what is the code word in the text above?\nAnswer: The code word is'))['tokens']; k = N//3
        p = tok[:k] + needle + tok[k:N - len(needle) - len(q)] + q
        o = http('/completion', dict(prompt=p, n_predict=64, temperature=0, cache_prompt=True, return_tokens=True, ignore_eos=True)); t = o['timings']
        e = http('/completion', dict(prompt=p + o['tokens'] + tok[N:N + 600] + q, n_predict=32, temperature=0, cache_prompt=True))
        print(f"{a[0]}: {t['prompt_n']} tokens in {t['prompt_ms']/1e3:.1f} s, decode {t['predicted_ms']/t['predicted_n']:.2f} ms/token, needle {'found' if 'quartz-4711-heron' in o['content'] else 'MISSING ' + repr(o['content'][:80])}, after {e['timings']['prompt_n']} more {'found' if 'quartz-4711-heron' in e['content'] else 'MISSING'}; loaded {s['loaded']:.0f} peak {max(s['peak'], fdinfo(s['p'].pid)):.0f} MiB", flush=True)
