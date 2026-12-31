#!/usr/bin/env python3
"""bench.py server|llama OUT ORDERS CASES ARM...   env and arms: ink.py
server: scripts/bench_server.py for each case t1..t5[:chars[:needle]]; llama: llama-bench tg128 with the arm's placement, CASES = repetitions"""
import subprocess, sys
from ink import *
kind, out, ORDERS, cases = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4].split(','); arms = [parse(a) for a in sys.argv[5:]]; say = lambda *x: (print(*x, flush=True), print(*x, file=open(out, 'a'), flush=True))
B = os.path.dirname(os.path.abspath(__file__)) + '/../../scripts/bench_server.py'
for order in range(ORDERS):
    for arm in (arms if order % 2 == 0 else arms[::-1]):
        if kind == 'llama':
            ot = arm['args'][arm['args'].index('-ot') + 1]; r = subprocess.run([arm['bin'] + '/llama-bench', '-m', MODEL, '-ngl', '99', '-fa', '1', '-t', '8', '-ctk', 'q8_0', '-ctv', 'q8_0', '-lm', 'none', '-p', '0', '-n', '128', '-r', cases[0], '-ot', ot], env={**os.environ, 'LD_LIBRARY_PATH': arm['bin'], **arm['env']}, capture_output=True, text=True)
            say(arm['name'], order, *[l.split('|')[-2].strip() for l in r.stdout.splitlines() if 'tg128' in l] or [r.stderr[-400:]]); continue
        with server(arm, f'-{os.path.basename(out)[:-4]}-{order}') as s:
            subprocess.run([sys.executable, '-I', B, '--url', f'http://127.0.0.1:{PORT}', '--file', IN + '/t2.txt', '--effort', 'none', '--temperature', '0', '--max-tokens', '16'], capture_output=True)
            for c in cases:
                f, chars, needle = (c.split(':') + ['', ''])[:3]; r = subprocess.run([sys.executable, '-I', B, '--url', f'http://127.0.0.1:{PORT}', '--file', f'{IN}/{f}.txt', '--chars', chars or '10000000', '--effort', 'none', '--temperature', '0', '--max-tokens', '2000' if needle else '256', '--label', f"{arm['name']}-{order}-{f}", '--json'] + (['--needle'] if needle else []), capture_output=True, text=True)
                say(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-600:])
            say(arm['name'], order, f"peak {s['peak']:.0f} MiB pinned {s['pinned']:.0f}")
