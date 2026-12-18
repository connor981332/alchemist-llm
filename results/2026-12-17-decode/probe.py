"""probe.py WORKDIR profile|width|deployment. TOKENS is a JSON array of token IDs."""
import collections, gzip, json, os, re, sys, time, urllib.request
from pathlib import Path
mode=sys.argv[2]
sys.argv=['bench.py',sys.argv[1],'/dev/null','deployed']
import bench
ids=json.load(open(os.environ['TOKENS']))
assert len(ids)>=32768
from memory.bounded import configure
bounded=configure(bench)
base=bench.COMMON
depths=[2048,16384,32768]
binary=os.environ.get('BIN','/tmp/ms29-instrument/build/bin/llama-server')
def timed(prompt, count):
    req=urllib.request.Request(f'http://localhost:{bench.PORT}/completion',json.dumps(dict(prompt=prompt,n_predict=count,temperature=0,ignore_eos=True,cache_prompt=False,stream=True)).encode(),{'Content-Type':'application/json'})
    start=time.monotonic()
    first=None
    with urllib.request.urlopen(req,timeout=1800) as response:
        for line in response:
            if not line.startswith(b'data: {'): continue
            data=json.loads(line[6:])
            if first is None and data.get('content'): first=time.monotonic()-start
            if data.get('stop'): return first,data['timings']
    raise RuntimeError('missing final event')
def run(conf,width,env,order,rep):
    bench.COMMON=base.rsplit(' ',1)[0]+' '+str(width) if width else base.split('--spec-type')[0]
    if conf == 'bounded': bench.COMMON=bounded
    bench.INF=conf
    if mode!='deployment':
        bench.INFER[conf]=(binary,env,'-b 2048 -ub 1024 -ngl 99 -ncmoe 32 --fit off -c 35000')
    with bench.Server() as srv:
        for n in order:
            prompt=(ids*((n+len(ids)-1)//len(ids)))[:n]
            start=time.time()
            if mode=='profile':
                bench.post('completion',prompt=prompt,n_predict=1,cache_prompt=False,temperature=0)
                log=Path(srv.log.name)
                pos=log.stat().st_size
                t=bench.post('completion',prompt=prompt,n_predict=33,cache_prompt=True,temperature=0,ignore_eos=True)['timings']
                assert t['prompt_n']<=16,t
                first=None
                with log.open('rb') as src:
                    src.seek(pos)
                    data=src.read().decode(errors='replace')
                with gzip.open(f'{conf}-{n}.gz','wt') as dst:
                    for line in data.splitlines():
                        if re.match(r'MS29 |Vulkan Timings|----|Total time:|.+: \d+ x [\d.e+]+ us',line): print(line,file=dst)
            else:
                first,t=timed(prompt,64 if n<262000 else 16)
            print(json.dumps(dict(conf=conf,rep=rep,n=n,first=first,t=t,hw=srv.stats(start,time.time()))),flush=True)
if mode=='profile':
    for width in [0,3]:
        for label,env in [('host',{'MS29_TIME':'1'}),('device',{'GGML_VK_PERF_LOGGER':'1','GGML_VK_PERF_LOGGER_FREQUENCY':'1'})]:
            run(label+str(width),width,env,depths,0)
else:
    configs=[('deployed',3),('bounded',3)] if mode=='deployment' else [('w'+str(i),i) for i in (3,1,2,4,6,0)]
    if mode=='deployment': depths.append(262080)
    for rep in range(2):
        for conf,width in configs[::1-2*rep]: run(conf,width,{},depths[::1-2*rep],rep)
