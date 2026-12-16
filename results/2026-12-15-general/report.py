import gzip,json,statistics as st,math
from collections import defaultdict,Counter
groups=defaultdict(list)
requests=defaultdict(list)
def summary(k,rs):
    samples=[s for r in rs for s in r['samples']]
    if not samples: return
    elapsed=sum(r['end']-r['start'] for r in rs)
    render=sum(r['samples'][-1][8]-r['samples'][0][8] for r in rs if r['samples'])
    cpu=sum(sum(r['samples'][-1][-2:])-sum(r['samples'][0][-2:]) for r in rs if r['samples'])
    print('resource',*k,st.median(s[1] for s in samples),*[sum(s[i] for s in samples) for i in (3,4,5)],
          *[max(s[i] for s in samples)//1024 for i in (6,7)],round(render/1e7/elapsed,1),round(cpu/100/elapsed,2))
with gzip.open('requests.gz','rt') as f:
    for line in f:
        r=json.loads(line)
        mode,name,*rest=r['label']
        if name=='warm': continue
        if mode.startswith('agent'):
            requests[tuple(r['label'][:-1])].append(r)
            continue
        times=Counter()
        for line in r['events']:
            a=line.split()
            if a[0]!='MS26': continue
            if a[1]=='split':
                times['prep']+=int(a[-2])
                times[a[2]+('expert' if int(a[3]) else 'other')]+=int(a[-1])
            else:
                times[a[1]]+=int(a[-1])
                if a[1]=='upload': times['bytes']+=int(a[-2])
        t=r['timing']
        print('phase',mode,name,*rest,t['prompt_n'],round(t['prompt_ms'],2),len(r['ids']),
              round(times['bytes']/1e9,3),*[round(times[k]/1000,2) for k in 'upload target draft prep CPUexpert CPUother Vulkan0expert Vulkan0other save restore'.split()])
        if rest==['restore']: saved=r['ids']
        if rest==['fresh']: print('match',mode,saved==r['ids'],next((i for i,(x,y) in enumerate(zip(saved,r['ids'])) if x!=y),len(saved)))
for a in map(json.loads,open('tasks.jsonl')):
    mode,name,arm,_,rep=a['key']
    groups[mode,arm,'suite' if name.endswith('-full-0') else name,rep].append(a)
for k,g in groups.items():
    ts=sorted(a['total'] for a in g)
    rs=[r for a in g for r in requests[tuple(a['key'])]]
    ok=sum(a['success'] for a in g)
    print('tasks',*k,len(g),ok,sum(a['tree'] for a in g),sum(a['reported'] for a in g),
          *[round(x,3) for x in (sum(ts),st.median(ts),ts[math.ceil(.9*len(ts))-1],sum(ts)/ok if ok else math.inf)],
          len(rs),sum(len(r['ids']) for r in rs),sum(r['timing']['prompt_n'] for r in rs),
          round(sum(r['timing']['prompt_ms'] for r in rs)/1000,3),
          sum(str(t['result']).startswith(('error','rejected','timeout')) for a in g for t in a['trace']))
    summary(k,rs)
