from collections import defaultdict
import json,statistics,gzip
groups=defaultdict(list)
for a in map(json.loads,open('tasks.jsonl')):
    mode,name,arm,_,rep=a['key']
    k,method,size=name.split('-')
    if mode.startswith("agentPolicy") or mode.startswith("agenthostFull"):
        groups[mode].append(a)
        continue
    if mode in ('agentBase','agenthostSelect'): continue
    if mode in ('agenthostReverse','agenthostSearch'): group='retrieve '+method
    else: group=('chain' if 'Chain' in mode else 'suite')+' '+('host' if 'host' in mode else 'stock')+' '+arm
    groups[group].append(a)
for group,g in sorted(groups.items()):
    ok=sum(a['success'] for a in g)
    t=sum(a['total'] for a in g)
    print(group,len(g),ok,round(t,2),round(t/ok,3) if ok else '-',sum(len(a['trace']) for a in g),
          ','.join(a['key'][1].split('-')[0] for a in g if not a['success']) or '-')
for method in ('callers','span'):
    r=[v for v in map(json.loads,open('persistent.jsonl')) if v[0]==method]
    print(method,'cache',len(r),sum(v[2] for v in r),*[round(1000*statistics.median(v[i] for v in r),3) for i in (3,4)])
pairs={}
with gzip.open('requests.gz','rt') as f:
    for r in map(json.loads,f):
        mode=r['label'][0]
        if 'State' not in mode or r['label'][1]=='warm': continue
        k=r['label'][-1]
        ids=r['ids']
        pairs[mode,k]=ids
        if k in ('repeat','fresh','fresh2'):
            prior={'repeat':'cold','fresh':'restore','fresh2':'fresh'}[k]
            base=pairs[mode,prior]
            print(mode,prior,k,len(base),len(ids),base==ids,next((i for i,(x,y) in enumerate(zip(base,ids)) if x!=y),min(len(base),len(ids))))
