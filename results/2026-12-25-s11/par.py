#!/usr/bin/env python3
"""Parity of split-expert arms against the first arm (stdlib only): greedy tokens and top-20 log-probabilities up to the first divergence.
  par.py CORPUS N_PREDICT MTP NAME[,ENV=V...][,XARGS=args] ...   (env: BIN, BASE args)"""
import glob, json, os, shlex, subprocess, sys, time, urllib.request
corpus = open(sys.argv[1], errors='replace').read(); N = int(sys.argv[2]); mtp = int(sys.argv[3]); PORT = 18096
model = sorted(glob.glob(os.path.expanduser('~/.local/share/models/qwen4*/*00001*.gguf')))[0]
P = ['Write a Python function that finds the first duplicate in a list.\n', corpus[20000:26000] + '\nExplain the code above.\n', 'The history of the bicycle begins']
def post(path, body):
    r = urllib.request.Request(f'http://localhost:{PORT}{path}', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=300))
ref = None
for arm in sys.argv[4:]:
    name, *env = arm.split(','); env = dict(e.split('=', 1) for e in env); x = shlex.split(env.pop('XARGS', ''))
    args = [os.environ['BIN'] + '/llama-server', '-m', model, '-ngl', '99', '-fa', 'on', '-t', '8', '-c', '16384', '-b', '4096', '-ub', '1024', '-ctk', 'q8_0', '-ctv', 'q8_0',
            '-np', '1', '--fit', 'off', '-lm', 'none', '--port', str(PORT), '--no-webui'] + shlex.split(os.environ.get('BASE', '-ncmoe 40')) + x
    if mtp: args += ['--spec-type', 'draft-mtp', '--spec-draft-n-max', '3']
    log = f'{os.environ.get("OUT", ".")}/par-{name}-{mtp}.log'; t0 = time.time()
    with open(log, 'w') as f:
        p = subprocess.Popen(args, env={**os.environ, 'GGML_OP_OFFLOAD_MIN_BATCH': '288', **env}, stdout=f, stderr=f)
        try:
            while True:
                if p.poll() is not None: sys.exit(f'{name}: exited {p.returncode}, see {log}')
                try: urllib.request.urlopen(f'http://localhost:{PORT}/health', timeout=2); break
                except OSError: time.sleep(.2)
            load = time.time() - t0
            rs = [post('/completion', dict(prompt=q, n_predict=N, temperature=0, seed=42, n_probs=20, cache_prompt=False, return_tokens=True, ignore_eos=True)) for q in P]
        finally: p.terminate(); p.wait()
    ref = ref or rs; out = []
    for a, b in zip(ref, rs):
        k = next((i for i, (u, v) in enumerate(zip(a['tokens'], b['tokens'])) if u != v), len(a['tokens'])); d = []; gap = None
        for i, (u, v) in enumerate(zip(a['completion_probabilities'], b['completion_probabilities'])):
            U = {t['id']: t['logprob'] for t in u['top_logprobs']}; V = {t['id']: t['logprob'] for t in v['top_logprobs']}
            if i < k: d += [abs(U[t] - V[t]) for t in list(U)[:5] if t in V]
            elif i == k: s = sorted(U.values()); gap = s[-1] - s[-2]
        out.append(f'same {k}/{N}' + (f' (top-2 gap there {gap:.3f})' if gap is not None else '') + f' dlogp mean {sum(d)/max(1,len(d)):.4f} max {max(d, default=0):.3f}')
    h = [l.strip()[-150:] for l in open(log, errors='replace') if 'hot:' in l]
    print(f'{name:12} load {load:.0f}s ms/tok', ' '.join(f"{r['timings']['predicted_ms']/r['timings']['predicted_n']:.1f}" for r in rs), '|', ' | '.join(out), '|', *h, flush=True)
