import json, urllib.request, time, sys, threading, re
from pathlib import Path as P
def post(path, **kw):
    req=urllib.request.Request('http://localhost:18924/'+path,json.dumps(kw).encode(),{'Content-Type':'application/json'})
    return json.load(urllib.request.urlopen(req,timeout=900))
def tokens(text):
    return post('tokenize',content=text,parse_special=True,add_special=False)['tokens']
pid=P('/tmp/p24').read_text().strip()
proc=P('/proc')/pid
gt=P('/sys/class/drm/card1/gt/gt0')
def monitor(stop,rows):
    files=[p for p in (proc/'fdinfo').glob('*') if 'drm-driver' in p.read_text()]
    while not stop.is_set():
        data=''.join(p.read_text() for p in files)
        rows.append([round(time.time(),4),*[int((gt/name).read_text()) for name in ['rps_act_freq_mhz','rps_min_freq_mhz','throttle_reason_pl1','throttle_reason_pl2','throttle_reason_thermal']],
          int(re.search(r'VmRSS:\s+(\d+)',(proc/'status').read_text())[1]),
          *[sum(map(int,re.findall(key+r':\s+(\d+)',data))) for key in ['drm-resident-local0','drm-engine-render','drm-engine-compute','drm-engine-copy']],
          *map(int,(proc/'stat').read_text().split()[13:15])])
        stop.wait(.1)
mode=sys.argv[1]
for depth in map(int,sys.argv[2:]):
    path=P(f'prompt{depth}.json')
    if not path.exists():
        template=post("apply-template",messages=[dict(role="user",content="Reference code:\nMARK\nImplement a Python LRU cache with TTL, type annotations and extensive pytest tests. Output only Python code.")],reasoning_effort="off")["prompt"]
        left,right=template.split("MARK")
        end=tokens(right)
        start=tokens(left)
        body=tokens(P('../../scripts/bench_server.py').read_text())
        path.write_text(json.dumps(start+(body*50)[:depth-len(start)-len(end)]+end))
    prompt=json.loads(path.read_text())
    ref=P(f'ref{depth}.json')
    truth=json.loads(ref.read_text()) if ref.exists() else []
    arms=['warm',mode,mode,mode]
    if mode in ("trace","routes"): arms=["warm","1","2","3","4","7","8","16"]
    if mode in ("fourthreads","nocm"): arms=["warm","3","7","8","8","7","3","3","7","8"]
    if mode in ("wide","stock","dense"): arms=["warm","7","8","16","16","8","7","7","8","16"]
    if mode=="oracle":
        arms=["warm","0","1","1:1","2","3","4","7","8","16","4:1","4:2","4:4","16","8","7","4","3","2","1","8:4","1","2","3","4","7","8","16","0"]
    if mode=="prefix":
        arms=["warm","0","1","1:1","2","3","4","7","8","16","4:1","4:2","4:4","16","8","7","4","3","2","1","7:4","7:7","1","2","3","4","7","8","16","0"]
        groups=P("/tmp/matched.log24").read_text().split("processing task, is_child")[1:]
        group=groups[4*[512,16384,32768].index(depth)+1]
        lengths=re.findall(r"^MSA (\d+ \d+ \d+) 0$",group,re.M)
        assert lengths
        P("/tmp/ms24/lengths").write_text("\n".join(lengths))
        arms.extend(["dist"]*3)
    for arm in arms:
        w,_,reject=arm.partition(':')
        P('/tmp/ms24/control').write_text(' '.join(map(str,[int(w) if w.isdigit() else (-1 if arm=="dist" else 0),int(reject or 0),*truth])))
        # Keep full blocks, with the first prompt-sampled token outside throughput.
        width=int(w) if w.isdigit() else 0
        count=103
        if mode in ('oracle','trace','routes','wide','stock','dense','fourthreads','nocm'):
            count=1+(34//(width+1))*(width+1)
        if mode=="prefix": count=1+(24//(width+1))*(width+1)
        if mode in ("matched","plain","mtp7"): count=25
        if mode in ('oracle','prefix','trace','routes','stock','wide','dense','fourthreads','nocm'):
            assert len(truth)>=count
        rows=[]
        stop=threading.Event()
        th=threading.Thread(target=monitor,args=(stop,rows),daemon=True)
        th.start()
        t=time.time()
        try:
            out=post('completion',prompt=prompt,temperature=0,seed=42,reasoning_effort='off',return_tokens=True,n_predict=32 if arm=='warm' else count,cache_prompt=True)
        finally:
            stop.set()
            th.join()
        ids=out['tokens']
        if arm=='serial' and not truth:
            truth=ids
            ref.write_text(json.dumps(ids))
        mismatch=next((i for i,(a,b) in enumerate(zip(ids,truth)) if a!=b),None)
        record=dict(mode=mode,depth=depth,arm=arm,start=t,end=time.time(),ids=ids,mismatch=mismatch,timing=out['timings'],samples=rows)
        with open('runs.jsonl','a') as f: print(json.dumps(record),file=f)
        print(depth,arm,len(ids),mismatch,len(rows),out['timings'],flush=True)
