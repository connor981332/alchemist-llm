import gzip,json,csv
from pathlib import Path
from oracle import score
from collections import Counter
totals=Counter()
for line in gzip.open('runs.jsonl.gz'):
    r=json.loads(line)
    arm=r['arm']
    if arm=='warm': continue
    ids=r['ids']
    t=r['timing']
    assert r['samples'] and len(ids)==t['predicted_n'],(arm,r['name'])
    assert t['prompt_n']+t['cache_n']==r['prompt_n']
    prompt=json.loads(Path(f"{r['name']}-{r['depth']}.json").read_text())
    assert len(prompt)==r['prompt_n']
    if arm=='forced':
        truth=json.loads(Path(f"ref-{r['name']}-{r['depth']}.json").read_text())
        assert ids==truth[:len(ids)]
    totals['requests']+=1
    if not r['events']: continue
    options=list(score(prompt,ids)) if arm in ('gate','hybrid','span') else []
    proposals={int(e[1]):list(map(int,e[4:])) for e in r['events'] if e[0]=='PROP'}
    acc={int(e[1]):int(e[3]) for e in r['events'] if e[0]=='ACC'}
    for e in r['events']:
        if e[0]=='SPAN':
            i,best,count,pos=map(int,e[1:5])
            assert best==options[i][5] and count==min(64,options[i][3]),(arm,r['name'],i,best,options[i])
            totals['lookups']+=1
        if e[0]!='PROP': continue
        i,copy=map(int,e[1:3])
        tokens=proposals[i]
        k=acc.get(i,0)
        assert k<=len(tokens)<=7
        if copy and arm!='forced':
            assert tokens==(prompt+ids[:i])[pos:pos+len(tokens)]
            totals['causal copies']+=1
        if k and ids[i:i+k]!=tokens[:k]:
            assert ids[-1]==248046 and i+k>len(ids)
        totals['calls']+=1
    if arm in ('trace','hybrid','gate'):
        assert sum(len(p) for p in proposals.values())==t.get('draft_n',0)
        assert sum(acc.values())==t.get('draft_n_accepted',0)
print(totals)
