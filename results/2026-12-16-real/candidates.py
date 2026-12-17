"""List recent commits that change few source lines and also tests. candidates.py ROOT [since]"""
import re, subprocess, sys
from pathlib import Path
since = sys.argv[2] if len(sys.argv) > 2 else '2026-07-01'
test = re.compile(r'(^|/)(tests?|__tests__|spec|testing)(/|$)|(^|/)test_|_test\.|\.(test|spec)\.')
src = re.compile(r'\.(py|c|h|cc|cpp|hpp|rs|js|ts|mjs|cjs|tsx)$')
for d in sorted(Path(sys.argv[1]).iterdir()):
    log = subprocess.run(['git', '-C', d, 'log', '--no-merges', f'--since={since}', '--numstat', '--format=@%h|%cs|%s'], capture_output=True, text=True).stdout
    rows = []
    for c in log.split('@')[1:] if log else []:
        head, *files = [l for l in c.splitlines() if l]
        s = t = 0; sf = []
        for f in files:
            p = f.split('\t')
            if len(p) < 3 or p[0] == '-': continue
            n = int(p[0])+int(p[1])
            if test.search(p[2]): t += n
            elif src.search(p[2]): s += n; sf.append(p[2])
        if t >= 4 and 3 <= s <= 90 and 1 <= len(sf) <= 4 and head.count('|') >= 2: rows.append((head, s, t, sf))
    print(f'== {d.name} {len(rows)}')
    for h, s, t, sf in rows[:16]: print(f'  {h[:105]} | {s}+{t} {" ".join(sf)[:90]}')
