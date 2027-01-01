#!/usr/bin/env python3
"""List recent commits that change one to three source files and also tests.  candidates.py REPOS [since]
Like Session 6's, for blobless clones: the file names come first, sizes only for the commits that are left."""
import re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
since = sys.argv[2] if len(sys.argv) > 2 else '2026-07-01'
test = re.compile(r'(^|/)(tests?|__tests__|specs?|testing|testdata|testsuite)(/|$)|(^|/)test[_-]|[_-]tests?\.|\.(test|spec)\.|_test\.')
src = re.compile(r'\.(py|c|h|cc|cpp|hpp|rs|js|ts|mjs|cjs|tsx|lua|rb)$'); skip = re.compile(r'(^|/)(docs?|examples?|benches|benchmarks?|fuzz|website|\.github)(/|$)')
def git(d, *a): return subprocess.run(['git', '-C', d, *a], capture_output=True, text=True, errors='replace').stdout
def repo(d):
    rows = []
    for c in git(d, 'log', '--no-merges', f'--since={since}', '--name-only', '--format=@@%h|%cs|%s').split('@@')[1:]:
        head, *fs = [l for l in c.splitlines() if l]; t = [f for f in fs if test.search(f)]; s = [f for f in fs if src.search(f) and not test.search(f) and not skip.search(f)]
        if t and 1 <= len(s) <= 3 and len(fs) <= 9 and not re.search(r'(?i)bump|release|lint|typo|refactor|clippy|format', head): rows.append((head, s, t))
    out = []
    for head, s, t in rows[:40]:
        n = {l.split('\t')[2]: l.split('\t')[:2] for l in git(d, 'show', '--numstat', '--format=', head.split('|')[0]).splitlines() if l.count('\t') == 2 and l[0] != '-'}
        k = sum(sum(map(int, n[f])) for f in s if f in n); kt = sum(sum(map(int, n[f])) for f in t if f in n)
        if 2 <= k <= 80 and kt >= 4: out.append(f'  {head[:110]} | {k}+{kt} {" ".join(s)[:80]}')
    return f'== {Path(d).name} {len(out)}\n' + '\n'.join(out[:14])
with ThreadPoolExecutor(16) as ex: print('\n'.join(ex.map(repo, [str(p) for p in sorted(Path(sys.argv[1]).iterdir())])))
