"""Reapply accepted transactions, inspect public and hidden outcomes in fresh sandboxes."""
from chain import *
from repo import apply
from collections import Counter
counts=Counter()
previous=None
for a in map(json.loads,open('tasks.jsonl')):
    mode,name,arm,_,rep=a['key']
    if mode!=previous: state.clear()
    previous=mode
    chain='Chain' in mode
    r=(Chain if chain else Trial)(name)
    for turn in a['trace']:
        try:
            op=json.loads(turn['raw'])
        except ValueError: continue
        if not isinstance(op,list) or not op or op[0]!='edit' or str(turn['result']).startswith('rejected'): continue
        for kind,p,*args in op[1:]:
            assert p in r.allowed
            r.files[p]=apply(r.files.get(p,''),kind,args)
    assert r.tool(['diff'])==a['changes'],a['key']
    public_ok=r.tool(['test'])=='pass'
    hidden_ok=r.evaluate()
    assert a['tree']==(public_ok and hidden_ok),a['key']
    assert a['success']==(a['reported'] and a['tree'])
    counts[a['reported'],public_ok,hidden_ok]+=1
print(sum(counts.values()),'trees replayed')
for k,n in counts.items(): print(*k,n)
