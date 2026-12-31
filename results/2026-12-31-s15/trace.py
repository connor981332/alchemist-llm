#!/usr/bin/env python3
"""Routing traces: trace.py SET.json OUT.ids N_PREDICT  (env of ink.py). All experts on the host, 16K context, greedy. LLAMA_HOT_TRACE_IDS writes every call."""
import json, sys
from ink import *
arm = parse(f"trace=ink:split,LLAMA_HOT=-,LLAMA_HOT_MIB=0,LLAMA_HOT_TRACE_IDS={sys.argv[2]},LLAMA_HOT_DUMP={sys.argv[2][:-4]}.counts"); arm['args'][arm['args'].index('-c') + 1] = '16384'
with server(arm, '-' + os.path.basename(sys.argv[2])) as s:
    for p in json.load(open(sys.argv[1])): chat([dict(role='user', content=p['prompt'])], int(sys.argv[3]), ignore_eos=True, cache_prompt=False)
print(sys.argv[2], 'peak', round(s['peak']), 'MiB'); [print(l.strip()[l.strip().index('hot:'):][:150]) for l in open(s['log'], errors='replace') if 'hot:' in l]
