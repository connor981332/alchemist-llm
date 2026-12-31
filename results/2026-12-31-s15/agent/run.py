#!/usr/bin/env python3
"""Session 6's harness with this session's Inkling servers.  run.py WORKDIR OUT layers|split TASKS guided [rep]    env: those of ../env.sh, ARM_LAYERS and ARM_SPLIT (arms in ink.py's syntax)
Replaces only the model, the server (binary, environment, arguments) and the reasoning effort. WORKDIR/code has Session 6's scripts, unchanged."""
import os, sys
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../../2026-12-16-real'); sys.path[0:0] = [R, os.path.abspath(H + '/..')]; sys.dont_write_bytecode = True
from ink import parse, COMMON as C, MODEL, CEILING
import shlex
def infer(e):
    a = parse(os.environ[e]); return a['bin'] + '/llama-server', {**a['env'], 'LD_LIBRARY_PATH': a['bin']}, shlex.join(a['args'])
s = open(R + '/bench.py').read()
def sub(a, b, n=1):
    global s
    assert s.count(a) == n, (a, s.count(a)); s = s.replace(a, b)
i = s.index('INFER = {'); j = s.index('\n}\n', i) + 3; s = s[:i] + s[j:]
i = s.index('MODEL = sorted('); s = s[:i] + s[s.index('\n', i) + 1:]
i = s.index('COMMON = f'); s = s[:i] + "COMMON = f'--host 127.0.0.1 --port {PORT}'" + s[s.index('\n', i):]
# Inkling's template has no generation prompt: the model writes the header of its message itself, which the grammar would forbid. The header of a text answer, as in the history
sub("reasoning_effort='off')['prompt']", "reasoning_effort='none')['prompt'] + '<|message_model|><|content_text|>'")
# the ceiling is hard: over it the server is stopped and the run fails
sub("            if last: self.samples.append", "            if vram//1024 > CEILING: print('OVER THE CEILING', vram//1024, flush=True); self.p.terminate(); return\n            if last: self.samples.append")
exec(compile(s, R + '/bench.py', 'exec'), {'__name__': '__main__', '__file__': R + '/bench.py', 'MODEL': MODEL, 'CEILING': CEILING, 'INFER': {k: infer('ARM_' + k.upper()) for k in ('layers', 'split')}})
