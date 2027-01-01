#!/usr/bin/env python3
"""Session 16's agent runs: Session 6's harness, this session's tasks, Inkling arms in balanced blocks.   run.py WORKDIR OUTDIR PLAN.json [pair,pair] | run.py WORKDIR OUTDIR PLAN.json retry
env: ../env.sh's, and ARM_<NAME> for every arm of the plan (ink.py's syntax). The prompts, actions, grammar, limits and the stopping rule are those of Session 15's run.py.
New here: a fresh server for every arm of every block, memory sampled every 50 ms from launch to exit, placement ids in every record, and a log of infrastructure failures (infra.jsonl)."""
import hashlib, http.client, json, os, re, shlex, sys, threading, time, urllib.error
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../../2026-12-16-real'); sys.dont_write_bytecode = True; os.environ['PORT'] = '18924'
W, OUTD, PLAN = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), json.load(open(sys.argv[3])); MODE = sys.argv[4] if len(sys.argv) > 4 else ''; os.makedirs(OUTD, exist_ok=True); OUT = OUTD + '/runs.jsonl'
sys.path[0:0] = [H, os.path.abspath(H + '/..')]; sys.argv = [sys.argv[0], W, OUT, 'none']     # bench.py reads these
import ink; from ink import parse, CEILING
import prepare                                                    # this session's: box() and the tasks
sys.path.append(R)
ARMS = {a: parse(os.environ['ARM_' + a.upper().replace('-', '_')]) for p in PLAN['pairs'].values() for a in p}
s = open(R + '/bench.py').read()
def sub(a, b, n=1):
    global s
    assert s.count(a) == n, (a, s.count(a)); s = s.replace(a, b)
i = s.index('INFER = {'); j = s.index('\n}\n', i) + 3; s = s[:i] + s[j:]
i = s.index('MODEL = sorted('); s = s[:i] + s[s.index('\n', i) + 1:]
i = s.index('COMMON = f'); s = s[:i] + s[s.index('\n', i) + 1:]
# Inkling's template has no generation prompt: the model writes the header of its message itself, which the grammar would forbid (Session 15)
sub("reasoning_effort='off')['prompt']", "reasoning_effort='none')['prompt'] + '<|message_model|><|content_text|>'")
sub("row = dict(inf=INF,", "row = dict(**META, **srv.memory(), inf=INF,")
sub("from synth import S, write", "S = {}"); sub("from repoindex import Index", "Index = None")
G = {'__name__': 'bench', '__file__': R + '/bench.py'}; exec(compile(s, R + '/bench.py', 'exec'), G)
def now(): return time.strftime('%H:%M:%S')
def log(f, **k): print(json.dumps(k), file=open(f'{OUTD}/{f}', 'a'), flush=True)
def place_id(a):
    """what is resident: the CPU layers, or the profile or placement file with its budget"""
    e = a['env']
    if 'LLAMA_HOT' not in e: return 'cpu-layers ' + re.search(r'\((.*?)\)', a['args'][a['args'].index('-ot') + 1])[1].replace('|', ',')
    return f"hot {os.path.basename(e['LLAMA_HOT'])} {hashlib.sha256(open(e['LLAMA_HOT'], 'rb').read()).hexdigest()[:12]} MiB {e['LLAMA_HOT_MIB']}"
class Server(G['Server']):
    def __init__(self, arm, block): self.arm, self.block = arm, block
    def __enter__(self):
        self.tag = f'-b{self.block}-{int(time.time())}'; self.cm = ink.server(ARMS[self.arm], self.tag); self.m = self.cm.__enter__(); self.p = self.m['p']; self.t0 = now()
        self.samples = []; self.stop = threading.Event(); threading.Thread(target=self.watch, daemon=True).start()
        for _ in range(2): G['post']('completion', prompt='def add(a, b):', n_predict=32, cache_prompt=False, temperature=0)
        return self
    def memory(self): return dict(server_peak_mib=round(self.m['peak']), pinned_mib=round(self.m['pinned']), available_ram_mib=round(self.m['avail']))
    def __exit__(self, *x):
        self.stop.set(); m = self.m
        try: self.cm.__exit__(None, None, None)
        finally:
            t = open(m['log'], errors='replace').read()
            log('servers.jsonl', block=self.block, arm=self.arm, place=place_id(ARMS[self.arm]), start=self.t0, end=now(), loaded_mib=round(m['loaded']), peak_mib=round(m['peak']), over=m.get('over', False), pinned_mib=round(m['pinned']), rss_mib=round(m['rss']),
                available_ram_mib=round(m['avail']), samples=m['n'], longest_gap_ms=round(1e3*m['gap']), helper=ink.helper(), fit=[l[l.index('common_hot_fit:'):].strip() for l in t.splitlines() if 'common_hot_fit:' in l], hot=[l[l.index('hot: '):].strip() for l in t.splitlines() if ' hot: ' in l])
INFRA = (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError, RuntimeError, SystemExit)
def run(arm, block, order, tasks, retry=0):
    """all tasks of a block in one server. A failure of the server is not an outcome: it is logged, the next task gets a new server"""
    left = list(tasks); fails = 0
    while left and fails < 3:
        try:
            with Server(arm, block) as srv:
                while left:
                    G['INF'] = arm; G['META'] = dict(block=block, order=order, retry=retry, place=place_id(ARMS[arm]), server=srv.tag); n = left[0]; t0 = now()
                    try: G['task'](srv, n, 'guided', 0)
                    except INFRA as x:
                        log('infra.jsonl', block=block, arm=arm, task=n, retry=retry, start=t0, end=now(), error=repr(x)[:300], over=srv.m.get('over', False), exit=srv.p.poll(), peak_mib=round(srv.m['peak'])); print(f'INFRASTRUCTURE {arm} {n} {x!r}'[:200], flush=True); left.pop(0); raise
                    left.pop(0)
        except INFRA as x: fails += 1; print(f'server of {arm} block {block} ended: {x!r}'[:200], flush=True)
    for n in left: log('infra.jsonl', block=block, arm=arm, task=n, retry=retry, error='not run, three servers failed')
done = {(r['block'], r['inf'], r['task']) for r in map(json.loads, open(OUT))} if os.path.exists(OUT) else set()
pair_of = {a: p for p, v in PLAN['pairs'].items() for a in v}
if MODE == 'retry':          # the paired rule: both arms of the pair again, once, each in a fresh server
    bad = sorted({(pair_of[r['arm']], r['task']) for r in map(json.loads, open(OUTD + '/infra.jsonl')) if not r['retry']})
    for k, (p, n) in enumerate(bad):
        for o, a in enumerate(PLAN['pairs'][p][::1 if k % 2 == 0 else -1]): run(a, f'retry{k}', o, [n], 1)
else:
    want = [a for p in (MODE.split(',') if MODE else PLAN['run']) for a in PLAN['pairs'][p]]
    for b in PLAN['blocks']:
        order = [a for a in b['order'] if a in want]
        for o, a in enumerate(order):
            todo = [n for n in b['tasks'] if (b['block'], a, n) not in done]
            if not todo: continue
            print(f"== block {b['block']} {a} {now()} {len(todo)} tasks, helper {ink.helper()}, available {ink.available():.0f} MiB", flush=True); run(a, b['block'], o, todo)
print('end', now())
