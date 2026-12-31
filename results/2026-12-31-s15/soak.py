#!/usr/bin/env python3
"""Mixed load on one server (Session 12's stress.py for Inkling, without process pauses).  soak.py OUT.jsonl SECONDS ARM      env: ink.py, SEED
Rounds of: questions about a hidden code word in prompts of 200 to 60000 characters, greedy and sampled, two at a time (they queue on one slot); connections closed during the prompt and during the answer;
a sampled request twice with one seed; three branches of one cached conversation. After every round three fixed requests must repeat their first answers. Card and system memory, server log and kernel log are watched."""
import random, socket, sys
from ink import *
OUT, SECS, ARM = sys.argv[1], float(sys.argv[2]), parse(sys.argv[3]); corpus = open(IN + '/t5.txt', errors='replace').read(); rng = random.Random(int(os.environ.get('SEED', 1))); stats = {}; bad = []; lock = threading.Lock(); T0 = time.time()
W = 'amber basil cedar delta ember flint grove hazel ivory jade koala lemon maple nylon ocean pearl quartz raven sable tulip'.split()
def log(**k):
    with lock: print(json.dumps(dict(t=round(time.time() - T0, 1), **k)), file=open(OUT, 'a'), flush=True)
def count(k, ok): x = stats.setdefault(k, [0, 0]); x[0] += bool(ok); x[1] += 1
def text(r, n): i = r.randrange(len(corpus) - n - 1); return corpus[i:i + n]
def complete(msgs, temp=0., cache=True, seed=1, n=1500):
    o = http('/v1/chat/completions', dict(messages=msgs, max_tokens=n, temperature=temp, seed=seed, cache_prompt=cache, reasoning_effort='none')); c = o['choices'][0]; return c['message'].get('content') or '', c['finish_reason'], o['timings']
def ask(r, chars, temp=0.):
    c = f'{r.choice(W)}-{r.randrange(1000, 9999)}-{r.choice(W)}'; a = text(r, chars); k = r.randrange(len(a) + 1)
    m = [dict(role='user', content=f'{a[:k]}\n\nThe code word is {c}.\n\n{a[k:]}\n\nWhat is the code word in the text above? Answer with the code word only.')]; return c, m, *complete(m, temp, r.random() < .7, r.randrange(1 << 30))
def check(phase, c, got, fin, t, **k):
    ok = c in got; count(phase, ok); log(phase=phase, ok=ok, want=c, got=got[-80:], finish=fin, pn=t['prompt_n'], cn=t['cache_n'], pms=round(t['prompt_ms']), n=t['predicted_n'], gms=round(t['predicted_ms']), **k)
    if not ok: bad.append((phase, c, fin, got[-100:]))
def cancel(r, decode):
    """close the connection during the prompt, or after some tokens of the answer"""
    b = json.dumps(dict(prompt=text(r, r.choice([300, 1500, 4000]) if decode else r.choice([15000, 30000, 60000])), n_predict=600, stream=True, temperature=0, cache_prompt=r.random() < .5, ignore_eos=True)).encode()
    s = socket.create_connection(('127.0.0.1', PORT)); s.sendall(b'POST /completion HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n' % len(b) + b)
    want = r.randrange(1, 60) if decode else 0; end = time.time() + (60 if decode else r.uniform(.05, 12)); d = b''
    while time.time() < end and (not decode or d.count(b'data:') < want):
        s.settimeout(max(.01, end - time.time()))
        try: x = s.recv(4096)
        except socket.timeout: break
        if not x: break
        d += x
    s.close(); return d.count(b'data:')
FIX = [dict(prompt=corpus[5000:9000] + '\n# Explanation of the code above:\n', n_predict=96, temperature=0, cache_prompt=False, ignore_eos=True, seed=1), dict(prompt='def quicksort(xs):', n_predict=64, temperature=0, cache_prompt=False, ignore_eos=True, seed=1),
       dict(prompt=corpus[20000:21500], n_predict=64, temperature=.8, cache_prompt=False, ignore_eos=True, seed=7)]
def fixed(): return [http('/completion', q)['content'] for q in FIX]
def kernel(): return int(subprocess.run("journalctl -k -b 0 | grep -ciE 'machine check|GPU HANG|i915.*(error|reset|stopped)|oom-kill'", shell=True, capture_output=True, text=True).stdout or 0)
k0 = kernel()
with server(ARM, '-soak') as s:
    ref = fixed(); log(phase='fixed-start', repeat=fixed() == ref); m0 = (status(s['pid'], 'RssAnon'), mem(s['pid'])[0]); end = time.time() + SECS; rnd = drift = 0; up = lambda: s['p'].poll() is None
    while time.time() < end and up():
        r = random.Random(rng.random()); ths = []
        def one(q): c, m, g, f, t = ask(q, q.choice([200, 1500, 4000, 12000, 30000, 60000]), q.choice([0, .7])); check('mixed', c, g, f, t)
        for i in range(2): th = threading.Thread(target=one, args=(random.Random(r.random()),)); th.start(); ths.append(th); time.sleep(r.random())
        [th.join() for th in ths]
        got = [(d, cancel(r, d)) for d in (False, True, True, False)]; log(phase='cancel', got=got); c, m, g, f, t = ask(r, 1500); check('after-cancel', c, g, f, t)
        q = dict(prompt=text(r, 3000), n_predict=80, temperature=1.0, top_p=.95, seed=r.randrange(1 << 20), cache_prompt=False, ignore_eos=True); a, b = (http('/completion', q)['content'] for _ in range(2)); count('sample-repeats', a == b); log(phase='sample', same=a == b)
        c, m, g, f, t = ask(r, 9000); check('conversation', c, g, f, t)
        for i in range(3): g, f, t = complete(m + [dict(role='assistant', content=f'Let me look at it ({i}).'), dict(role='user', content='Repeat only the code word, please.')]); check('branch', c, g, f, t)
        rnd += 1; same = fixed() == ref; drift += not same; log(phase='fixed', same=same, anon=round(status(s['pid'], 'RssAnon')), rss=round(status(s['pid'], 'VmRSS')), vram=round(mem(s['pid'])[0]), peak=round(s['peak']), avail=round(available()), kernel=kernel() - k0)
        if rnd == 1: m1 = status(s['pid'], 'RssAnon')
    alive = up(); m2 = (status(s['pid'], 'RssAnon'), mem(s['pid'])[0]) if alive else (0, 0)
lg = open(s['log'], errors='replace').read(); err = re.findall(r'.*(?:device.?lost|DeviceLost|ENOMEM|OutOf|GGML_ASSERT|did not arrive|failed to|terminate called).*', lg)
print(f"{ARM['name']}: {rnd} rounds in {time.time() - T0:.0f} s, alive {alive}, over the ceiling {s.get('over', False)}, " + ', '.join(f'{k} {a}/{b}' for k, (a, b) in stats.items()) + f"; fixed requests changed {drift}/{rnd}; private memory {m0[0]:.0f} -> {m2[0]:.0f} MiB, card {m0[1]:.0f} -> {m2[1]:.0f} (peak {s['peak']:.0f}), least available RAM {s['avail']:.0f}; error lines {len(err)}; new kernel errors {kernel() - k0}; exit {s['p'].returncode}")
for b in bad[:10]: print('  wrong:', b)
for e in err[:5]: print('  log:', e[-200:])
for l in lg.splitlines():
    if 'hot:' in l: print('  ', l[l.index('hot:'):][:200])
