#!/usr/bin/env python3
"""End-to-end coding tasks: agent arm x inference configuration. bench.py WORKDIR OUT INFERENCE 'task,task' 'arm,arm' [rep]
Policy of the frozen session 5 agent (JSON actions under a grammar, completion when the tests pass after an edit), with list/search/read
made usable for repositories of thousands of files. Same tools, budgets, sampling and sandbox for every arm:
  explore  listing, model directed, the model runs the tests itself          (session 5 'manual')
  guided   the same, tests run after every accepted edit                      (session 5 'fast')
  index    guided, starts from the repository index, and can look up symbols  (new)
"""
import signal
import glob, gzip, hashlib, json, os, re, shlex, shutil, subprocess, sys, threading, time, urllib.request
from pathlib import Path
os.environ['MS28'] = sys.argv[1]; W = Path(sys.argv[1])
_argv, sys.argv = sys.argv, sys.argv[:2]
from prepare import box
from tasks import T
from synth import S, write
from repoindex import Index
sys.argv = _argv
OUT, INF, PORT = sys.argv[2], sys.argv[3], 18924
ACTIONS, LIMIT, WALL, READ, HITS = 20, 4096, 600, 300, 40
MODEL = sorted(glob.glob(os.path.expanduser('~/.local/share/models/qwen4*/*00001*.gguf')))[0]
COMMON = f'--port {PORT} -c 262144 --fit on --fit-target 1024 -fa on -t 8 -np 1 --jinja -ctk q8_0 -ctv q8_0 -lv 4 --spec-type draft-mtp --spec-draft-n-max 3'
PROD = os.path.expanduser('~/.local/opt/llama.cpp/current/llama-server')
INFER = {       # binary, environment, arguments
    'deployed': (PROD, {}, '-b 2048 -ub 1024'),
    'host':     (PROD, {'GGML_OP_OFFLOAD_MIN_BATCH': '2048'}, '-b 2048 -ub 1024'),
    'ubatch':   (str(W/'ubatch/build/bin/llama-server'), {'LLAMA_UBATCH_MAX': '8192', 'GGML_OP_OFFLOAD_MIN_BATCH': '1024'}, '-b 8192 -ub 1024'),
}
GT = next(iter(glob.glob('/sys/class/drm/card*/gt/gt0')), '')

def rd(p):
    try: return int(open(p).read())
    except (OSError, ValueError): return -1

class Deadline(BaseException):
    pass

def expire(*args):
    raise Deadline

def post(path, deadline=None, **body):
    r = urllib.request.Request(f'http://localhost:{PORT}/{path}', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    if deadline is None:
        with urllib.request.urlopen(r, timeout=900) as response:
            return json.load(response)
    # Main thread only. Socket inactivity timeouts alone allow trickling replies.
    previous = signal.signal(signal.SIGALRM, expire)
    try:
        left = deadline - time.monotonic()
        if left <= 0:
            raise Deadline
        signal.setitimer(signal.ITIMER_REAL, left)
        with urllib.request.urlopen(r, timeout=900) as response:
            return json.load(response)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)

class Server:
    def __enter__(self):
        b, env, args = INFER[INF]
        self.log = open(W/f'server-{INF}.log', 'w')
        self.p = subprocess.Popen([b, '-m', MODEL, *shlex.split(COMMON), *shlex.split(args)], env={**os.environ, **env}, stdout=self.log, stderr=self.log)
        for _ in range(600):
            try: urllib.request.urlopen(f'http://localhost:{PORT}/health', timeout=2); break
            except OSError:
                if self.p.poll() is not None: raise SystemExit('server failed, see '+self.log.name)
                time.sleep(.5)
        self.samples = []; self.stop = threading.Event()
        threading.Thread(target=self.watch, daemon=True).start()
        for _ in range(2): post('completion', prompt='def add(a, b):', n_predict=32, cache_prompt=False, temperature=0)
        return self
    def watch(self):
        clk = os.sysconf('SC_CLK_TCK')
        last = None
        while not self.stop.wait(.25):
            try:
                c = list(map(int, open('/proc/stat').readline().split()[1:9])); rss = int(re.search(r'VmRSS:\s+(\d+)', open(f'/proc/{self.p.pid}/status').read())[1])
                drm = ''.join(open(f).read() for f in glob.glob(f'/proc/{self.p.pid}/fdinfo/*') if 'renderD' in os.readlink(f.replace('fdinfo', 'fd')))
            except (OSError, TypeError): continue
            vram = max(map(int, re.findall(r'drm-resident-local0:\s+(\d+)', drm)), default=0); busy = max(map(int, re.findall(r'drm-engine-(?:render|compute):\s+(\d+)', drm)), default=0)
            now = time.time(); idle = c[3]+c[4]
            if last: self.samples.append((now, rd(GT+'/rps_act_freq_mhz'), rd(GT+'/throttle_reason_status'), 1-(idle-last[1])/max(1, sum(c)-last[0]), (busy-last[2])/1e9/max(1e-3, now-last[3]), rss//1024, vram//1024))
            last = (sum(c), idle, busy, now)
    def stats(self, a, b):
        s = [x for x in self.samples if a <= x[0] <= b]
        if not s: return {}
        med = lambda i: sorted(x[i] for x in s)[len(s)//2]
        return dict(mhz=med(1), throttled=round(sum(x[2] > 0 for x in s)/len(s), 3), cpu=round(sum(x[3] for x in s)/len(s), 3), gpu=round(sum(x[4] for x in s)/len(s), 3), rss_mib=max(x[5] for x in s), vram_mib=max(x[6] for x in s))
    def __exit__(self, *a):
        self.stop.set(); self.p.terminate()
        try: self.p.wait(30)
        except subprocess.TimeoutExpired: self.p.kill(); self.p.wait()

GRAMMAR = r'''root ::= "[" (list | simple | read | search | FINDedit) "]"
list ::= "\"list\"" ("," str)?
simple ::= "\"diff\"" | "\"test\""
read ::= "\"read\"," str ("," int "," int)?
search ::= "\"search\"," str
find ::= "\"find\"," str
edit ::= "\"edit\"" ("," operation)+
operation ::= "[\"file\"," str "," str "]" | "[\"replace\"," str "," str "," str "]"
int ::= [1-9] [0-9]{0,6}
str ::= "\"" ([^"\\\x00-\x1f] | "\\" (["\\/bfnrt] | "u" [0-9a-fA-F]{4}))* "\""
'''
SKIP = {'.git', 'node_modules', 'target', 'build', '__pycache__', '.pytest_cache'}

class Sandbox:
    def __init__(self, name, src):
        self.name = name; self.root = W/'runs'/f'{INF}-{name}'; shutil.rmtree(self.root, ignore_errors=True); self.root.parent.mkdir(exist_ok=True)
        subprocess.run(['cp', '-a', str(src), str(self.root)], check=True)
        self.seen = {}        # path -> (hash of the content the model saw, complete?)
        self.start = {}; self.edited = 0; self.times = []
    def path(self, p):
        q = (self.root/p).resolve()
        if not q.is_relative_to(self.root.resolve()) or p.startswith('/'): raise ValueError('path outside the repository')
        if SKIP & set(q.relative_to(self.root.resolve()).parts): raise ValueError('not part of the source')
        return q
    def text(self, p):
        q = self.path(p)
        if not q.is_file(): raise ValueError(f'no such file: {p}')
        return q.read_bytes().decode()
    def files(self):
        for d, ds, fs in os.walk(self.root):
            ds[:] = sorted(x for x in ds if x not in SKIP)
            for f in sorted(fs): yield os.path.relpath(os.path.join(d, f), self.root)
    def list(self, d=''):
        d = d.strip('./'); fs = [f for f in self.files() if not d or f.startswith(d+'/')]
        if not fs: raise ValueError('no such directory')
        if len(fs) <= 120: return '\n'.join(fs)
        n = len(d.split('/')) if d else 0; c = {}
        for f in fs:
            parts = f.split('/')
            k = '/'.join(parts[:n+1])+('/' if len(parts) > n+1 else '')
            c[k] = c.get(k, 0)+1
        return '\n'.join(k+(f' ({v} files)' if k.endswith('/') else '') for k, v in sorted(c.items())[:200])
    def search(self, s):
        out, more = [], 0
        lit = s.encode()
        try: rx = re.compile(s) if re.search(r'[.*+?|\\^$\[(]', s) else None
        except re.error: rx = None
        for f in self.files():
            try: t = (self.root/f).read_bytes()
            except OSError: continue
            if len(t) > 3000000 or b'\0' in t[:1000] or (rx is None and lit not in t): continue
            for i, l in enumerate(t.decode(errors='replace').splitlines(), 1):
                if s in l or (rx and rx.search(l)):
                    if len(out) < HITS: out.append(f'{f}:{i}: {l.strip()[:160]}')
                    else: more += 1
        return '\n'.join(out)+(f'\n({more} more)' if more else '') if out else 'no match'
    def show(self, p, a=None, b=None):
        t = self.text(p); ls = t.splitlines(); a = a or 1; b = min(b or a+READ-1, a+READ-1, len(ls))
        h = hashlib.sha256(t.encode()).hexdigest(); whole = a == 1 and b >= len(ls)
        self.seen[p] = (h, whole or (self.seen.get(p) == (h, True)))
        return f'{p} lines {a}-{b} of {len(ls)}:\n'+'\n'.join(ls[a-1:b])
    def edit(self, ops):
        new = {}
        for op in ops:
            kind, p = op[0], op[1]
            q = self.path(p); cur = new.get(p, q.read_bytes().decode() if q.is_file() else None)
            if cur is not None and p not in new:
                if p not in self.seen: raise ValueError(f'read {p} before editing it')
                if hashlib.sha256(cur.encode()).hexdigest() != self.seen[p][0]: raise ValueError(f'{p} changed since it was read, read it again')
            if kind == 'file':
                if cur is not None and not self.seen[p][1]: raise ValueError(f'{p} exists and was not read completely, use replace')
                new[p] = op[2]
            else:
                if cur is None: raise ValueError(f'no such file: {p}')
                n = cur.count(op[2]) if op[2] else 0
                if n != 1: raise ValueError(f'the old text occurs {n} times in {p}, it must occur exactly once')
                new[p] = cur.replace(op[2], op[3])
        changed = False
        for p, s in new.items():
            q = self.path(p); old = q.read_bytes().decode() if q.is_file() else None
            if old == s: continue
            changed = True; self.start.setdefault(p, old); q.parent.mkdir(parents=True, exist_ok=True); q.write_bytes(s.encode())
            self.seen[p] = (hashlib.sha256(s.encode()).hexdigest(), p in self.seen and self.seen[p][1] or old is None)
        if not changed: raise ValueError('the edit changes nothing')
        self.edited += 1
    def diff(self):
        import difflib
        return ''.join(l for p, o in sorted(self.start.items()) for l in difflib.unified_diff((o or '').splitlines(True), self.text(p).splitlines(True), 'a/'+p, 'b/'+p, n=1))
    def run(self, cmd, env):
        t = time.time(); rc, out = box(self.root, cmd, env=env, timeout=240); self.times.append(time.time()-t)
        return rc == 0, re.sub(r'\x1b\[[0-9;]*m', '', out)[-3500:]

def steps(name):
    if name in S:
        s = S[name]; return s['lang'], s['kind'], [(x['goal'], x['test'], x['hidden'], x['test']+(' && '+x['extra_check'] if 'extra_check' in x else '')) for x in s['steps']]
    t = T[name]; h = W/'hidden'/name
    return t['lang'], t['kind'], [(t['goal'], t['test'], {str(p.relative_to(h)): p.read_bytes() for p in h.rglob('*') if p.is_file()}, t['check'])]

def system(arm):
    auto = arm != 'explore'
    return ('You change source code in a repository. Respond with ONE JSON array per turn, no markdown. Tools: ["list"] or ["list",directory], ["search",text or regular expression], '
        '["read",path] or ["read",path,first_line,last_line], '+('["find",symbol] for the definitions and users of a symbol, ' if arm == 'index' else '')+'["diff"], ["test"]. '
        'To edit send ["edit",operation,...] with one or more nested operations: ["replace",path,old,new] or ["file",path,content]. Prefer replace; the old text must occur exactly once in the file. '
        'Use file to create files. Read before editing. Preserve unrelated text exactly. '
        +('Edits automatically run the tests. ' if auto else 'After your edits run test. ')+'The runner finishes the task when the tests pass after an edit, so send all needed edits together, including for cases the tests do not cover. '
        'Example response: ["edit",["replace","src/lib.py","x = 1","x = 2"]].')

def context(box_, ix, goal):
    sel = ix.select(goal, 5000); out = []
    for p, spans, n in sel:
        ls = ix.lines(p); body = []
        for a, b in spans: body.append(f'--- {p} lines {a}-{b} of {n}\n'+'\n'.join(ls[a-1:b]))
        out.append('\n'.join(body)); t = box_.text(p)
        box_.seen[p] = (hashlib.sha256(t.encode()).hexdigest(), spans[0][0] == 1 and spans[-1][1] >= n and len(spans) == 1)
    return '\n'.join(out), [[p, s] for p, s, _ in sel]

def task(srv, name, arm, rep):
    lang, kind, st = steps(name)
    env = W/'envs'/T[name]['repo'] if name in T and lang == 'python' else None
    sb = Sandbox(name, W/'trees'/name)
    ix = None; chat = [dict(role='system', content=system(arm))]
    grammar = GRAMMAR.replace('FIND', 'find | ' if arm == 'index' else '')
    if arm != 'index': grammar = '\n'.join(l for l in grammar.splitlines() if not l.startswith('find'))
    for k, (goal, test, hidden, check) in enumerate(st):
        deadline = time.monotonic() + WALL
        t0 = time.time(); trace = []; first = passed = None; tindex = 0; picked = None; sb.times.clear(); ntest = 0; edited0 = sb.edited
        if arm == 'index':
            t = time.time()
            if ix is None: ix = Index(sb.root, W/'runs'/f'{INF}-{name}.db'); Path(W/'runs'/f'{INF}-{name}.db')
            ctx, picked = context(sb, ix, goal); cold = dict(ix.stats); tindex = time.time()-t
            user = ('Repository:\n'+'\n'.join(ix.map())+'\n\n' if k == 0 else '')+f'Source selected for the task (it may be incomplete, use the tools for the rest):\n{ctx}\n\nTask: {goal}\nEmit the JSON array now.'
        else: user = f'Task: {goal}\n'+(f'Repository:\n{sb.list()}\n' if k == 0 else '')+'Emit the JSON array now.'
        if chat[-1]['role'] == 'user': chat[-1]['content'] += '\n\n'+user
        else: chat.append(dict(role='user', content=user))
        status = 'actions'; done, reads = set(), []
        for i in range(ACTIONS):
            if time.time()-t0 > WALL: status = 'time'; break
            try:
                prompt = post('apply-template', deadline=deadline, messages=chat, reasoning_effort='off')['prompt']
            except Deadline:
                status = "time"
                break
            # a repeated action, or ten actions without an edit: only an edit is possible in the next turn
            force = bool(trace) and (' already ' in trace[-1]['out'][:60] and trace[-1]['out'].startswith('rejected') or (sb.edited == edited0 and i >= 10 and i % 2 == 0))
            g = re.sub(r'^root.*$', 'root ::= "[" edit "]"', grammar, count=1, flags=re.M) if force else grammar
            try:
                r = post('completion', deadline=deadline, prompt=prompt, temperature=0, seed=42+rep, n_predict=LIMIT, cache_prompt=not (k == 0 and i == 0), grammar=g)
            except Deadline:
                status = "time"
                break
            with gzip.open(OUT+'.prompts.gz', 'at') as f: print(json.dumps([INF, arm, name, k, rep, i, force, prompt, r['content']]), file=f)
            raw, tm = r['content'], r['timings']; t = time.time(); out = None; acc = False
            try:
                if r.get("stop_type") == "limit" or tm["predicted_n"] >= LIMIT:
                    raise ValueError("Your answer was truncated at 4096 tokens. Make smaller edits, one at a time.")
                a = json.loads(raw)
                key = json.dumps(a)
                if a[0] != 'edit' and key in done: raise ValueError('you already did exactly this and nothing changed since, the result is above. Make the edit now, or look at something else')
                if a[0] == 'read' and len(a) > 3 and any(d[:2] == a[:2] and d[2] <= a[2] and a[3] <= d[3] for d in reads): raise ValueError('these lines are already above and did not change. Make the edit now, or look at something else')
                done.add(key)
                if a[0] == 'read' and len(a) > 3: reads.append([a[0], a[1], a[2], min(a[3], a[2]+READ-1)])
                if a[0] == 'list': out = sb.list(*a[1:2])
                elif a[0] == 'search': out = sb.search(a[1])
                elif a[0] == 'read': out = sb.show(*a[1:4])
                elif a[0] == 'find':
                    f = ix.find(a[1]); out = json.dumps(f)
                    for p, _, x, y, _ in f['definitions'][:2]: out += '\n'+sb.show(p, x, min(y, x+120))
                elif a[0] == 'diff': out = sb.diff() or 'no changes'
                elif a[0] == 'edit': sb.edit(a[1:]); acc = True; done.clear(); reads.clear(); first = first or time.time()-t0; out = 'edited'
                if a[0] == 'test' or (acc and arm != 'explore'):
                    ok, text = sb.run(test, env); ntest += 1
                    out = ('edited, ' if acc else '')+('tests pass' if ok else 'tests FAIL:\n'+text)
                    if ok and sb.edited > edited0: passed = time.time()-t0
            except (ValueError, KeyError, IndexError, TypeError, AttributeError, OSError, RecursionError) as x: out = 'rejected: '+str(x)[:300]
            trace.append(dict(forced=force, raw=raw, out=str(out)[:6000], at=round(time.time()-t0, 3), tool=round(time.time()-t, 3), prompt_n=tm['prompt_n'], prompt_ms=tm['prompt_ms'], gen_n=tm['predicted_n'], gen_ms=tm['predicted_ms'], cached=tm.get('cache_n'), draft=tm.get('draft_n'), acc=tm.get('draft_n_accepted')))
            chat.append(dict(role='assistant', content=raw))
            if passed: status = 'reported'; chat.append(dict(role='user', content='Tests pass. Done.')); break
            chat.append(dict(role='user', content='Tool response: '+str(out)+'\nReturn your next JSON tool call.'))
        total = time.time()-t0
        # independent check, on a copy: upstream or hidden tests replace whatever the model did to them
        v = W/'runs'/f'{INF}-{name}-check'; shutil.rmtree(v, ignore_errors=True); subprocess.run(['cp', '-a', str(sb.root), str(v)], check=True)
        for p, b in hidden.items(): q = v/p; q.parent.mkdir(parents=True, exist_ok=True); q.write_bytes(b if isinstance(b, bytes) else b.encode())
        rc, text = box(v, check, env=env, timeout=400); shutil.rmtree(v, ignore_errors=True)
        s = lambda q: sum(x[q] or 0 for x in trace)
        row = dict(inf=INF, arm=arm, task=name, step=k, rep=rep, lang=lang, kind=kind, correct=rc == 0, reported=status == 'reported', status=status, total=round(total, 2), first=first, verified=passed, requests=len(trace),
                   prompt_tokens=s('prompt_n'), prompt_s=round(s('prompt_ms')/1e3, 2), gen_tokens=s('gen_n'), gen_s=round(s('gen_ms')/1e3, 2), tool_s=round(s('tool'), 2), test_s=round(sum(sb.times), 2), tests=ntest, index_s=round(tindex, 3),
                   rejected=sum(str(x['out']).startswith('rejected') for x in trace), hw=srv.stats(t0, t0+total), picked=picked, index=ix.stats if ix else None, diff=sb.diff()[:20000], check_tail='' if rc == 0 else text[-1200:], trace=trace)
        with open(OUT, 'a') as f: print(json.dumps(row), file=f)
        print(f"{INF:9}{arm:8}{name:17}{k} correct {row['correct']!s:5} {status:8} {total:6.1f} s  first edit {first or 0:6.1f}  req {len(trace):2}  prompt {row['prompt_tokens']:6} {row['prompt_s']:5.1f} s  gen {row['gen_tokens']:5} {row['gen_s']:5.1f} s  tools {row['tool_s']:5.1f} s  {row['hw'].get('mhz')} MHz", flush=True)
    if ix: ix.db.close(); (W/'runs'/f'{INF}-{name}.db').unlink(missing_ok=True)
    shutil.rmtree(sb.root, ignore_errors=True)

if __name__ == '__main__':
    with Server() as srv:
        for rep in map(int, (sys.argv[6] if len(sys.argv) > 6 else '0').split(',')):
            for name in sys.argv[4].split(','):
                for arm in sys.argv[5].split(','): task(srv, name, arm, rep)
