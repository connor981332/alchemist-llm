"""Shared by the Session 12 scripts (stdlib only): server arms, HTTP, VRAM. env: BIN (dir with llama-server), LOGDIR, PROFILE (train.counts)."""
import contextlib, glob, json, os, re, shlex, subprocess, sys, threading, time, urllib.request
PORT = int(os.environ.get('PORT', 18099)); BIN = os.environ.get('BIN', '.'); LOGDIR = os.environ.get('LOGDIR', '.')
HERE = os.path.dirname(os.path.abspath(__file__)); PROFILE = os.environ.get('PROFILE', HERE + '/../2026-12-25-s11/train.counts')
MODEL = sorted(glob.glob(os.path.expanduser('~/.local/share/models/qwen4*/*00001*.gguf')))[0]
COMMON = '-c 262144 -b 8192 -ub 1024 -fa on -t 8 -np 1 -ctk q8_0 -ctv q8_0 -lm none --no-webui -lv 4 --jinja --spec-type draft-mtp --spec-draft-n-max 3'
ENV = dict(GGML_OP_OFFLOAD_MIN_BATCH='288', LLAMA_UBATCH_MAX='4096', LLAMA_ADMIT='2')
BASES = {'layers': ('--fit on --fit-target 5376', dict(GGML_MOONSHOT_PLAN='4')),
         'split': ('-ngl 99 --fit off -ncmoe 40', dict(LLAMA_HOT=PROFILE, LLAMA_HOT_MIB='1150', LLAMA_HOT_BALANCE='4096'))}
def parse(s):
    """NAME[@BASE][,ENV=V...][,XARGS=args][,COMMON=args]: BASE is layers or split, the name itself by default"""
    head, *kv = s.split(','); name, _, base = head.partition('@'); a, e = BASES[base or name]; kv = dict(x.split('=', 1) for x in kv)
    x = kv.pop('XARGS', ''); c = kv.pop('COMMON', COMMON); b = kv.pop('BIN', BIN)
    return name, b, shlex.split(c + ' ' + a + ' ' + x), {k: v for k, v in {**ENV, **e, **kv}.items() if v != '-unset'}
def http(path, body=None, timeout=3600):
    r = urllib.request.Request(f'http://localhost:{PORT}{path}', None if body is None else json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=timeout))
def fdinfo(pid):
    v = 0; seen = set()
    for f in glob.glob(f'/proc/{pid}/fdinfo/*'):
        try: t = open(f).read()
        except OSError: continue
        m = re.search(r'drm-client-id:\s*(\d+)', t)
        if m and m[1] not in seen: seen.add(m[1]); v += sum(int(x) for x in re.findall(r'drm-resident-local0:\s*(\d+) KiB', t))
    return v/1024
def rss(pid): return int(re.search(r'VmRSS:\s+(\d+)', open(f'/proc/{pid}/status').read())[1])/1024
@contextlib.contextmanager
def server(arm, tag=''):
    name, b, args, env = arm; s = dict(peak=0.); log = f'{LOGDIR}/{name}{tag}.log'; s['log'] = log
    with open(log, 'w') as f: p = subprocess.Popen([b + '/llama-server', '-m', MODEL, '--port', str(PORT)] + args, env={**os.environ, **env}, stdout=f, stderr=f)
    s['p'] = p; stop = threading.Event()
    def watch():
        while not stop.wait(.5):
            try: s['peak'] = max(s['peak'], fdinfo(p.pid))
            except OSError: pass
    t = threading.Thread(target=watch, daemon=True); t.start()
    try:
        while True:
            if p.poll() is not None: raise RuntimeError(f'{name}: exited {p.returncode}, see {log}')
            try: urllib.request.urlopen(f'http://localhost:{PORT}/health', timeout=2); break
            except OSError: time.sleep(.2)
        s['loaded'] = fdinfo(p.pid)
        yield s
    finally:
        stop.set(); t.join(); p.terminate()
        try: p.wait(60)
        except subprocess.TimeoutExpired: p.kill(); p.wait(); print(f'{name}: had to be killed', flush=True)
