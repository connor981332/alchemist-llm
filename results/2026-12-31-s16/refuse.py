#!/usr/bin/env python3
"""Loads that must fail before they allocate.  refuse.py ARM...   prints the exit, the time, the peak on the card and the message"""
import sys
from ink import *
for a in map(parse, sys.argv[1:]):
    t = time.time(); pk = 0; log = f"{LOGDIR}/{a['name']}-refuse.log"
    with open(log, 'w') as f: p = subprocess.Popen([a['bin'] + '/llama-server', '-m', MODEL, '--host', '127.0.0.1', '--port', str(PORT)] + a['args'], env={**os.environ, 'LD_LIBRARY_PATH': a['bin'], 'GGML_VK_ALLOC_LOG': '1', **a['env']}, stdout=f, stderr=f)
    while p.poll() is None and time.time() - t < 60:
        try: pk = max(pk, mem(p.pid)[0])
        except OSError: pass
        if pk > CEILING: break
        time.sleep(.02)
    alive = p.poll() is None
    if alive: p.terminate(); p.wait()
    x = open(log, errors='replace').read(); big = [float(m) for m in re.findall(r'vkalloc (\d\S*) MiB DeviceLocal|vkalloc (\d\S*) MiB \{ DeviceLocal', x) for m in m if m]
    print(f"{a['name']}: {'LOADED OR RUNNING' if alive else 'refused, exit %d' % p.returncode} after {time.time() - t:.1f} s, peak {pk:.0f} MiB, largest device allocation {max(big, default=0):.1f} MiB |", *[l[l.index('E ') + 2:].strip()[:330] for l in x.splitlines() if ' E ' in l][:2])
