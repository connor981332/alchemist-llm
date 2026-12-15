"""Zero lookahead in candidate construction. Future labels only for scoring."""
from collections import defaultdict, Counter
import json, csv, gzip
from pathlib import Path
from statistics import mean

def exact(a,i,j,end):
    n=0
    while j+n<end and i+n<len(a) and a[i+n]==a[j+n]: n+=1
    return n

def score(prompt,ids):
    a=prompt+ids
    index=defaultdict(list)
    for j,t in enumerate(a): index[t].append(j)
    posts=defaultdict(list)
    for j in range(3,len(prompt)): posts[tuple(a[j-3:j])].append(j)
    for i in range(len(prompt),len(a)):
        options=posts[tuple(a[i-3:i])]
        # Non-overlapping occurrences, including future copies (impossible online).
        retro=max((exact(a,i,j,i) if j<i else min(j-i,exact(a,i,j,len(a)))
                   for j in index[a[i]] if j!=i),default=0)
        causal=max((exact(a,i,j,i) for j in options),default=0)
        def suffix(j):
            n=3
            while n<min(j,64) and a[j-n-1]==a[i-n-1]: n+=1
            return n
        best=max(reversed(options[-64:]),key=suffix,default=None)
        actual=exact(a,i,best,i) if best else 0
        sources=[max((exact(a,i,j,i) for j in options if (j<len(prompt))==src),default=0)
                 for src in (True,False)]
        yield [retro,causal,actual,len(options),len(set(a[j] for j in options)),
               suffix(best) if best else 0,*sources]
        posts[tuple(a[i-3:i])].append(i)

def describe(values):
    hist=Counter(values)
    covered=set()
    for i,x in enumerate(values):
        if x>=3: covered.update(range(i,i+x))
    survive=[sum(v>=k for v in values) for k in range(17)]
    return [len(values),max(values),round(mean(values),3),len(covered),
            *survive[1:],*[round(y/x,4) if x else '' for x,y in zip(survive,survive[1:])],
            json.dumps(dict(sorted(hist.items())))]

if __name__=='__main__':
    with gzip.open('matches.csv.gz','wt') as out,open('coverage.csv','w') as summary:
        w=csv.writer(out,lineterminator='\n')
        w.writerow('case depth index retrospective causal practical candidates branches suffix prompt answer'.split())
        s=csv.writer(summary,lineterminator='\n')
        s.writerow(['case','depth','method','n','max','mean','covered3']+
                   [f'ge{k}' for k in range(1,17)]+[f'conditional{k}' for k in range(1,17)]+['hist'])
        for ref in sorted(Path('.').glob('ref-*.json')):
            _,case,d=ref.stem.split('-')
            ids=json.loads(ref.read_text())
            prompt=json.loads(Path(f'{case}-{d}.json').read_text())
            rows=list(score(prompt,ids))
            for i,row in enumerate(rows): w.writerow([case,d,i]+row)
            for j,label in [(0,'retro'),(1,'causal'),(2,'practical'),(6,'prompt'),(7,'answer')]:
                s.writerow([case,d,label]+describe([r[j] for r in rows]))
