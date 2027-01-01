#!/usr/bin/env python3
"""Build disposable task trees and validate them. prepare.py WORKDIR [task ...]   Needs WORKDIR/repos (clones). Sandbox: Session 6's box(), all project code runs without home and, except for installing packages, without network.
A task is valid when the example command and the hidden command fail on the parent commit, the hidden part fails there without our example too, and all of them pass with the upstream fix."""
import concurrent.futures as cf, json, os, shutil, subprocess, sys, time
from pathlib import Path
H = Path(__file__).resolve().parent; W = Path(sys.argv[1]).resolve(); os.environ['MS28'] = str(W)
from tasks import T, SMOKE
_a, sys.argv = sys.argv, [sys.argv[0], str(W)]
import importlib.util
sp = importlib.util.spec_from_file_location('prep6', H/'../../2026-12-16-real/prepare.py'); m = importlib.util.module_from_spec(sp); keep = sys.modules.pop('tasks')
sys.path.insert(0, str(H/'../../2026-12-16-real')); sp.loader.exec_module(m); sys.path.pop(0); sys.modules['tasks'] = keep; sys.argv = _a
box = m.box; REPOS, TREES = W/'repos', W/'trees'
def git(r, *a): return subprocess.run(['git', '-C', str(REPOS/r), *a], check=True, capture_output=True).stdout
NPM = Path(os.environ.get('NPM_DIR') or Path(shutil.which('npm')).resolve().parent.parent/'lib/node_modules/npm')
PASS = {'py': 'def test_nothing():\n    pass\n', 'rs': '#[test]\nfn nothing() {}\n', 'c': 'int main(void) { return 0; }\n', 'cpp': 'int main() { return 0; }\n', 'janet': '(print "nothing")\n', 'txt': '', 'js': '', 'mjs': '', 'ts': "import { test } from 'vitest';\ntest('nothing', () => {});\n"}
def put(tree, d):
    for p, b in d.items():
        f = tree/p
        if b is None: f.unlink(missing_ok=True)
        else: f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b if isinstance(b, bytes) else b.encode())
        if f.exists(): os.utime(f)
def prepare(n):
    t = T[n]; r = t['repo']; tree = TREES/n; shutil.rmtree(tree, ignore_errors=True); tree.mkdir(parents=True); out = dict(name=n); log = []
    def run(c, **k):
        x = box(tree, c, env=env, timeout=600, **k); log.append(f'$ {c[:150]}\n-> {x[0]}\n{x[1][-2500:]}'); return x
    subprocess.run(['tar', 'x', '-C', str(tree)], input=git(r, 'archive', t['sha']+'^'), check=True)
    env = W/'envs'/r
    if t['lang'] == 'python' and not (env/'ok').exists():
        shutil.rmtree(env, ignore_errors=True); env.mkdir(parents=True)
        x = run('uv venv -q --allow-existing /env && uv pip install -q --python /env/bin/python '+t['deps'], net=True)
        if x[0] == 0: (env/'ok').write_text('')
    if t['lang'] in ('javascript', 'typescript'):
        nm = W/'nm'/r
        if not (nm/'node_modules').exists():
            nm.mkdir(parents=True, exist_ok=True); pj = {}
            for f in ('package.json', 'library/package.json'):
                if (tree/f).exists(): d = json.loads((tree/f).read_text()); pj.update(d.get('devDependencies', {})); pj.update(d.get('dependencies', {}))
            want = {x.split('@')[0] if not x.startswith('@') else x: None for x in t['deps'].split()}; want = {k: pj.get(k, '*') for k in want}
            (nm/'package.json').write_text(json.dumps(dict(name='deps', private=True, dependencies=want)))
            x = box(nm, 'node /npm/bin/npm-cli.js install --ignore-scripts --no-audit --no-fund --legacy-peer-deps 2>&1 | tail -8', net=True, extra=('--ro-bind', str(NPM), '/npm')); log.append(x[1][-800:])
        if (nm/'node_modules').exists(): shutil.copytree(nm/'node_modules', tree/'node_modules', symlinks=True)
        if 'vitest' in t['deps']: (tree/'vitest.task.mjs').write_text('export default { server: { host: "127.0.0.1" }, test: { watch: false, api: { host: "127.0.0.1" } } }\n'); (tree/'library').exists() and (tree/'library/vitest.task.mjs').write_text('export default { server: { host: "127.0.0.1" }, test: { watch: false, api: { host: "127.0.0.1" } } }\n')
    if t['lang'] == 'rust': run('cargo fetch 2>&1 | tail -3', net=True)
    ov = {f: git(r, 'show', t['sha']+':'+f) for f in t['files']}; fix = {}
    tests = ('test/', 'tests/', 'src/tests/')
    for l in git(r, 'diff', '--name-status', '--no-renames', t['sha']+'^', t['sha']).decode().splitlines():
        s, p = l.split('\t')
        if p not in ov: fix[p] = None if s == 'D' else git(r, 'show', t['sha']+':'+p)
    hid = {**ov, **t['hid'], **t['ex']}; put(tree, t['ex'])
    if t['prep']: run(t['prep'])
    before = {p: (tree/p).read_bytes() if (tree/p).exists() else None for p in {**hid, **fix}}
    t0 = time.time(); vis0 = run(t['test']); out['visible_s'] = round(time.time()-t0, 1)
    put(tree, hid); hid0 = run(t['check'])
    triv = {p: PASS[p.rsplit('.', 1)[1]] if p.endswith(tuple(PASS)) else b for p, b in t['ex'].items()}; put(tree, triv); only0 = run(t['check']); put(tree, t['ex'])      # without our example: the hidden part must fail by itself
    put(tree, {p: b for p, b in fix.items()}); hid1 = run(t['check'])
    put(tree, triv); only1 = run(t['check']); put(tree, t['ex'])
    put(tree, {p: before[p] for p in hid}); vis1 = run(t['test'])          # the fix against the visible suite as the model sees it
    put(tree, before); run(t['test'])
    h = W/'hidden'/n; shutil.rmtree(h, ignore_errors=True); h.mkdir(parents=True); put(h, hid)
    good = vis0[0] != 0 and hid0[0] != 0 and only0[0] != 0 and only1[0] == 0 and hid1[0] == 0 and vis1[0] == 0
    out.update(ok=good, visible_before=vis0[0], hidden_before=hid0[0], hidden_alone_before=only0[0], hidden_alone_after=only1[0], hidden_after=hid1[0], visible_after=vis1[0], files=sum(len(f) for d, ds, f in os.walk(tree) if not ds.__setitem__(slice(None), [x for x in ds if x not in ('node_modules', 'build', 'target')])),
               parent=git(r, 'rev-parse', t['sha']+'^').decode().strip(), date=git(r, 'show', '-s', '--format=%cs', t['sha']).decode().strip())
    (W/'prep').mkdir(exist_ok=True); (W/'prep'/(n+'.log')).write_text('\n'.join(log)); return out
if __name__ == '__main__':
    names = sys.argv[2:] or list(T); f = W/'prepared.json'; done = json.loads(f.read_text()) if f.exists() else {}
    def one(n):
        try: return prepare(n)
        except Exception as x: return dict(name=n, ok=False, error=repr(x)[:400])
    # tasks of one repository after each other, they share an environment
    by = {}
    for n in names: by.setdefault(T[n]['repo'], []).append(n)
    with cf.ThreadPoolExecutor(int(os.environ.get('JOBS', 5))) as ex:
        for c in cf.as_completed([ex.submit(lambda ns: [one(n) for n in ns], ns) for ns in by.values()]):
            for r in c.result():
                done[r['name']] = r; f.write_text(json.dumps(done, indent=1)); print('OK ' if r.get('ok') else 'BAD', r['name'], {k: v for k, v in r.items() if k not in ('name', 'ok', 'parent', 'date')}, flush=True)
