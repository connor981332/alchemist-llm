#!/usr/bin/env python3
"""Session 6 harness with this session's servers.  run.py WORKDIR OUT layers|split TASKS ARM [rep]    env: BIN"""
import os, sys
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); R = os.path.join(H, '..', '2026-12-16-real'); sys.path[0:0] = [os.path.abspath(R)]
sys.dont_write_bytecode = True
E0 = dict(GGML_OP_OFFLOAD_MIN_BATCH='288', LLAMA_UBATCH_MAX='4096', LLAMA_ADMIT='2'); B = os.environ['BIN'] + '/llama-server'
P = os.path.abspath(H + '/../2026-12-25-s11/train.counts')
INFER = {'layers': (B, {**E0, 'GGML_MOONSHOT_PLAN': '4'}, '-b 8192 -ub 1024 --fit on --fit-target 5376'),
         'split':  (B, {**E0, 'LLAMA_HOT': P, 'LLAMA_HOT_MIB': 'auto', 'LLAMA_HOT_BALANCE': '4096'}, '-b 8192 -ub 1024 -ngl 99 --fit off -ncmoe 40')}
s = open(R + '/bench.py').read(); i = s.index('INFER = {'); j = s.index('\n}\n', i) + 3
s = s[:i] + s[j:]
assert s.count('--fit on --fit-target 1024 ') == 1
s = s.replace('--fit on --fit-target 1024 ', '-lm none ')
exec(compile(s, R + '/bench.py', 'exec'), {'__name__': '__main__', '__file__': os.path.abspath(R + '/bench.py'), 'INFER': INFER})
