#!/usr/bin/env python3
"""Decode benchmark on model-written code (stdlib only): greedy answers to the prompts of prompts.json, one server per arm, arms forward then reversed.
  coding.py OUT.jsonl SET N_PREDICT ORDERS MTP NAME[,ENV=V...][,XARGS=server args] ...    env: BIN, BASE (server args), LOGDIR"""
import glob, hashlib, json, os, re, shlex, statistics as st, subprocess, sys, time, urllib.request
from pathlib import Path
OUT, SET, N, ORDERS, MTP, ARMS = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6:]
PORT = 18097; LOG = os.environ.get('LOGDIR', '.'); prompts = json.load(open(Path(__file__).parent/'prompts.json'))[SET]
model = sorted(glob.glob(os.path.expanduser('~/.local/share/models/qwen4*/*00001*.gguf')))[0]
BASE = os.environ.get('BASE', '-ngl 99 --fit off -c 32768 -b 4096 -ub 1024')
def post(path, body):
    r = urllib.request.Request(f'http://localhost:{PORT}{path}', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=600))
def fdinfo(pid):
    busy = v = 0; seen = set()
    for f in glob.glob(f'/proc/{pid}/fdinfo/*'):
        try: t = open(f).read()
        except OSError: continue
        m = re.search(r'drm-client-id:\s*(\d+)', t)
        if m and m[1] not in seen:
            seen.add(m[1]); v += sum(int(x) for x in re.findall(r'drm-resident-local0:\s*(\d+) KiB', t))
            busy += sum(int(x) for x in re.findall(r'drm-engine-(?:render|compute|copy):\s*(\d+) ns', t))
    return busy/1e6, v/1024
arms = [(a.split(',')[0], dict(e.split('=', 1) for e in a.split(',')[1:])) for a in ARMS]; rows = []
for order in range(ORDERS):
    for name, env in (arms if order % 2 == 0 else arms[::-1]):
        env = dict(env); x = shlex.split(env.pop('XARGS', '')); b = env.pop('BIN', os.environ.get('BIN'))
        args = [b + '/llama-server', '-m', model, '-fa', 'on', '-t', '8', '-ctk', 'q8_0', '-ctv', 'q8_0', '-np', '1', '-lm', 'none', '--port', str(PORT), '--no-webui', '--jinja'] + shlex.split(BASE) + x
        if MTP: args += ['--spec-type', 'draft-mtp', '--spec-draft-n-max', str(MTP)]
        log = f'{LOG}/{Path(OUT).stem}-{name}-mtp{MTP}-{order}.log'
        with open(log, 'w') as f:
            p = subprocess.Popen(args, env={**os.environ, 'GGML_OP_OFFLOAD_MIN_BATCH': '288', **env}, stdout=f, stderr=f)
            try:
                while True:
                    if p.poll() is not None: sys.exit(f'{name}: exited {p.returncode}, see {log}')
                    try: urllib.request.urlopen(f'http://localhost:{PORT}/health', timeout=2); break
                    except OSError: time.sleep(.2)
                post('/completion', dict(prompt='Hello', n_predict=32, temperature=0, ignore_eos=True))
                for i, q in enumerate(prompts):
                    b0, _ = fdinfo(p.pid)
                    r = post('/v1/chat/completions', dict(messages=[dict(role='user', content=q)], max_tokens=N, temperature=0, seed=1, ignore_eos=True, cache_prompt=False, reasoning_effort='off'))
                    b1, v = fdinfo(p.pid); t = r['timings']; m = r['choices'][0]['message']
                    rows.append(dict(arm=name, mtp=MTP, order=order, prompt=i, n=t['predicted_n'], ms=t['predicted_ms'], pn=t['prompt_n'], pms=t['prompt_ms'], dn=t.get('draft_n', 0), da=t.get('draft_n_accepted', 0),
                        busy=(b1 - b0)/(t['predicted_ms'] + t['prompt_ms']), vram=v, sha=hashlib.sha256(((m.get('content') or '') + (m.get('reasoning_content') or '')).encode()).hexdigest()[:8]))
                    print(json.dumps(rows[-1]), file=open(OUT, 'a'))
            finally:
                p.terminate(); p.wait()
        for l in open(log, errors='replace'):
            if 'hot:' in l: print(name, order, l.strip()[l.strip().index('hot:'):])
print(f"{'arm':16}{'ms/tok':>8}{'tok/s':>7}{'accept':>8}{'busy':>6}{'VRAM':>7}{'prompt ms':>10}  per order | same text as the first arm")
for name, _ in arms:
    x = [r for r in rows if r['arm'] == name]; ms = lambda y: sum(r['ms'] for r in y)/sum(r['n'] for r in y); d = sum(r['dn'] for r in x)
    same = sum(r['sha'] == next(q['sha'] for q in rows if q['arm'] == arms[0][0] and q['prompt'] == r['prompt']) for r in x)
    print(f"{name:16}{ms(x):8.2f}{1000/ms(x):7.2f}{(sum(r['da'] for r in x)/d if d else 0):8.1%}{st.mean(r['busy'] for r in x):6.2f}{max(r['vram'] for r in x):7.0f}{st.mean(r['pms'] for r in x):10.0f}  "
          + ' '.join(f"{ms([r for r in x if r['order'] == o]):.2f}" for o in range(ORDERS)) + f' | {same}/{len(x)}')
