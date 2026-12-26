#!/usr/bin/env python3
"""Cold prompt times by size (stdlib only), one server per arm.  cold.py OUT.jsonl CORPUS SIZES REPS ORDERS NAME[,ENV=V...][,XARGS=args] ...   env: BIN, BASE, LOGDIR"""
import glob, json, os, shlex, statistics as st, subprocess, sys, time, urllib.request
OUT, corpus, sizes, REPS, ORDERS, ARMS = sys.argv[1], open(sys.argv[2], errors='replace').read(), list(map(int, sys.argv[3].split(','))), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6:]
PORT = 18098; model = sorted(glob.glob(os.path.expanduser('~/.local/share/models/qwen4*/*00001*.gguf')))[0]
def post(path, body):
    r = urllib.request.Request(f'http://localhost:{PORT}{path}', json.dumps(body).encode(), {'Content-Type': 'application/json'}); return json.load(urllib.request.urlopen(r, timeout=1500))
arms = [(a.split(',')[0], dict(e.split('=', 1) for e in a.split(',')[1:])) for a in ARMS]; T = {}
for order in range(ORDERS):
    for name, env in (arms if order % 2 == 0 else arms[::-1]):
        env = dict(env); x = shlex.split(env.pop('XARGS', '')); log = f"{os.environ.get('LOGDIR', '.')}/cold-{name}-{order}.log"
        args = [os.environ['BIN'] + '/llama-server', '-m', model, '-fa', 'on', '-t', '8', '-ctk', 'q8_0', '-ctv', 'q8_0', '-np', '1', '-lm', 'none', '--port', str(PORT), '--no-webui'] + shlex.split(os.environ['BASE']) + x
        with open(log, 'w') as f:
            p = subprocess.Popen(args, env={**os.environ, 'GGML_OP_OFFLOAD_MIN_BATCH': '288', 'LLAMA_UBATCH_MAX': '4096', 'LLAMA_ADMIT': '2', **env}, stdout=f, stderr=f)
            try:
                while True:
                    if p.poll() is not None: sys.exit(f'{name}: exited {p.returncode}, see {log}')
                    try: urllib.request.urlopen(f'http://localhost:{PORT}/health', timeout=2); break
                    except OSError: time.sleep(.2)
                tok = post('/tokenize', dict(content=corpus[:3000000]))['tokens']; pos = 0
                for s in sizes: post('/completion', dict(prompt=tok[-s:], n_predict=1, cache_prompt=False))
                for r in range(REPS):
                    for s in sizes:
                        t = post('/completion', dict(prompt=tok[pos:pos + s], n_predict=1, temperature=0, cache_prompt=False))['timings']; pos += s
                        T.setdefault((name, s), []).append(t['prompt_ms']); print(json.dumps(dict(arm=name, order=order, size=s, ms=t['prompt_ms'])), file=open(OUT, 'a'))
            finally: p.terminate(); p.wait()
print('tokens ' + ''.join(f'{n:>16}' for n, _ in arms))
for s in sizes: print(f'{s:6} ' + ''.join(f'{st.mean(T[n, s]):9.0f} ±{st.pstdev(T[n, s]):4.0f} ' for n, _ in arms))
