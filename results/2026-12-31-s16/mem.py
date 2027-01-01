#!/usr/bin/env python3
"""Predicted against observed VRAM by phase and depth.  mem.py OUT.jsonl CHARS,CHARS,... ARM...      (ARM and env: ink.py)
One server per arm. For each size: a needle prompt of that many characters of t5.txt (cold), then a short follow-up on the cached prefix. The peak of each phase is sampled every 50 ms,
and with GGML_VK_ALLOC_LOG set, the backend's own count of live device memory is read from the log (it sees peaks between samples)."""
import sys
from ink import *
OUT, sizes, arms = sys.argv[1], [int(x) for x in sys.argv[2].split(',')], [parse(a) for a in sys.argv[3:]]; txt = open(IN + '/t5.txt').read(); N = 'MARMALADE-42'
def alloc(log):
    x = re.findall(r'vkalloc \S+ MiB \S.* live (\S+) peak (\S+)', open(log, errors='replace').read()); return dict(live=float(x[-1][0]), exact=float(x[-1][1])) if x else {}
u = lambda c: dict(role='user', content=c)
for arm in arms:
    with server(arm, '-' + os.path.basename(OUT)[:-6]) as s:
        fit = [l[l.index('common_hot_fit'):].strip() for l in open(s['log'], errors='replace') if 'common_hot_fit' in l]
        for l in fit: print(arm['name'], l, flush=True)
        def rec(case, r={}):
            print(json.dumps(dict(arm=arm['name'], case=case, phase=round(s['phases'].get(s['phase'], 0)), peak=round(s['peak']), **alloc(s['log']), pinned=round(s['pinned']), rss=round(s['rss']), avail=round(s['avail']), helper=helper(), **r)), file=open(OUT, 'a'), flush=True)
            print(open(OUT).readlines()[-1].strip(), flush=True)
        s['phase'] = 'load'; rec('load')
        for c in sizes:
            t = txt[:c]; q = u('Here is a large bundle of source files.\n\n' + t[:c//2] + f'\n# NOTE: the secret deploy codename is {N}.\n' + t[c//2:] + '\n\nQuestion 1: what is the secret deploy codename mentioned in a comment? Question 2: then write a short paragraph summarizing what these files do.')
            s['phase'] = f'prompt {c}'; r = chat([q], 1, cache_prompt=True); r.pop('text'); rec(f'prompt {c}', r)
            s['phase'] = f'decode {c}'; r = chat([q], int(os.environ.get('GEN', 900)), cache_prompt=True); a = r.pop('text'); rec(f'decode {c}', dict(r, needle=N in a, answer=a[-300:]))
            s['phase'] = f'next {c}'; r = chat([q, dict(role='assistant', content='The codename is in a comment.'), u('Name one source file from the bundle and say in one sentence what it does.')], 120, cache_prompt=True); a = r.pop('text'); rec(f'next {c}', dict(r, answer=a[:300]))
            if s.get('over') or s['p'].poll() is not None: break
        print(f"{arm['name']} peak {s['peak']:.0f} of {CEILING:.0f} MiB, exit {s['p'].poll()}", flush=True)
