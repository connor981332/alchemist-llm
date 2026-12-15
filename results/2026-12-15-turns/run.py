import json, urllib.request, time, sys, threading, re
from pathlib import Path as P
def post(path, **kw):
    req=urllib.request.Request('http://localhost:18924/'+path,json.dumps(kw).encode(),{'Content-Type':'application/json'})
    return json.load(urllib.request.urlopen(req,timeout=900))
def tokens(text):
    return post('tokenize',content=text,parse_special=True,add_special=False)['tokens']
pid=P('/tmp/ms25/pid').read_text().strip()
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
from fixtures import tasks, messages, context
import gzip
tmp=P('/tmp/ms25')
mode=sys.argv[1]
log=tmp/'server.log'
def request(name,depth,arm,phase,prompt,limit,ref=None):
    policy={'span':1,'hybrid':2,'forced':3,'gate':4}.get(arm,0)
    (tmp/'control').write_text(' '.join(map(str,[policy]+(ref or []))))
    payload=dict(prompt=prompt,temperature=0,seed=42,reasoning_effort='off',return_tokens=True,
                 stream=True,n_predict=limit,cache_prompt=phase!='cold')
    req=urllib.request.Request('http://localhost:18924/completion',json.dumps(payload).encode(),{'Content-Type':'application/json'})
    stop=threading.Event()
    rows=[]
    th=threading.Thread(target=monitor,args=(stop,rows),daemon=True)
    start_log=log.stat().st_size
    th.start()
    ids=[]
    content=''
    first=None
    start=time.time()
    try:
        with urllib.request.urlopen(req,timeout=1200) as resp:
            for line in resp:
                if not line.startswith(b'data: {'): continue
                out=json.loads(line[6:])
                if out.get('tokens'):
                    first=first or time.time()
                    ids.extend(out['tokens'])
                content+=out.get('content','')
        end=time.time()
    finally:
        stop.set()
        th.join()
    with log.open('rb') as f:
        f.seek(start_log)
        events=[l.decode().split() for l in f if re.fullmatch(rb'(?:PROP|ACC|DIFF|EVAL|SPAN|CONF)(?: [-.0-9]+)+\n',l)]
    record=dict(name=name,depth=depth,arm=arm,phase=phase,prompt_n=len(prompt),limit=limit,ids=ids,
                content=content,timing=out['timings'],start=start,first=first,end=end,samples=rows,events=events)
    with gzip.open('runs.jsonl.gz','at') as f: print(json.dumps(record),file=f)
    print(name,depth,arm,phase,len(ids),out['timings'],flush=True)
    assert first and ids
    return ids

def prompt_for(name,depth):
    path=P(f'{name}-{depth}.json')
    if not path.exists():
        chat=messages(name,'MARK')
        template=post('apply-template',messages=chat,reasoning_effort='off')['prompt']
        left,right=template.split('MARK')
        a,b=tokens(left),tokens(right)
        body=[]
        if depth:
            if depth not in bodies:
                bodies[depth]=tokens(''.join(list(context())[:depth//90]))
            body=bodies[depth][:depth-len(a)-len(b)]
            assert len(a+body+b)==depth
        path.write_text(json.dumps(a+body+b))
    return json.loads(path.read_text())

bodies={}
warm=prompt_for('new',0)
request('new',0,'warm','warm',warm,96)
for depth in map(int,sys.argv[2:]):
    names=list(tasks)[:12] if not depth else ['snapshot','merge','tool']
    if depth==1: depth,names=0,['merge','snapshot']
    if depth==2: mode='protocol'; depth,names=0,['replace','snapshot','replace','snapshot']
    if mode in ('lookup','map'): names=['new','rewrite','adapt','fix']
    for name in names:
        prompt=prompt_for(name,depth)
        limit=tasks[name][1]
        path=P(f'ref-{name}-{depth}.json')
        if mode=='forced':
            ref=json.loads(path.read_text())
            n=1+8*((len(ref)-1)//8)
            if n>1:
                request(name,depth,'warm','warm',prompt,16)
                got=request(name,depth,mode,'cached',prompt,n,ref[:n])
                assert got==ref[:n],(got[:4],ref[:4])
            continue
        if mode=='gate':
            request(name,depth,'gate','cold' if not depth or name=='snapshot' else 'shared',prompt,limit)
            for arm in ('trace','gate','gate','trace'):
                request(name,depth,arm,'cached',prompt,limit)
            continue
        if mode=='pair':
            request(name,depth,'warm','warm',prompt,24)
            for arm in ('trace','hybrid','hybrid','trace'):
                request(name,depth,arm,'cached',prompt,limit)
            continue
        cold=request(name,depth,mode,'cold' if not depth or name=='snapshot' else 'shared',prompt,limit)
        if mode=='serial': path.write_text(json.dumps(cold))
        if mode in ('serial','mtp','hybrid','protocol'):
            got=request(name,depth,mode,'cached',prompt,limit)
            if name=='fix':
                # Feed the same recorded answer to every arm.
                prev=json.loads(path.read_text())
                extension=tokens('<|im_end|>\n<|im_start|>user\n'+tasks['failure'][2]+'\nAdd one unittest regression test only.<|im_end|>\n<|im_start|>assistant\n')
                follow=prompt+prev+extension
                P('follow-0.json').write_text(json.dumps(follow))
                request('follow',0,mode,'incremental',follow,256)

if mode=='serial':
    # Preserve original token boundaries. ASCII code is sufficient for class labels.
    path=P('pieces.json')
    pieces=json.loads(path.read_text()) if path.exists() else {}
    for ref in P('.').glob('ref-*.json'):
        for token in json.loads(ref.read_text()):
            if str(token) not in pieces:
                pieces[str(token)]=post('detokenize',tokens=[token])['content']
    path.write_text(json.dumps(pieces))

if mode=='gate':
    path=P('pieces.json')
    pieces=json.loads(path.read_text())
    needed=set()
    for line in gzip.open('runs.jsonl.gz'):
        r=json.loads(line)
        needed.update(r['ids'])
        for e in r['events']:
            if e[0]=='PROP': needed.update(map(int,e[4:]))
    for token in sorted(needed):
        if str(token) not in pieces:
            pieces[str(token)]=post('detokenize',tokens=[token])['content']
    path.write_text(json.dumps(pieces))
if mode=='protocol':
    path=P('pieces.json')
    pieces=json.loads(path.read_text())
    for file in sorted(P('.').glob('*-0.json')):
        for token in json.loads(file.read_text()):
            if str(token) not in pieces:
                pieces[str(token)]=post('detokenize',tokens=[token])['content']
    path.write_text(json.dumps(pieces))
