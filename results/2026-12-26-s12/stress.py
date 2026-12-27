#!/usr/bin/env python3
"""Try to break a server arm (stdlib only).  stress.py OUT.jsonl CORPUS SECONDS PHASES ARM     PHASES: comma list of slots,cancel,sample,restore,pause,mix
Every answer is checked: each prompt hides its own code word that the answer must contain (and no other request's). Between phases a fixed greedy request
must give the same text as at the start, which shows damage that outlives a request. Memory, errors in the log and machine checks are recorded."""
import json, os, random, re, signal, socket, subprocess, sys, threading, time
from arms import *
OUT, corpus, SECS, PHASES, ARM = sys.argv[1], open(sys.argv[2], errors='replace').read(), float(sys.argv[3]), sys.argv[4].split(','), parse(sys.argv[5])
rng = random.Random(int(os.environ.get('SEED', 1))); stats = {}; bad = []; lock = threading.Lock(); words = 'amber basil cedar delta ember flint grove hazel ivory jade koala lemon maple nylon ocean pearl quartz raven sable tulip'.split()
def log(**k):
    with lock: print(json.dumps(dict(t=round(time.time() - T0, 1), **k)), file=open(OUT, 'a'), flush=True)
def code(r): return f'{r.choice(words)}-{r.randrange(1000, 9999)}-{r.choice(words)}'
def text(r, n):
    i = r.randrange(len(corpus) - n - 1); return corpus[i:i + n]
def ask(r, chars, temp=0., cache=True, pre='', maxt=48, slot=-1):
    c = code(r); a = text(r, chars); k = r.randrange(len(a) + 1)
    msg = f'{pre}{a[:k]}\n\nThe code word is {c}.\n\n{a[k:]}\n\nWhat is the code word in the text above? Answer with the code word only.'
    o = http('/v1/chat/completions', dict(messages=[dict(role='user', content=msg)], max_tokens=maxt, temperature=temp, seed=r.randrange(1 << 30), cache_prompt=cache, reasoning_effort='off', id_slot=slot))
    return c, o['choices'][0]['message'].get('content') or '', o['timings'], msg
def check(phase, c, got, **k):
    ok = c in got; stats.setdefault(phase, [0, 0]); stats[phase][0] += ok; stats[phase][1] += 1
    if not ok: bad.append((phase, c, got[:120]))
    log(phase=phase, ok=ok, want=c, got=got[:80], **k)
def cancel(r, chars, after, stream=True):
    """send a request and close the connection after some seconds, or after some streamed chunks"""
    b = json.dumps(dict(prompt=text(r, chars), n_predict=400, stream=True, temperature=0, cache_prompt=r.random() < .5, ignore_eos=True)).encode()
    s = socket.create_connection(('localhost', PORT)); s.sendall(b'POST /completion HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n' % len(b) + b); s.settimeout(after)
    n = 0; t = time.time()
    try:
        while time.time() - t < after:
            d = s.recv(4096); n += len(d)
            if not d: break
    except socket.timeout: pass
    s.close(); return n
FIX = [dict(prompt=corpus[5000:9000] + '\n# Explanation of the code above:\n', n_predict=96, temperature=0, cache_prompt=False, ignore_eos=True, seed=1), dict(prompt='def quicksort(xs):', n_predict=64, temperature=0, cache_prompt=False, ignore_eos=True, seed=1),
       dict(prompt=corpus[20000:21500], n_predict=64, temperature=.8, cache_prompt=False, ignore_eos=True, seed=7)]
def fixed(): return [http('/completion', q)['content'] for q in FIX]
T0 = time.time(); mce = lambda: int(subprocess.run("journalctl -k -b 0 | grep -c 'Machine Check'", shell=True, capture_output=True, text=True).stdout)
with server(ARM, '-stress-' + PHASES[0]) as s:
    pid = s['p'].pid; ref = fixed(); drift = 0; again = fixed(); log(phase='fixed-start', repeat=again == ref)
    if again != ref: print('the fixed requests do not repeat even at the start', flush=True)
    np = http('/props').get('total_slots', 1); m0 = (rss(pid), fdinfo(pid)); end = time.time() + SECS; rnd = 0; pid_ok = lambda: s['p'].poll() is None
    while time.time() < end and pid_ok():
        for ph in PHASES:
            if time.time() > end and rnd: break
            r = random.Random(rng.random())
            if ph == 'slots' or ph == 'mix':
                ths = []
                def one(q, i): c, g, t, _ = ask(q, q.choice([200, 1500, 4000, 12000, 30000] if ph == 'mix' else [300, 2000, 8000]), temp=q.choice([0, .7])); check(ph, c, g, pn=t['prompt_n'], pms=round(t['prompt_ms']), gms=round(t['predicted_ms']))
                for i in range(max(2, np)): th = threading.Thread(target=one, args=(random.Random(r.random()), i)); th.start(); ths.append(th); time.sleep(r.random())
                for th in ths: th.join()
            elif ph == 'cancel':
                got = [cancel(r, r.choice([300, 4000, 30000]), r.choice([.05, .3, 1, 2.5])) for _ in range(6)]; log(phase='cancel', bytes=got); c, g, t, _ = ask(r, 1500); check('after-cancel', c, g)
            elif ph == 'sample':
                q = dict(prompt=text(r, 3000), n_predict=80, temperature=1.0, top_p=.95, seed=r.randrange(1 << 20), cache_prompt=False, ignore_eos=True); a = http('/completion', q)['content']; b = http('/completion', q)['content']
                stats.setdefault('sample-repeats', [0, 0]); stats['sample-repeats'][0] += a == b; stats['sample-repeats'][1] += 1; log(phase='sample', same=a == b, text=a[:60])
            elif ph == 'restore':
                c, g, t, msg = ask(r, 9000); check('restore-first', c, g)
                for i in range(3):  # other ends of the same conversation: the server goes back to a checkpoint
                    o = http('/v1/chat/completions', dict(messages=[dict(role='user', content=msg), dict(role='assistant', content=f'Let me look at it ({i}).'), dict(role='user', content='Repeat only the code word, please.')], max_tokens=48, temperature=0, reasoning_effort='off'))
                    check('restore', c, o['choices'][0]['message'].get('content') or '', pn=o['timings']['prompt_n'])
            elif ph == 'pause':
                res = []; th = threading.Thread(target=lambda: res.append(ask(r, 12000, maxt=32))); th.start(); time.sleep(r.uniform(.3, 6)); d = float(os.environ.get('PAUSE', r.choice([.2, 1, 3])))
                os.kill(pid, signal.SIGSTOP); time.sleep(d); os.kill(pid, signal.SIGCONT); th.join(); c, g, t, _ = res[0]; check(f'pause', c, g, secs=d)
        rnd += 1; now = fixed(); drift += now != ref; log(phase='fixed', same=now == ref, rss=round(rss(pid)), vram=round(fdinfo(pid)))
        if rnd == 2: m1 = (rss(pid), fdinfo(pid))
    alive = pid_ok(); m2 = (rss(pid), fdinfo(pid)) if alive else (0, 0); peak = s['peak']
lg = open(s['log'], errors='replace').read(); err = re.findall(r'.*(?:device.?lost|DeviceLost|ENOMEM|GGML_ASSERT|did not arrive|failed to|terminate called).*', lg)
print(f"{ARM[0]} {','.join(PHASES)}: {rnd} rounds in {time.time() - T0:.0f} s, alive {alive}, " + ', '.join(f'{k} {a}/{b}' for k, (a, b) in stats.items()) + f"; fixed requests changed {drift}/{rnd}; RSS {m0[0]:.0f} -> {m2[0]:.0f} MiB, VRAM {m0[1]:.0f} -> {m2[1]:.0f} (peak {peak:.0f}); error lines {len(err)}; machine checks {mce()}; exit {s['p'].returncode}")
for b in bad[:8]: print('  wrong:', b)
for e in err[:4]: print('  log:', e[-200:])
for l in lg.splitlines():
    if 'hot:' in l or 'does not match' in l: print('  ', l[l.find(' W ') + 3:][:200])
