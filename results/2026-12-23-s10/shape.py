#!/usr/bin/env python3
"""Replay the shape of recorded coding turns (stdlib only): the new-prompt and generated token counts and the context growth of
../2026-12-16-real/replay.jsonl.gz, with text from a corpus. The output is forced with a grammar, so every arm does the same work.
The recorded prompts themselves are not available, so this says nothing about task success.

  shape.py OUT.jsonl CORPUS N_REQUESTS ORDERS NAME[,ENV=V...][,XARGS=server args] ...     (env: BIN)"""
import glob, gzip, json, os, re, shlex, subprocess, sys, time, urllib.request
from pathlib import Path
OUT, CORPUS, NREQ, ORDERS, ARMS = sys.argv[1], open(sys.argv[2], errors='replace').read(), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5:]
BIN = os.environ['BIN']; PORT = 18094
MODEL = sorted(glob.glob(os.path.expanduser('~/.local/share/models/qwen4*/*00001*.gguf')))[0]
BASE = '-c 262144 --fit on --fit-target 5376 -fa on -b 8192 -ub 1024 -t 8 -np 1 -ctk q8_0 -ctv q8_0 --spec-type draft-mtp --spec-draft-n-max 3 --no-webui -lv 4'
rows = [json.loads(l) for l in gzip.open(Path(__file__).parent/'../2026-12-16-real/replay.jsonl.gz', 'rt')]
rows = [r for r in rows if r['conf'] == 'deployed' and r['rep'] == 0]
# whole steps, spread over the recording, until NREQ requests
steps = {}
for r in rows: steps.setdefault((r['task'], r['step']), []).append(r)
keys = list(steps); pick = []; n = 0
for k in keys[::3] + keys[1::3] + keys[2::3]:
    if n >= NREQ: break
    pick.append(k); n += len(steps[k])
def post(path, body):
    r = urllib.request.Request(f'http://localhost:{PORT}{path}', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=900))
def vram(pid):
    v, seen = 0, set()
    for f in glob.glob(f'/proc/{pid}/fdinfo/*'):
        try: t = open(f).read()
        except OSError: continue
        m = re.search(r'drm-client-id:\s*(\d+)', t)
        if m and m[1] not in seen: seen.add(m[1]); v += sum(int(x) for x in re.findall(r'drm-resident-local0:\s*(\d+) KiB', t))
    return v/1024
lit = lambda s: 'root ::= "' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n').replace('\t', '\\t').replace('\r', '\\r') + '"'
arms = []
for s in ARMS:
    name, *env = s.split(','); arms.append((name, dict(e.split('=', 1) for e in env)))
for order in range(ORDERS):
    for name, env in (arms if order % 2 == 0 else arms[::-1]):
        e = {**os.environ, 'GGML_OP_OFFLOAD_MIN_BATCH': '1024', 'LLAMA_UBATCH_MAX': '4096', **env}; x = shlex.split(e.pop('XARGS', ''))
        with open(f'{OUT}.{order}.{name}.log', 'w') as log:
            p = subprocess.Popen([BIN + '/llama-server', '-m', MODEL, '--port', str(PORT)] + shlex.split(BASE) + x, env=e, stdout=log, stderr=log)
            try:
                for _ in range(600):
                    if p.poll() is not None: sys.exit(f'{name}: server exited {p.returncode}')
                    try: urllib.request.urlopen(f'http://localhost:{PORT}/health', timeout=2); break
                    except OSError: time.sleep(.5)
                toks = post('/tokenize', dict(content=CORPUS))['tokens']
                post('/completion', dict(prompt=toks[:300], n_predict=8, temperature=0, cache_prompt=False))
                pos = 1000; bad = 0; tot = [0, 0., 0, 0.]; peak = 0; wall = 0.
                for k in pick:
                    ctx = []
                    for i, r in enumerate(steps[k]):
                        ctx = ctx + toks[pos:pos+r['pn']]; pos += r['pn']
                        want = post('/detokenize', dict(tokens=toks[pos:pos+r['gn']]))['content']; pos += r['gn']
                        want = want.encode('ascii', 'ignore').decode()
                        t0 = time.time()
                        o = post('/completion', dict(prompt=ctx, n_predict=4*r['gn']+64, temperature=0, seed=42, cache_prompt=i > 0, grammar=lit(want), return_tokens=True))
                        wall += time.time() - t0; bad += o['content'] != want; ctx = ctx + o['tokens']; t = o['timings']; peak = max(peak, vram(p.pid))
                        for j, q in enumerate(('prompt_n', 'prompt_ms', 'predicted_n', 'predicted_ms')): tot[j] += t[q]
                        with open(OUT, 'a') as f: print(json.dumps(dict(arm=name, order=order, task=k[0], step=k[1], i=i, pn=t['prompt_n'], pms=t['prompt_ms'], gn=t['predicted_n'], gms=t['predicted_ms'], dn=t.get('draft_n'), da=t.get('draft_n_accepted'), vram=vram(p.pid))), file=f)
                print(f'{name:14} order {order}: {n} requests, prompt {tot[0]} in {tot[1]/1e3:6.1f} s, generated {tot[2]} in {tot[3]/1e3:6.1f} s, sum {(tot[1]+tot[3])/1e3:6.1f} s, wall {wall:6.1f} s, differs {bad}, peak {peak:.0f} MiB', flush=True)
            finally:
                p.terminate()
                try: p.wait(30)
                except subprocess.TimeoutExpired: p.kill(); p.wait()
