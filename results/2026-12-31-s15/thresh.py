#!/usr/bin/env python3
"""LLAMA_HOT_MAX_TOKENS by the number of new tokens, on calibration text only (train.json).  thresh.py OUT.jsonl ORDERS SIZES ARM...
cold: a prompt of exactly SIZE tokens. next: SIZE new tokens behind a cached conversation of about 2000 tokens that only grows. Every request generates GEN tokens (default 24), turn = prompt + decode.
The batches that the context really got come from LLAMA_UBATCH_LOG."""
import statistics as st, sys
from ink import *
OUT, ORDERS, sizes, arms = sys.argv[1], int(sys.argv[2]), [int(x) for x in sys.argv[3].split(',')], [parse(a) for a in sys.argv[4:]]; G = int(os.environ.get('GEN', 24)); rows = []
text = '\n\n'.join(p['prompt'] for p in json.load(open(IN + '/train.json')))
for order in range(ORDERS):
    for arm in arms if order % 2 == 0 else arms[::-1]:
        arm = dict(arm, env={**arm['env'], 'LLAMA_UBATCH_LOG': '1'})
        with server(arm, f'-{os.path.basename(OUT)[:-6]}-{order}') as s:
            tok = http('/tokenize', dict(content=text))['tokens']; pos = 0
            def take(n):
                global pos
                r = [tok[(pos + i) % len(tok)] for i in range(n)]; pos += n; return r
            def ask(ids, cache, case, k):
                l0 = os.path.getsize(s['log']); r = http('/completion', dict(prompt=ids, n_predict=G, temperature=0, ignore_eos=True, cache_prompt=cache, return_tokens=True)); t = r['timings']; time.sleep(.05)
                b = [int(x) for x in re.findall(r'ubatch: main (\d+) tokens', open(s['log'], errors='replace').read()[l0:])]
                if case: rows.append(dict(arm=arm['name'], order=order, case=case, size=k, prompt_n=t['prompt_n'], cache_n=t['cache_n'], batches=b, prompt_ms=t['prompt_ms'], decode_ms=t['predicted_ms'], n=t['predicted_n'])); print(json.dumps(rows[-1]), file=open(OUT, 'a'), flush=True)
                return r['tokens']
            ask(take(600), False, '', 0); ask(take(30), False, '', 0)
            for k in sizes: ask(take(k), False, 'cold', k)
            conv = take(2000); conv += ask(conv, True, '', 0)
            for k in sizes: conv += take(k); conv += ask(conv, True, 'next', k)
            print(f"{arm['name']} order {order} peak {s['peak']:.0f} pinned {s['pinned']:.0f} rss {s['rss']:.0f} available {s['avail']:.0f} helper {helper()}", flush=True)
print(f"{'case':6}{'size':>5}  " + ''.join(f"{a['name']:>16}" for a in arms) + '   mean prompt ms, batches of the first arm')
for c in ('cold', 'next'):
    for k in sizes:
        f = lambda a: [r for r in rows if r['arm'] == a and r['case'] == c and r['size'] == k]
        print(f'{c:6}{k:5}  ' + ''.join(f"{st.mean(r['prompt_ms'] for r in f(a['name'])):16.0f}" for a in arms) + '   ' + str(f(arms[0]['name'])[0]['batches']))
    print(f'{c:6} sum   ' + ''.join(f"{sum(r['prompt_ms'] + r['decode_ms'] for r in rows if r['arm'] == a['name'] and r['case'] == c)/ORDERS:16.0f}" for a in arms) + '   turn ms, all sizes once')
