#!/usr/bin/env python3
"""Output, top-1000 probability and tensor-hash parity of the planner modes, serial and MTP3 (stdlib only).
  parity10.py OUTDIR CORPUS TRACE.so     (env: BIN)      Two prompts per server, unforced greedy continuations of 64 tokens."""
import glob, hashlib, json, os, subprocess, sys, time, urllib.request
out, corpus, so = sys.argv[1], open(sys.argv[2], errors='replace').read(), sys.argv[3]; os.makedirs(out, exist_ok=True)
model = sorted(glob.glob(os.path.expanduser('~/.local/share/models/qwen4*/*00001*.gguf')))[0]
P = ['Write a Python function that finds the first duplicate in a list.\n', corpus[20000:29000] + '\nExplain the code above.\n']
def post(path, body):
    r = urllib.request.Request('http://localhost:18095'+path, json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=600))
h = lambda x: hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()[:10]
for spec in (0, 1):
    for mode in (0, 3, 4):
        args = [os.environ['BIN']+'/llama-server', '-m', model, '-ngl', '99', '-ncmoe', '26', '-fa', 'on', '-t', '8', '-c', '16384', '-b', '4096', '-ub', '1024', '-ctk', 'q8_0', '-ctv', 'q8_0', '--fit', 'off', '-lm', 'none', '--port', '18095', '--no-webui']
        if spec: args += ['--spec-type', 'draft-mtp', '--spec-draft-n-max', '3']
        env = dict(os.environ, GGML_MOONSHOT_PLAN=str(mode), GGML_OP_OFFLOAD_MIN_BATCH='288', LD_PRELOAD=so); log = f'{out}/{"mtp" if spec else "serial"}-{mode}.log'
        with open(log, 'w') as f:
            p = subprocess.Popen(args, env=env, stdout=f, stderr=f)
            try:
                for _ in range(400):
                    if p.poll() is not None: sys.exit(f'exited, see {log}')
                    try: urllib.request.urlopen('http://localhost:18095/health', timeout=2); break
                    except OSError: time.sleep(.3)
                rs = [post('/completion', dict(prompt=q, n_predict=64, temperature=0, seed=42, n_probs=1000, cache_prompt=False, return_tokens=True)) for q in P]
            finally: p.terminate(); p.wait()
        tr = [l for l in open(log, errors='replace') if 'S9_TENSOR' in l]
        print('mtp   ' if spec else 'serial', 'mode', mode, 'tokens', *(h(r['tokens']) for r in rs), 'probs', *(h(r.get('completion_probabilities')) for r in rs),
              'drafts', *(f"{r['timings'].get('draft_n_accepted')}/{r['timings'].get('draft_n')}" for r in rs), 'trace lines', len(tr), hashlib.sha256(''.join(tr).encode()).hexdigest()[:10], flush=True)
