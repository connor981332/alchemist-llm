#!/usr/bin/env python3
"""Reproducible inputs (stdlib only): mkinputs.py LLAMA_CPP_CHECKOUT OUTDIR
Code comes from the public upstream tag b13852 with `git show`, so no third-party text is stored here. Training and held-out prompts use different files.
Writes train.json, heldout.json (lists of {name, prompt}), and t1..t5.txt for bench_server.py (short, 3K, 10K, 55K, near-full context)."""
import json, subprocess, sys
from pathlib import Path
repo, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True); TAG = 'refs/tags/b13852'
def show(p): return subprocess.run(['git', '-C', repo, 'show', f'{TAG}:{p}'], capture_output=True, check=True).stdout.decode(errors='replace')
def ls(d): return sorted(subprocess.run(['git', '-C', repo, 'ls-tree', '-r', '--name-only', TAG, d], capture_output=True, check=True, text=True).stdout.split())
s11 = json.load(open(Path(__file__).resolve().parent/'../2026-12-25-s11/prompts.json'))
def turn(p, a, n, task):
    t = show(p).splitlines()[a:a + n]
    return f'{task}\n\nFile `{p}`, lines {a + 1}-{a + len(t)}:\n```\n' + '\n'.join(t) + '\n```'
TRAIN = [('src/llama-sampler.cpp', 200, 120, 'Find one bug risk in this code and fix it. Show the changed function.'),
         ('src/llama-grammar.cpp', 100, 120, 'Refactor the longest function here into smaller ones. Show the new code.'),
         ('common/arg.cpp', 300, 100, 'Write unit tests for the behavior of this code.'),
         ('gguf-py/gguf/gguf_reader.py', 60, 130, 'Add type checks and clear error messages to this class. Show the result as a unified diff.'),
         ('src/llama-vocab.cpp', 400, 120, 'Explain this code step by step, then make it faster.'),
         ('tools/server/server-context.cpp', 500, 100, 'A user reports that a cancelled request leaks a slot. Where could that happen here? Propose a patch.')]
HELD = [('src/llama-kv-cache.cpp', 250, 120, 'Add a function that returns the number of free cells, with a test. Show the code.'),
        ('ggml/src/ggml-alloc.c', 300, 120, 'Review this code for integer overflow and fix what you find.'),
        ('convert_hf_to_gguf.py', 40, 100, 'Rewrite this so that a missing file gives a helpful error. Show a unified diff.'),
        ('common/sampling.cpp', 150, 120, 'Split the state of this code from its logic. Show the new struct and functions.'),
        ('src/unicode.cpp', 100, 110, 'Write a fuzz test for this code in C++.'),
        ('examples/simple/simple.cpp', 20, 140, 'Turn this into a class with a generate() method that calls a callback for every token.')]
for name, spec, key in (('train', TRAIN, 'train'), ('heldout', HELD, 'heldout')):
    x = [dict(name=f'{name}-s{i}', prompt=p) for i, p in enumerate(s11[key])] + [dict(name=f'{name}-f{i}', prompt=turn(*s)) for i, s in enumerate(spec)]
    json.dump(x, open(out/f'{name}.json', 'w'), indent=1); print(name, len(x), 'prompts,', sum(len(p['prompt']) for p in x), 'chars')
corpus = ''.join(f'// {p}\n{show(p)}\n' for d in ('ggml/src/ggml-cuda', 'ggml/src/ggml-metal', 'ggml/src/ggml-opencl') for p in ls(d) if p.endswith(('.cpp', '.c', '.h', '.cu', '.cuh', '.m')))
for i, n in enumerate((450, 9000, 28000, 165000, 560000), 1): (out/f't{i}.txt').write_text(corpus[50000*(i > 1):][:n]); print(f't{i}.txt', min(n, len(corpus)), 'chars')
