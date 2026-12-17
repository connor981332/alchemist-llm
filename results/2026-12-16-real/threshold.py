#!/usr/bin/env python3
"""Seconds to extend a cached 6000 token prompt by n tokens, for offload thresholds given as arguments (GGML_OP_OFFLOAD_MIN_BATCH)."""
import json, os, sys, time
sys.argv, a = ['bench.py', os.environ['MS28'], '/dev/null', 'ubatch'], sys.argv[1:]
import bench
ids = json.load(open(os.environ['TOKENS']))
for v in a+a[::-1]:
    bench.INFER['ubatch'][1]['GGML_OP_OFFLOAD_MIN_BATCH'] = v
    with bench.Server():
        bench.post('completion', prompt=ids[:6000], n_predict=1, temperature=0, cache_prompt=False); at = 6000; row = []
        for n in (25, 100, 200, 400, 600, 800, 1000, 1400, 2000, 3000):
            at += n; t = bench.post('completion', prompt=ids[:at], n_predict=1, temperature=0, cache_prompt=True)['timings']; row.append(f"{t['prompt_n']}:{t['prompt_ms']/1e3:.2f}")
        print(f'threshold {v:>6}', *row, flush=True)
