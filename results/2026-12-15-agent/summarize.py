import csv,json,gzip,statistics,collections
from statistics import median
requests=collections.defaultdict(list)
def write(path,rows):
    with open(path,'w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
def metrics(rs):
    samples=[s for r in rs for s in r['samples']]
    def diff(i):
        return sum(r['samples'][-1][i]-r['samples'][0][i] for r in rs if len(r['samples'])>1)
    ms=max(1,diff(0)*1000)
    def total(key): return sum(r['timing'][key] for r in rs)
    return dict(n=len(rs),pp=round(total('prompt_ms')/1000,4),decode=round(total('predicted_ms')/1000,4),
        cached=total('cache_n'),new=total('prompt_n'),generated=total('predicted_n'),
        tps=round((total('predicted_n')-len(rs))*1000/max(total('predicted_ms'),.001),2),
        rss=max(s[6] for s in samples)//1024,vram=max(s[7] for s in samples)//1024,
        mhz=median(s[1] for s in samples),floor=median(s[2] for s in samples),
        pl1=sum(s[3] for s in samples),pl2=sum(s[4] for s in samples),thermal=sum(s[5] for s in samples),samples=len(samples),
        cores=round(10*(diff(11)+diff(12))/ms,2),render=round(diff(8)/ms/1e4,1))
probes=[]
for r in map(json.loads,gzip.open('requests.gz')):
    m,*k=r['label']
    if len(k)==5:
        requests[tuple(r['label'][:-1])].append(r)
    if len(k)!=2: continue
    ev=[s.split() for s in r['events'] if s.startswith('MS26')]
    sums=collections.Counter()
    bytes_=0
    ids=set()
    unique=0
    rows=0
    for a in ev:
        if a[1]=='target':
            if rows>=r['timing']['prompt_n']: break
            rows+=int(a[2])
        sums[a[1]]+=int(a[-1])
        if a[1]=='upload':
            size=int(a[-2])
            bytes_+=size
            for i in range(int(a[3]),int(a[4])+1):
                if (a[2],i) not in ids:
                    unique+=size/(int(a[4])-int(a[3])+1)
                    ids.add((a[2],i))
    probes.append(dict(mode=m,depth=k[0],phase=k[1],**metrics([r]),gb=round(bytes_/1e9,3),uniqueGB=round(unique/1e9,3),
        **{key:round(sums[key]/1e6,5) for key in ['target','draft','save','restore','upload']}))
write('probes.csv',probes)
tasks=[]
for r in map(json.loads,open('tasks.jsonl')):
    m,name,arm,d,rep=r['key']
    rs=requests[tuple(r['key'])]
    assert len(rs)==len(r['trace'])
    trace=r['trace']
    def reject(t): return str(t['result']).startswith('rejected')
    tasks.append(dict(mode=m,name=name,arm=arm,depth=d,rep=rep,ok=int(r['success']),wall=round(r['total'],4),
        useful=next((round(t['elapsed'],4) for t in trace if not reject(t)),None),first=r['first'],passed=r['passed'],
        retry=sum(map(reject,trace)),badedit=sum(reject(t) and '"edit"' in t['raw'] for t in trace),recovery=r['recovery'],
        tools=sum(t['tool'] for t in trace),parse=sum(t['parse'] for t in trace),apply=sum(t['tool']-t.get('auto',0) for t in trace if '"edit"' in t['raw']),
        validation=r['validation']+sum(t.get('auto',0)+(t['tool'] if t['raw'].strip()=='["test"]' else 0) for t in trace),
        repeat=sum(max(0,t['common']-q['timing']['cache_n']) for t,q in zip(trace,rs)),**metrics(rs)))
write('tasks.csv',tasks)
for key in dict.fromkeys((t['mode'],t['arm'],t['depth']) for t in tasks):
    group=[t for t in tasks if (t['mode'],t['arm'],t['depth'])==key]
    print(*key,len(group),*[round(sum(t[col] for t in group),3) for col in ('ok','wall','pp','decode','generated','n','retry','repeat','tools')],max(t['vram'] for t in group),max(t['rss'] for t in group))
