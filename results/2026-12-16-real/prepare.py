#!/usr/bin/env python3
"""Build disposable task trees and validate them. prepare.py WORKDIR [task ...]
Every tree is the parent commit without .git. All project code runs in bwrap: no home, no network except while dependencies are installed."""
import json, os, shutil, subprocess, sys, time
from pathlib import Path
from tasks import T
W = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ["MS28"]).resolve(); REPOS, TREES, ENVS = W/'repos', W/'trees', W/'envs'

def box(tree, cmd, net=False, env=None, cargo_rw=False, timeout=900, extra=()):
    a = ['bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--clearenv', '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/lib', '/lib',
         '--symlink', 'usr/lib', '/lib64', '--symlink', 'usr/bin', '/sbin', '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp', '--bind', str(tree), '/work', '--chdir', '/work',
         '--setenv', 'PATH', '/usr/bin', '--setenv', 'HOME', '/tmp', '--setenv', 'LANG', 'C.UTF-8', '--setenv', 'PYTHONDONTWRITEBYTECODE', '1', '--setenv', 'CARGO_HOME', '/cargo',
         '--setenv', 'CARGO_TERM_COLOR', 'never', '--setenv', 'NO_COLOR', '1', '--setenv', 'CMAKE_BUILD_PARALLEL_LEVEL', '8', '--setenv', 'CARGO_BUILD_JOBS', '8', '--setenv', 'CMAKE_GENERATOR', 'Ninja']
    if net:
        a += ['--share-net']
        for p in ('/etc/resolv.conf', '/etc/ssl', '/etc/ca-certificates', '/etc/hosts', '/etc/nsswitch.conf'):
            if os.path.exists(p): a += ['--ro-bind', os.path.realpath(p), p]
    cargo = W/'cargo'; cargo.mkdir(exist_ok=True)
    a += ['--bind' if cargo_rw or net else '--ro-bind', str(cargo), '/cargo']
    if env and Path(env).exists(): a += ['--bind' if net else '--ro-bind', str(env), '/env']
    a += list(extra)+['--', '/bin/bash', '-o', 'pipefail', '-c', cmd]
    try: r = subprocess.run(a, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    except subprocess.TimeoutExpired as e: return 124, (e.stdout or b'').decode(errors='replace')+'\ntimeout'
    return r.returncode, r.stdout.decode(errors='replace')

def git(repo, *a, **k): return subprocess.run(['git', '-C', str(REPOS/repo), *a], check=True, capture_output=True, **k).stdout

DEPS = dict(
    moreit='', networkx='pytest', click='pytest', sqlfluff='pytest pytest-sugar click colorama Jinja2 pathspec platformdirs regex tblib diff-cover chardet pyyaml tqdm hypothesis')

def env_for(t):
    e = ENVS/t['repo']
    if t['lang'] != 'python' or (e/'ok').exists(): return e
    shutil.rmtree(e, ignore_errors=True); e.mkdir(parents=True)
    pk = DEPS.get(t['repo'], 'pytest')
    rc, out = box(TREES/t['name'], f'uv venv -q --allow-existing /env && {"uv pip install -q --python /env/bin/python "+pk if pk else "true"}', net=True, env=e)
    if rc: print(out[-800:])
    else: (e/'ok').write_text('')
    return e

def prepare(t):
    tree = TREES/t['name']; shutil.rmtree(tree, ignore_errors=True); tree.mkdir(parents=True)
    tar = git(t['repo'], 'archive', t['sha']+'^'); subprocess.run(['tar', 'x', '-C', str(tree)], input=tar, check=True)
    if t['lang'] == 'python' and (tree/'src').exists():
        (tree/'conftest.py').exists() or (tree/'conftest.py').write_text("import sys, os\nsys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))\n")
    e = env_for(t)
    if t['repo'] in ('click', 'sqlfluff', 'networkx'):           # metadata is read at import time
        rc, out = box(tree, 'uv pip install -q --python /env/bin/python -e . --no-deps', net=True, env=e); print(out[-500:], end='')
    if (tree/'package.json').exists() and t['lang'] in ('javascript', 'typescript'):
        nm = W/'nm'/t['repo']; nm.mkdir(parents=True, exist_ok=True)
        if not (nm/'node_modules').exists():
            for f in ('package.json', 'package-lock.json', 'pnpm-lock.yaml', 'pnpm-workspace.yaml'):
                if (tree/f).exists(): shutil.copy(tree/f, nm/f)
            npm = Path(os.environ.get('NPM_DIR') or Path(shutil.which('npm')).resolve().parent.parent)     # the npm package directory
            rc, out = box(nm, 'node /npm/bin/npm-cli.js install --ignore-scripts --no-audit --no-fund --legacy-peer-deps 2>&1 | tail -8', net=True, extra=('--ro-bind', str(npm), '/npm')); print(out[-600:])
        if (nm/'node_modules').exists(): shutil.copytree(nm/'node_modules', tree/'node_modules', symlinks=True)
    if t['repo'] == 'hono':         # the project's own config also loads runtimes that are not installed here
        (tree/'vitest.task.mjs').write_text("export default { test: { globals: true, include: ['src/**/*.test.ts'] } }\n")
    if t['lang'] == 'rust':
        rc, out = box(tree, 'cargo fetch 2>&1 | tail -3', net=True); print(out[-300:], end='')
    ov = {f: git(t['repo'], 'show', t['sha']+':'+f) for f in t['files']}
    fix = {}
    for l in git(t['repo'], 'diff', '--name-status', '--no-renames', t['sha']+'^', t['sha']).decode().splitlines():
        s, p = l.split('\t')
        if p not in ov: fix[p] = None if s == 'D' else git(t['repo'], 'show', t['sha']+':'+p)
    put = lambda m: [(tree/p).unlink() if b is None else ((tree/p).parent.mkdir(parents=True, exist_ok=True), (tree/p).write_bytes(b)) for p, b in m.items()]
    if t['prep']: 
        rc, out = box(tree, t['prep'], env=e, net='cmake' in t['prep'])     # CLI11 downloads Catch2 here
        if rc: print('prep failed', out[-1500:])
        if 'cmake' in t['prep']: rc, out = box(tree, 'cmake --build build 2>&1 | tail -3', env=e)
    before = {p: (tree/p).read_bytes() if (tree/p).exists() else None for p in {**ov, **fix}}
    t0 = time.time(); pub = box(tree, t['test'], env=e); tp = time.time()-t0
    put(ov); fail = box(tree, t['check'], env=e)
    put(fix); ok = box(tree, t['check'], env=e)
    put(before if not t['visible'] else {**before, **ov})
    for p in before:                                  # restored files are newer than the objects
        if (tree/p).exists(): os.utime(tree/p)
    if t['prep']: box(tree, t['test'], env=e)
    h = W/'hidden'/t['name']; shutil.rmtree(h, ignore_errors=True); h.mkdir(parents=True)
    for p, b in ov.items(): (h/p).parent.mkdir(parents=True, exist_ok=True); (h/p).write_bytes(b)
    good = pub[0] == 0 and fail[0] != 0 and ok[0] == 0
    n = sum(1 for p in tree.rglob('*') if p.is_file() and not {'node_modules', 'build', 'target'} & set(p.relative_to(tree).parts))
    print(f"{'OK ' if good else 'BAD'} {t['name']:16} public {pub[0]} ({tp:.1f} s) upstream tests before fix {fail[0]} after fix {ok[0]} files {n}", flush=True)
    if not good:
        for k, r in (('public', pub), ('before', fail), ('after', ok)): print('---', k, r[1][-700:])
    return dict(name=t['name'], ok=good, public_s=round(tp, 2), files=n, parent=git(t['repo'], 'rev-parse', t['sha']+'^').decode().strip(), date=git(t['repo'], 'show', '-s', '--format=%cs', t['sha']).decode().strip())

if __name__ == '__main__':
    names = sys.argv[2:] or list(T)
    f = Path('prepared.json'); done = json.loads(f.read_text()) if f.exists() else {}
    for n in names:
        try: done[n] = prepare(T[n])
        except Exception as x: print('BAD', n, repr(x)[:300])
        f.write_text(json.dumps(done, indent=1))
