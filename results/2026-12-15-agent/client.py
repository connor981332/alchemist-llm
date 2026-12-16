import json, urllib.request, time, sys, threading, re
from pathlib import Path as P
def post(path, **kw):
    req=urllib.request.Request('http://localhost:18924/'+path,json.dumps(kw).encode(),{'Content-Type':'application/json'})
    return json.load(urllib.request.urlopen(req,timeout=900))
def tokens(text):
    return post('tokenize',content=text,parse_special=True,add_special=False)['tokens']
pid=P('/tmp/ms26/pid').read_text().strip()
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
import gzip
tmp=P('/tmp/ms26')
log=tmp/'server.log'
def render(chat):
    return tokens(post('apply-template',messages=chat,reasoning_effort='off')['prompt'])
def infer(prompt,limit,cached,label,**options):
    start_log=log.stat().st_size
    stop=threading.Event()
    rows=[]
    th=threading.Thread(target=monitor,args=(stop,rows),daemon=True)
    th.start()
    start=time.time()
    try:
        out=post('completion',prompt=prompt,temperature=0,seed=42,reasoning_effort='off',
                 return_tokens=True,n_predict=limit,cache_prompt=cached,**options)
    finally:
        end=time.time()
        stop.set()
        th.join()
    with log.open('rb') as f:
        f.seek(start_log)
        events=[s.strip() for s in f.read().decode(errors='replace').splitlines()
                if re.search(r'^MS26 |slot .* (created|restored|creating) (new )?context checkpoint',s)]
    r=dict(label=label,prompt=prompt,limit=limit,cached=cached,ids=out['tokens'],text=out['content'],
           timing=out['timings'],start=start,end=end,samples=rows,events=events)
    with gzip.open('requests.gz','at') as f: print(json.dumps(r),file=f)
    print(label,len(prompt),out['timings'],flush=True)
    return r
def warm(mode):
    infer(json.loads(P('../2026-12-15-turns/new-0.json').read_text()),96,False,[mode,'warm'])
