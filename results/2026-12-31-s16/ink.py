"""Inkling server arms (stdlib only), from Session 14 with a hard VRAM ceiling (CEILING MiB, default 12192), 50 ms samples, phases, resident and available system memory. env: BINS (dir with bin-NAME directories), LOGDIR, IN (output of mkinputs.py), PORT.
An arm is NAME=BIN:PLACE[,ENV=V...][,XARGS=extra server args]. PLACE: N or a list like 0-6+17-23 = layers whose experts are on the CPU, or split (all of them, LLAMA_HOT decides)."""
import contextlib, glob, json, os, re, shlex, subprocess, sys, threading, time, urllib.request
PORT = int(os.environ.get('PORT', 18099)); BINS = os.environ.get('BINS', '.'); LOGDIR = os.environ.get('LOGDIR', '.'); IN = os.environ.get('IN', 'in')
CEILING = float(os.environ.get('CEILING', 12192))
MODEL = os.path.expanduser('~/.local/share/models/inkling-2-mini/Inkling-2-Mini-UD-IQ4_XS.gguf')
COMMON = '-c 196608 -b 2048 -ub 2048 -fa on -ctk q8_0 -ctv q8_0 -t 8 -np 1 -ngl 99 --fit off --no-webui --jinja -lv 4'
def layers(s): return sum((list(range(int(a.split('-')[0]), int(a.split('-')[-1]) + 1)) for a in s.split('+')), [])
def parse(s):
    name, _, rest = s.partition('='); head, *kv = rest.split(','); b, _, place = head.partition(':'); kv = dict(x.split('=', 1) for x in kv)
    ls = range(24) if place == 'split' else layers(place); ot = r'blk\.(%s)\.ffn_.*_exps\.=CPU' % '|'.join(map(str, ls))
    return dict(name=name, bin=f'{BINS}/bin-{b}', args=shlex.split(kv.pop('COMMON', COMMON)) + ['-ot', ot] + shlex.split(kv.pop('XARGS', '')), env=kv)
def http(path, body=None, timeout=3600):
    r = urllib.request.Request(f'http://127.0.0.1:{PORT}{path}', None if body is None else json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=timeout))
DRM = {}
def drm_fds(pid):
    if pid not in DRM or time.time() - DRM[pid][0] > 2:
        r = []
        for f in glob.glob(f'/proc/{pid}/fd/*'):
            try:
                if '/dev/dri/' in os.readlink(f): r.append(f.replace('/fd/', '/fdinfo/'))
            except OSError: pass
        DRM[pid] = (time.time(), r)
    return DRM[pid][1]
def status(pid, k): return int(re.search(k + r':\s+(\d+)', open(f'/proc/{pid}/status').read())[1])/1024
def available(): return int(re.search(r'MemAvailable:\s+(\d+)', open('/proc/meminfo').read())[1])/1024
def mem(pid):
    """MiB of the process on the card and in pinned system memory, busy ms of the engines"""
    v = s = b = 0; seen = set()
    for f in drm_fds(pid):
        try: t = open(f).read()
        except OSError: continue
        m = re.search(r'drm-client-id:\s*(\d+)', t)
        if m and m[1] not in seen:
            seen.add(m[1]); g = lambda k: sum(int(x) for x in re.findall(k + r':\s*(\d+)', t))
            v += g('drm-resident-local0'); s += g('drm-resident-system0'); b += g(r'drm-engine-(?:render|compute|copy)')
    return v/1024, s/1024, b/1e6
def cpu(pid): x = open(f'/proc/{pid}/stat').read().rsplit(')', 1)[1].split(); return (int(x[11]) + int(x[12]))*10.  # ms
@contextlib.contextmanager
def server(arm, tag=''):
    s = dict(peak=0., pinned=0., rss=0., avail=available(), phase='load', phases={}, n=0, gap=0.); s['log'] = log = f"{LOGDIR}/{arm['name']}{tag}.log"
    with open(log, 'w') as f: p = subprocess.Popen([arm['bin'] + '/llama-server', '-m', MODEL, '--host', '127.0.0.1', '--port', str(PORT)] + arm['args'], env={**os.environ, 'LD_LIBRARY_PATH': arm['bin'], **arm['env']}, stdout=f, stderr=f)
    s['p'] = p; s['pid'] = p.pid; stop = threading.Event()
    def watch():
        n = 0; last = time.time()
        while not stop.wait(.05):
            now = time.time(); s['gap'] = max(s['gap'], now - last); last = now; s['n'] += 1
            try:
                v, h, _ = mem(p.pid); s['peak'] = max(s['peak'], v); s['pinned'] = max(s['pinned'], h); s['phases'][s['phase']] = max(s['phases'].get(s['phase'], 0), v); n += 1
                if n % 10 == 1: s['rss'] = max(s['rss'], status(p.pid, 'VmRSS')); s['avail'] = min(s['avail'], available())
            except (OSError, TypeError): pass
            if s['peak'] > CEILING: s['over'] = True; print(f"{arm['name']}: {s['peak']:.0f} MiB is OVER THE CEILING of {CEILING:.0f}, stopped", flush=True); p.terminate(); return
    t = threading.Thread(target=watch, daemon=True); t.start()
    try:
        while True:
            if p.poll() is not None: raise RuntimeError(f"{arm['name']}: exited {p.returncode}, see {log}")
            try: urllib.request.urlopen(f'http://127.0.0.1:{PORT}/health', timeout=2); break
            except OSError: time.sleep(.2)
        s['loaded'] = mem(p.pid)[0]; s['phase'] = 'run'; yield s
    finally:
        stop.set(); t.join(); p.terminate()
        try: p.wait(120)
        except subprocess.TimeoutExpired: p.kill(); p.wait(); print(arm['name'], 'had to be killed', flush=True)
def helper():
    """the clock helper: is the unit active"""
    return subprocess.run(['systemctl', 'is-active', 'llama-gpu-awake'], capture_output=True, text=True).stdout.strip()
def chat(messages, n, **kw):
    """streaming request: time to the first content or reasoning token, the server's timings, text"""
    body = dict(messages=messages, max_tokens=n, temperature=0, seed=1, stream=True, reasoning_effort='none', timings_per_token=False, stream_options=dict(include_usage=True), **kw)
    r = urllib.request.Request(f'http://127.0.0.1:{PORT}/v1/chat/completions', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    t0 = time.time(); first = fin = None; text = ''; tm = {}
    for line in urllib.request.urlopen(r, timeout=3600):
        if not line.startswith(b'data: {'): continue
        d = json.loads(line[6:]); tm = d.get('timings') or tm
        for c in d.get('choices', []):
            fin = c.get('finish_reason') or fin
            x = (c['delta'].get('content') or '') + (c['delta'].get('reasoning_content') or '')
            if x and first is None: first = time.time() - t0
            text += x
    return dict(ttft=first, wall=time.time() - t0, text=text, **{k: tm.get(k) for k in ('prompt_n', 'prompt_ms', 'cache_n', 'predicted_n', 'predicted_ms')}, finish=fin)
