#!/usr/bin/env python3
"""Server A/B harness (stdlib only). One llama-server per arm, arms run forward then reversed, never at the same time.

  srv.py OUT.jsonl --arm NAME[,ENV=V,...] ... [--ncmoe N | --fit T] [--ctx C] [--depths 512,8192] [--n 128] [--reps 3]
         [--mtp N] [--orders 2] [--extra "ARGS"]

For each depth: one cold request (prompt speed), then --reps requests with the prompt cached (decode speed).
GPU busy time and VRAM come from the i915 fdinfo of the server process. Greedy, ignore_eos, so every arm does the same
number of tokens; the text hash shows whether outputs are identical."""
import argparse, glob, hashlib, json, os, re, shlex, statistics, subprocess, sys, time, urllib.request
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument('out'); ap.add_argument('--arm', action='append', required=True)
ap.add_argument('--model', default='qwen4'); ap.add_argument('--bin', default=os.environ.get('BIN'))
ap.add_argument('--ncmoe', type=int); ap.add_argument('--fit', type=int); ap.add_argument('--ctx', type=int, default=16384)
ap.add_argument('--depths', default='512'); ap.add_argument('--n', type=int, default=128); ap.add_argument('--reps', type=int, default=3)
ap.add_argument('--mtp', type=int, default=0); ap.add_argument('--orders', type=int, default=2); ap.add_argument('--extra', default='')
ap.add_argument('--probs', type=int, default=0); ap.add_argument('--port', type=int, default=18093); ap.add_argument('--corpus', required=True)
a = ap.parse_args()
host = 'localhost'
model = str(next((Path.home()/'.local/share/models').glob(a.model + '*/*00001*.gguf'), None) or
            next((Path.home()/'.local/share/models').glob(a.model + '*/*IQ3_XXS.gguf')))

def fdinfo(pid):
    busy, vram, seen = 0, 0, set()
    for f in glob.glob(f'/proc/{pid}/fdinfo/*'):
        try: t = open(f).read()
        except OSError: continue
        m = re.search(r'drm-client-id:\s*(\d+)', t)
        if not m or m[1] in seen: continue
        seen.add(m[1])
        busy += sum(int(x) for x in re.findall(r'drm-engine-(?:render|compute|copy):\s*(\d+) ns', t))
        vram += sum(int(x) for x in re.findall(r'drm-resident-local0:\s*(\d+) KiB', t))
    return busy, vram/1024

def post(path, body, timeout=1800):
    r = urllib.request.Request(f'http://{host}:{a.port}{path}', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    with urllib.request.urlopen(r, timeout=timeout) as f: return json.load(f)

corpus = open(a.corpus, errors='replace').read()
arms = []
for s in a.arm:
    name, *env = s.split(',')
    arms.append((name, dict(e.split('=', 1) for e in env)))
out = open(a.out, 'a')
for order in range(a.orders):
    for name, env in (arms if order % 2 == 0 else arms[::-1]):
        e = dict(os.environ, **env); b = e.pop('BIN_OVERRIDE', a.bin); xargs = shlex.split(e.pop('XARGS', ''))
        args = [b + '/llama-server', '-m', model, *([] if a.fit else ['-ngl', '99']), '-fa', 'on', '-t', '8', '-c', str(a.ctx), '-ctk', 'q8_0', '-ctv', 'q8_0',
                '-np', '1', '--host', host, '--port', str(a.port), '--no-webui']
        args += ['--fit', 'on', '--fit-target', str(a.fit)] if a.fit else ['--fit', 'off'] + (['-ncmoe', str(a.ncmoe)] if a.ncmoe and '-ncmoe' not in xargs else [])
        if a.mtp: args += ['--spec-type', 'draft-mtp', '--spec-draft-n-max', str(a.mtp)]
        args += shlex.split(a.extra) + xargs
        logp = f'{a.out}.{order}.{name}.log'
        with open(logp, 'w') as log:
            p = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, env=e)
            try:
                for _ in range(600):
                    if p.poll() is not None: sys.exit(f'{name}: server exited {p.returncode}, see {logp}')
                    try:
                        urllib.request.urlopen(f'http://{host}:{a.port}/health', timeout=1); break
                    except Exception: time.sleep(.2)
                tok = post('/tokenize', {'content': corpus})['tokens']
                post('/completion', {'prompt': tok[:64], 'n_predict': 48, 'temperature': 0, 'ignore_eos': True, 'cache_prompt': False})
                for d in map(int, a.depths.split(',')):
                    for rep in range(-1, a.reps):
                        body = {'prompt': tok[:d], 'n_predict': 8 if rep < 0 else a.n, 'temperature': 0, 'seed': 1, 'ignore_eos': True, 'cache_prompt': rep >= 0}
                        if a.probs: body['n_probs'] = a.probs
                        b0, _ = fdinfo(p.pid); r = post('/completion', body); b1, vram = fdinfo(p.pid)
                        t = r['timings']; wall = t['prompt_ms'] + t['predicted_ms']
                        rec = dict(arm=name, order=order, depth=d, rep=rep, pp=t['prompt_per_second'], pn=t['prompt_n'], tg=t['predicted_per_second'],
                                   n=t['predicted_n'], ms_tok=t['predicted_ms']/max(1, t['predicted_n']), draft=t.get('draft_n'), acc=t.get('draft_n_accepted'),
                                   busy=(b1 - b0)/1e6/wall, vram=vram, sha=hashlib.sha256(r['content'].encode()).hexdigest()[:10])
                        if a.probs: rec['psha'] = hashlib.sha256(json.dumps(r.get('completion_probabilities')).encode()).hexdigest()[:10]
                        out.write(json.dumps(rec) + '\n'); out.flush()
            finally:
                p.terminate()
                try: p.wait(60)
                except subprocess.TimeoutExpired: p.kill(); p.wait()
        prof = [l.split('moonshot prof: ')[1].strip() for l in open(logp, errors='replace') if 'moonshot prof:' in l]
        for l in prof: print(name, order, l)

rows = [json.loads(l) for l in open(a.out)]
print(f"{'arm':14}{'depth':>7}{'pp t/s':>9}{'ms/tok':>9}{'sd':>6}{'tok/s':>7}{'busy':>6}{'VRAM':>7}  per-order ms/tok | hashes")
for d in sorted({r['depth'] for r in rows}):
    for name, _ in arms:
        x = [r for r in rows if r['arm'] == name and r['depth'] == d]; w = [r for r in x if r['rep'] >= 0]; c = [r for r in x if r['rep'] < 0]
        if not w: continue
        ms = [r['ms_tok'] for r in w]
        per = [statistics.mean(r['ms_tok'] for r in w if r['order'] == o) for o in sorted({r['order'] for r in w})]
        print(f"{name:14}{d:7}{statistics.mean(r['pp'] for r in c):9.1f}{statistics.mean(ms):9.3f}{statistics.pstdev(ms):6.2f}{1000/statistics.mean(ms):7.2f}"
              f"{statistics.mean(r['busy'] for r in w):6.2f}{max(r['vram'] for r in x):7.0f}  {' '.join('%.2f' % p for p in per)} | {' '.join(sorted({r['sha'] + ('/' + r['psha'] if 'psha' in r else '') for r in w}))}")
