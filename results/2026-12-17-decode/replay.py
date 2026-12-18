#!/usr/bin/env python3
"""Replay recorded agent requests with identical prompts and outputs. replay.py WORKDIR PROMPTS.gz OUT.jsonl RECORDED_INF ARM conf[,conf...]
The output is forced with a grammar that allows only the recorded text, so every configuration does the same work and the prompt cache sees the same conversation."""
import gzip, json, sys, time
P, OUT, SRC, ARM, CONF = sys.argv[2:7]
sys.argv = ['bench.py', sys.argv[1], '/dev/null', 'deployed']
import bench
base = bench.COMMON
from memory.bounded import configure
bounded = configure(bench)
for width in (2, 3, 4):
    bench.INFER[f"w{width}"] = bench.INFER["deployed"]
rows = [json.loads(l) for l in gzip.open(P, 'rt')]
rows = [r for r in rows if r[0] == SRC and r[1] == ARM]
lit = lambda s: 'root ::= "'+s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n').replace('\t', '\\t')+'"'
conf = CONF.split(',')
for rep, c in enumerate(conf+conf[::-1]):
    bench.INF = c
    bench.COMMON = base.rsplit(" ", 1)[0]+" "+c[1:] if c.startswith("w") else base
    if c == "bounded": bench.COMMON = bounded
    with bench.Server() as srv:
        tot = [0, 0.0, 0, 0.0]; t0 = time.time(); bad = 0
        for inf, arm, task, k, r, i, force, prompt, text in rows:
            o = bench.post('completion', prompt=prompt, temperature=0, seed=42, n_predict=bench.LIMIT, cache_prompt=not (k == 0 and i == 0), grammar=lit(text)); t = o['timings']
            bad += o['content'] != text
            mismatch = o["content"] != text
            for j, q in enumerate(('prompt_n', 'prompt_ms', 'predicted_n', 'predicted_ms')): tot[j] += t[q]
            with open(OUT, 'a') as f: print(json.dumps(dict(conf=c, mismatch=mismatch, rep=rep, task=task, step=k, i=i, pn=t['prompt_n'], pms=t['prompt_ms'], gn=t['predicted_n'], gms=t['predicted_ms'], dn=t.get('draft_n'), da=t.get('draft_n_accepted'))), file=f)
        hw = srv.stats(t0, time.time())
        print(f'{SRC}/{ARM} on {c:9} requests {len(rows)} prompt {tot[0]} tokens {tot[1]/1e3:.1f} s, generated {tot[2]} in {tot[3]/1e3:.1f} s, sum {(tot[1]+tot[3])/1e3:.1f} s, output differs {bad}, {hw}', flush=True)
