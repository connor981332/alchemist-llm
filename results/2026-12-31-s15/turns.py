#!/usr/bin/env python3
"""Coding turns, one server per arm, arms forward then reversed.  turns.py OUT.jsonl CASES ORDERS N_PREDICT ARM...   (ARM and env: ink.py)
CASES: comma list of short (6 held-out questions), code (6 held-out file edits), t1..t5 (sizes of mkinputs.py), t3+ (t3 cold, then a follow-up on the cached prefix)
Every answer has N_PREDICT tokens (ignore_eos), follow-ups quote a fixed assistant reply, so that the work is the same in every arm."""
import hashlib, json, statistics as st, sys
from ink import *
OUT, cases, ORDERS, N = sys.argv[1], sys.argv[2].split(','), int(sys.argv[3]), int(sys.argv[4]); arms = [parse(a) for a in sys.argv[5:]]; rows = []
held = json.load(open(IN + '/heldout.json')); u = lambda c: dict(role='user', content=c)
REPLY = dict(role='assistant', content='The code sets up device state, validates its inputs and then dispatches the work. Two improvements: check every size computation for overflow before the allocation, and move the repeated error handling into one helper that returns early.')
NEXT = u('Apply the first improvement to one function of your choice. Show the complete new function and explain in two sentences why it is correct.')
for order in range(ORDERS):
    for arm in (arms if order % 2 == 0 else arms[::-1]):
        with server(arm, f'-{os.path.basename(OUT)[:-6]}-{order}') as s:
            chat([u('Write a haiku about compilers.')], 24, ignore_eos=True); chat([u(open(IN + '/t2.txt').read())], 8, ignore_eos=True)  # shaders
            def go(case, msgs, cache=False):
                m0, c0 = mem(s['pid']), cpu(s['pid']); r = chat(msgs, N, ignore_eos=True, cache_prompt=cache); m1, c1 = mem(s['pid']), cpu(s['pid']); t = r.pop('text')
                rows.append(dict(arm=arm['name'], order=order, case=case, **r, gpu_ms=round(m1[2] - m0[2], 1), cpu_ms=c1 - c0, sha=hashlib.sha256(t.encode()).hexdigest()[:8])); print(json.dumps(rows[-1]), file=open(OUT, 'a'), flush=True)
            for c in cases:
                if c in ('short', 'code'):
                    for p in held:
                        if p['name'].startswith('heldout-' + c[0].replace('c', 'f')): go(p['name'][8:], [u(p['prompt'])])
                else:
                    q = u('Explain what this code does, then suggest two improvements:\n\n' + open(f'{IN}/{c[:2]}.txt').read()); go(c[:2], [q])
                    if c.endswith('+'): go(c[:2] + '-next', [q, REPLY, NEXT], True)
            print(f"{arm['name']:12} order {order} loaded {s['loaded']:.0f} peak {s['peak']:.0f} pinned {s['pinned']:.0f} rss {s['rss']:.0f} available RAM {s['avail']:.0f} MiB helper {helper()}{' OVER THE CEILING' if s.get('over') else ''}", flush=True)
            for r in rows[-1:]: r['peak'] = s['peak']
        for l in open(s['log'], errors='replace'):
            if 'hot:' in l and 'one token' not in l: print('   ', l.strip()[l.strip().index('hot:'):][:170])
names = list(dict.fromkeys(r['case'] for r in rows)); base = arms[0]['name']
f = lambda a, c, g: [g(r) for r in rows if r['arm'] == a and r['case'] == c]
print(f"{'case':9}{'arm':12}{'new tok':>8}{'cached':>7}{'pp tok/s':>9}{'ttft s':>8}{'ms/tok':>8}{'turn s':>8}{'vs first':>9}   turn s by order | same text")
for c in names:
    for a in arms:
        a = a['name']; w = f(a, c, lambda r: r['wall']); print(f"{c:9}{a:12}{f(a, c, lambda r: r['prompt_n'])[0]:8}{f(a, c, lambda r: r['cache_n'] or 0)[0]:7}{st.mean(f(a, c, lambda r: 1000*r['prompt_n']/r['prompt_ms'])):9.1f}{st.mean(f(a, c, lambda r: r['ttft'])):8.2f}"
              f"{st.mean(f(a, c, lambda r: r['predicted_ms']/r['predicted_n'])):8.2f}{st.mean(w):8.2f}{st.mean(f(base, c, lambda r: r['wall']))/st.mean(w):8.3f}x   " + ' '.join(f'{x:.2f}' for x in w) + ' | ' + str(sum(x == y for x, y in zip(f(a, c, lambda r: r['sha']), f(base, c, lambda r: r['sha'])))) + f'/{len(w)}')
for a in arms:
    a = a['name']; x = [r for r in rows if r['arm'] == a]; print(f"{a:12} all: {sum(r['wall'] for r in x)/ORDERS:.1f} s per order, decode {sum(r['predicted_ms'] for r in x)/sum(r['predicted_n'] for r in x):.2f} ms/token, gpu busy {sum(r['gpu_ms'] for r in x)/sum(r['wall']*1e3 for r in x):.2f}, cpu {sum(r['cpu_ms'] for r in x)/sum(r['wall']*1e3 for r in x):.1f} threads")
