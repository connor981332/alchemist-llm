"""Cold streaming checks for the Session 6 Qwen4 binary. See NOTES.md."""
import json, os, re, sys, threading, time, urllib.request
from pathlib import Path

work, target, order, sizes = sys.argv[1:]
sys.argv = ['bench.py', work, '/dev/null', 'ubatch']
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bench

ids = json.loads(Path(os.environ['TOKENS']).read_text())
assert len(ids) >= 32768
limit = 16288 - 4096
bench.COMMON = bench.COMMON.replace('--fit-target 1024', '--fit-target '+target)
binary, env, args = bench.INFER['ubatch']

def measure(prompt, count):
    req = urllib.request.Request(f'http://localhost:{bench.PORT}/completion', json.dumps(dict(
        prompt=prompt, n_predict=count, temperature=0, ignore_eos=True, cache_prompt=False,
        stream=True)).encode(), {'Content-Type':'application/json'})
    start = time.monotonic()
    first = None
    with urllib.request.urlopen(req, timeout=2400) as response:
        for line in response:
            if not line.startswith(b'data: {'):
                continue
            data = json.loads(line[6:])
            if 'error' in data:
                raise RuntimeError(data['error'])
            if first is None and data.get('content'):
                first = time.monotonic()-start
            if data.get('stop'):
                t = data['timings']
                assert t['predicted_n'] == count and t['prompt_n'] + t.get('cache_n',0) >= len(prompt)-1
                return first, t
    raise RuntimeError('missing final event')

def guard(srv):
    while not srv.stop.wait(.1):
        if srv.samples and srv.samples[-1][-1] > limit:
            print('VRAM budget exceeded', srv.samples[-1][-1], file=sys.stderr, flush=True)
            srv.p.terminate()
            return

for cap in order.split(','):
    bench.INF = f'mem-{target}-{cap}'
    bench.INFER[bench.INF] = binary, dict(env, LLAMA_UBATCH_MAX=cap), args
    with bench.Server() as srv:
        threading.Thread(target=guard, args=(srv,), daemon=True).start()
        log = Path(srv.log.name).read_text(errors='replace')
        fit = re.findall(r'(\d+) MiB used,\s+(\d+) MiB free', log)
        assert fit and re.search(r'n_ctx\s+= 262144', log)
        print(bench.INF,fit[-1],file=sys.stderr,flush=True)
        for n in map(int,sizes.split(',')):
            start = time.time()
            first, t = measure((ids*((n+len(ids)-1)//len(ids)))[:n], 16 if n>262000 else 64)
            hw = srv.stats(start,time.time())
            assert first and 0 < hw['vram_mib'] <= limit
            print(json.dumps(dict(target=int(target),cap=int(cap),n=n,estimated=int(fit[-1][0]),
                                  first=first,t=t,hw=hw)),flush=True)
