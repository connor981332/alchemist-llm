#!/usr/bin/env python3
"""Retrieval alone: does the selection for a commit message contain the lines its real fix changed? recall.py WORKDIR [per repo]
Commits used as tasks are excluded. Components and budgets are compared on the same commits."""
import json, re, shutil, subprocess, sys, tempfile, time
from collections import defaultdict
from pathlib import Path
from repoindex import Index
from tasks import T
W = Path(sys.argv[1]); per = int(sys.argv[2]) if len(sys.argv) > 2 else 8
test = re.compile(r'(^|/)(tests?|__tests__|spec|testing|benches)(/|$)|(^|/)test_|_test\.|\.(test|spec)\.')
src = re.compile(r'\.(py|c|h|cc|cpp|hpp|rs|js|ts|mjs|cjs|tsx)$')
taken = {(t['repo'], t['sha']) for t in T.values()}
repos = ['moreit', 'networkx', 'sqlfluff', 'click', 'attrs', 'yyjson', 'expat', 'cli11', 'fmt', 'yamlcpp', 'bytes', 'itertools', 'toml', 'commander', 'marked', 'hono', 'yamljs']
def git(r, *a): return subprocess.run(['git', '-C', str(W/'repos'/r), *a], capture_output=True, check=True).stdout
V = {'lexical': ('lexical',), '+callees': ('lexical', 'callees'), '+callers': ('lexical', 'callers'), '+tests': ('lexical', 'tests'), '+windows': ('lexical', 'windows'), 'all': ('lexical', 'callees', 'callers', 'tests', 'imports', 'windows')}
rows = []; cost = []
for r in repos:
    n = 0
    for l in git(r, 'log', '--no-merges', '--since=2026-06-01', '--format=%h\t%s%n').decode(errors='replace').split('\n'):
        if '\t' not in l or n >= per: continue
        sha, subj = l.split('\t', 1)
        if any(r == a and (sha.startswith(b) or b.startswith(sha)) for a, b in taken) or re.match(r'(?i)(merge|revert|bump|release|chore|docs?\b|ci\b|build\(|style)', subj): continue
        hunks = defaultdict(list); ntest = changed = 0; cur = None
        for d in git(r, 'show', '-U0', '--format=', '--no-renames', sha).decode(errors='replace').splitlines():
            if d.startswith('--- '): cur = d[6:] if d != '--- /dev/null' else None
            m = re.match(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', d)
            if m and cur and src.search(cur):
                if test.search(cur): ntest += 1; continue
                a, k = int(m[1]), int(m[2] or 1); hunks[cur].append((a, max(a, a+k-1))); changed += k+int(m[4] or 1)
        if not hunks or not ntest or len(hunks) > 4 or not 3 <= changed <= 120: continue
        msg = git(r, 'show', '-s', '--format=%s%n%b', sha).decode(errors='replace')[:1200]
        with tempfile.TemporaryDirectory(dir=W) as tmp:
            subprocess.run(['tar', 'x', '-C', tmp], input=git(r, 'archive', sha+'^'), check=True)
            ix = Index(tmp, tmp+'.db'); c = ix.refresh(); cost.append((r, c['files'], c['seconds']))
            for name, parts in V.items():
                for budget in (4000, 9000, 18000):
                    if name != 'all' and budget != 9000: continue
                    t = time.time(); sel = {p: s for p, s, _ in ix.select(msg, budget, parts=parts)}; t = time.time()-t
                    hs = [(p, h) for p in hunks for h in hunks[p]]
                    hit = sum(any(a-3 <= h[0] and h[1] <= b+3 for a, b in sel.get(p, ())) for p, h in hs)
                    rows.append(dict(repo=r, sha=sha, variant=name, budget=budget, files=sum(p in sel for p in hunks)/len(hunks), hunks=hit/len(hs), first=float(any(p in sel for p in hunks)), s=t))
            ix.db.close(); Path(tmp+'.db').unlink()
        n += 1
json.dump(rows, open('recall.json', 'w'))
def show(f, k):
    g = [x for x in rows if f(x)]; m = lambda q: sum(x[q] for x in g)/max(1, len(g))
    print(f'{k:26} n {len(g):3} files {m("files"):.2f} changed places {m("hunks"):.2f} all places {sum(x["hunks"] == 1 for x in g)/max(1, len(g)):.2f} select {m("s")*1e3:.0f} ms')
for v in V: show(lambda x: x['variant'] == v and x['budget'] == 9000, v+' 9000')
for b in (4000, 18000): show(lambda x: x['variant'] == 'all' and x['budget'] == b, f'all {b}')
for r in repos: show(lambda x: x['variant'] == 'all' and x['budget'] == 9000 and x['repo'] == r, r)
for r in repos:
    c = [x for x in cost if x[0] == r]
    if c: print(r, c[0][1], 'files, cold index', round(sum(x[2] for x in c)/len(c), 2), 's', end='; ')
print()
