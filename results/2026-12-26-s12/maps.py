#!/usr/bin/env python3
"""Resident memory of llama-server by kind of mapping, once a minute until it exits.  maps.py PORT"""
import re, subprocess, sys, time
def pid(): o = subprocess.run(['pgrep', '-f', f'llama-server.*--port {sys.argv[1]}'], capture_output=True, text=True).stdout.split(); return o and o[0]
while not pid(): time.sleep(1)
p = pid(); t0 = time.time()
while True:
    try: t = open(f'/proc/{p}/smaps').read()
    except OSError: break
    k = {}; name = ''
    for l in t.splitlines():
        m = re.match(r'[0-9a-f]+-[0-9a-f]+ \S+ \S+ \S+ \d+\s*(.*)', l)
        if m: n = m[1]; name = 'heap' if n == '[heap]' else 'anonymous' if not n else 'gpu' if 'dri' in n or 'i915' in n else 'other'
        elif l.startswith('Rss:'):
            k[name] = k.get(name, 0) + int(l.split()[1])
    print(round(time.time() - t0), {a: b//1024 for a, b in sorted(k.items())}, flush=True); time.sleep(45)
