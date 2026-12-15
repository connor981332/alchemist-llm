import json,csv,gzip,statistics,re
from collections import Counter,defaultdict
from pathlib import Path
from oracle import score
med=statistics.median
def save(name,rows):
    if not rows: return
    with open(name+'.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

quality=dict(line.split() for line in Path('quality.txt').read_text().splitlines())
pieces=json.loads(Path('pieces.json').read_text())
runs=[]
blocks=[]
stats=defaultdict(lambda:[0,0])
budgets=[]
by=defaultdict(list)
curve={(int(r['depth']),int(r['arm'])):float(r['wall_block_ms'])
       for r in csv.DictReader(open('../2026-12-15-perfect/summary.csv'))
       if r['mode']=='prefix' and r['arm'] in ('1','2','3','4','7')}
def token_class(i):
    t=pieces.get(str(i))
    if t is None: return 'unknown'
    if not t.strip(): return 'space'
    if t.strip().isidentifier(): return 'word'
    if not re.search(r'\w',t): return 'punct'
    return 'mixed'
for line in gzip.open('runs.jsonl.gz'):
    r=json.loads(line)
    arm,name,d,phase,ids,t,s=[r[k] for k in 'arm name depth phase ids timing samples'.split()]
    if arm=='warm': continue
    ref=Path(f'ref-{name}-{d}.json')
    truth=json.loads(ref.read_text()) if ref.exists() else []
    diff=None if not truth else next((i for i,(x,y) in enumerate(zip(truth,ids)) if x!=y),min(len(ids),len(truth)) if len(ids)!=len(truth) and arm!='forced' else -1)
    wall=1000*(r['end']-r['start'])
    pp=t['prompt_ms']
    gen=t['predicted_ms']
    n=t['predicted_n']-1
    duration=s[-1][0]-s[0][0] if len(s)>1 else 0
    cpu=(sum(s[-1][-2:])-sum(s[0][-2:]))*10 if s else 0
    gpu=(s[-1][8]-s[0][8])/1e6 if s else 0
    def col(i): return [a[i] for a in s] or [0]
    disagree=[int(e[1]) for e in r['events'] if e[0]=='DIFF']
    runs.append(dict(start=r['start'],name=name,depth=d,arm=arm,phase=phase,prompt=r['prompt_n'],
        new=t['prompt_n'],cached=t.get('cache_n'),pp_ms=pp,pp_rate=t['prompt_per_second'],
        ttft=round(1000*(r['first']-r['start']),2),gen_ms=gen,commits=n,tps=round(n*1000/gen,3),
        ids=len(ids),wall=round(wall,2),other=round(wall-gen-pp,2),diff=diff,
        passed=quality.get(str(r['start']),''),forced_errors=len(disagree),first_error=min(disagree,default=-1),
        cpu_ms=cpu,gpu_ms=round(gpu,2),cores=round(cpu/(1000*duration),2) if duration else '',
        render_pct=round(gpu/(10*duration),2) if duration else '',MHz=med(col(1)),floor=med(col(2)),
        PL1=sum(col(3)),PL2=sum(col(4)),thermal=sum(col(5)),samples=len(s),
        RSS=round(max(col(6))/1024),VRAM=round(max(col(7))/1024),draft=t.get('draft_n'),accepted=t.get('draft_n_accepted'),
        free_pp=round(wall/(wall-pp),3),free_gen=round(wall/(wall-gen),3),free_other=round(wall/(pp+gen),3)))
    split='held' if d or name in ('merge','snapshot','replace') else 'original'
    by[split,arm,phase,d].append(runs[-1])
    if arm=='mtp':
        for w in (1,2,3,4,7):
            v=curve[d or 512,w]
            for speed in (1,1.5,2):
                for scope in ('decode','turn'):
                    available=gen/speed if scope=='decode' else wall/speed-(wall-gen)
                    ms=available/n
                    budgets.append(dict(name=name,depth=d,phase=phase,width=w,scope=scope,speed=speed,
                        ms_commit=round(ms,3),verify=round(v,2),min_mean_accept=round(v/ms-1,3) if ms>0 else 'impossible',
                        perfect_spare=round((w+1)*ms-v,2),min_verify_tps=round(1000/ms,2) if ms>0 else 'impossible'))
    if not r['events']: continue
    ctx=json.loads(Path(f'{name}-{d}.json').read_text())
    matches=list(score(ctx,ids)) if arm in ('trace','hybrid','gate') else []
    accepts={int(e[1]):int(e[3]) for e in r['events'] if e[0]=='ACC'}
    conf=[]
    span=[]
    for ev,*args in r['events']:
        if ev=='CONF': conf.append(float(args[2]))
        if ev=='SPAN': span=list(map(int,args))
        if ev!='PROP': continue
        i,copy,us,*draft=map(int,args)
        k=accepts.get(i,0)
        hit=matches[i][2] if matches and i<len(matches) else None
        blocks.append(dict(start=r['start'],name=name,depth=d,arm=arm,pos=i,copy=copy,us=us,width=len(draft),
            accepted=k,committed=k+1,lookup=hit,suffix=span[1] if span else None,
            update_us=span[4] if span else None,lookup_us=span[5] if span else None))
        for j,x in enumerate(draft[:k+1]):
            for key in [('position',j+1),('class',token_class(x)),('case',name),
                        ('confidence',int(10*conf[j]) if j<len(conf) else -1)]:
                stats[split,arm,copy,*key][int(j<k)]+=1
        span=[]
        conf=[]
save('requests',runs)
save('blocks',blocks)
save('budgets',budgets)
save('acceptance',[dict(split=g,arm=a,copy=c,feature=f,value=v,reject=x,accept=y) for (g,a,c,f,v),(x,y) in stats.items()])
for key,rs in by.items():
    def total(k): return sum(r[k] for r in rs)
    print(*key,len(rs),sum(int(r['passed'] or 0) for r in rs),*[round(total(k)/1000,2) for k in ('wall','pp_ms','gen_ms','other')],total('commits'),round(1000*total('commits')/total('gen_ms'),2))
