#!/usr/bin/env python3
"""Compare llama-server configurations: cold prefill, decode and a small extension, forward then reversed.
serve.py OUT.jsonl name='ENV=1 ... -- args' ...      (env: BIN, TOKENS json ids, SIZES "8192 16384", GEN, SPEC=0 for no MTP)"""
import glob, json, os, re, shlex, subprocess, sys, tempfile, threading, time, urllib.request
BIN = os.environ.get('BIN', os.path.expanduser('~/Work/llama.cpp/build/bin/llama-server'))
IDS = json.load(open(os.environ.get('TOKENS', '../2026-12-15-turns/snapshot-32768.json')))
IDS = IDS if isinstance(IDS, list) else next(v for v in IDS.values() if isinstance(v, list))
SIZES = list(map(int, os.environ.get('SIZES', '4096 16384').split()))
GEN = int(os.environ.get('GEN', 128))
MODEL = sorted(glob.glob(os.path.expanduser('~/.local/share/models/qwen4*/*00001*.gguf')))[0]
BASE = '--port 18924 -c 262144 --fit on --fit-target 1024 -fa on -b 2048 -ub 1024 -t 8 -np 1 --jinja -ctk q8_0 -ctv q8_0 -lv 4'
SPEC = '' if os.environ.get('SPEC') == '0' else '--spec-type draft-mtp --spec-draft-n-max 3'
GT = next(iter(glob.glob('/sys/class/drm/card*/gt/gt0')), '')

def rd(p):
    try: return int(open(p).read())
    except (OSError, ValueError): return -1

def post(path, body):
    r = urllib.request.Request('http://localhost:18924'+path, json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=900))

def run(name, spec, out):
    env_s, _, args = spec.partition('--')
    env = dict(os.environ, **dict(x.split('=', 1) for x in shlex.split(env_s)))
    log = tempfile.NamedTemporaryFile('w+', suffix='.log', delete=False)
    cmd = [BIN, '-m', MODEL]+shlex.split(BASE)+shlex.split(SPEC)+shlex.split(args)      # later arguments override
    p = subprocess.Popen(cmd, env=env, stdout=log, stderr=log)
    stop, clocks = threading.Event(), []
    def watch():
        while not stop.wait(.25): clocks.append((rd(GT+'/rps_act_freq_mhz'), rd(GT+'/throttle_reason_status')))
    threading.Thread(target=watch, daemon=True).start()
    try:
        for _ in range(600):
            try: urllib.request.urlopen('http://localhost:18924/health', timeout=2); break
            except OSError:
                if p.poll() is not None: break
                time.sleep(.5)
        text = open(log.name, errors='replace').read()
        row = dict(name=name, args=args.strip(), env=env_s.strip(), ok=p.poll() is None,
                   compute=re.findall(r'(\w+) compute buffer size = +([\d.]+)', text), model=re.findall(r'(\w+) model buffer size = +([\d.]+)', text))
        if not row['ok']: row['tail'] = text[-600:]
        else:
            post('/completion', dict(prompt=IDS[:300], n_predict=8, cache_prompt=False, temperature=0))
            for n in SIZES:
                clocks.clear()
                a = post('/completion', dict(prompt=IDS[:n], n_predict=GEN, cache_prompt=False, temperature=0, ignore_eos=True, return_tokens=True))
                b = post('/completion', dict(prompt=IDS[:n]+a['tokens']+IDS[1000:1300], n_predict=8, cache_prompt=True, temperature=0, ignore_eos=True))
                t = a['timings']; e = b['timings']
                act = sorted(c for c, _ in clocks if c > 0)
                row[str(n)] = dict(pp_s=t['prompt_ms']/1e3, pp=t['prompt_per_second'], tg=t['predicted_per_second'], drafted=t.get('draft_n'), accepted=t.get('draft_n_accepted'),
                                   ext_n=e['prompt_n'], ext_s=e['prompt_ms']/1e3, mhz=act[len(act)//2] if act else None, throttled=sum(x > 0 for _, x in clocks), samples=len(clocks), ids=a['tokens'])
                print(f"{name:14} {n:6} pp {t['prompt_per_second']:6.1f} ({t['prompt_ms']/1e3:5.1f} s) tg {t['predicted_per_second']:5.1f} acc {t.get('draft_n_accepted')}/{t.get('draft_n')} "
                      f"ext {e['prompt_n']} in {e['prompt_ms']/1e3:.2f} s  {row[str(n)]['mhz']} MHz thr {row[str(n)]['throttled']}/{len(clocks)}", flush=True)
        print(f"{name:14} ok={row['ok']} model {row['model']} compute {row['compute']}", row.get('tail', ''), flush=True)
        json.dump(row, open(out, 'a')); open(out, 'a').write('\n')
    finally:
        stop.set(); p.terminate()
        try: p.wait(30)
        except subprocess.TimeoutExpired: p.kill(); p.wait()
        os.unlink(log.name); time.sleep(3)

cfg = [a.split('=', 1) for a in sys.argv[2:]]
for n, s in cfg: run(n, s, sys.argv[1])
if os.environ.get('REV', '1') == '1':
    for n, s in cfg[::-1]: run(n, s, sys.argv[1])
