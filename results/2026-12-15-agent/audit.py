from repo import *
import gzip,collections
qs=collections.defaultdict(list)
probes={}
for r in map(json.loads,gzip.open('requests.gz')):
    m,*k=r['label']
    if len(k)==5: qs[tuple(r['label'][:-1])].append(r)
    if len(k)==2: probes[m,*k]=r
    t=r['timing']
    if t['cache_n']+t['prompt_n']!=len(r['prompt']): print('accounting',r['label'])
for (m,d,k),r in probes.items():
    if k=='fresh':
        b=probes[m,d,'branch']
        print('branch vs fresh',m,d,r['prompt']==b['prompt'],r['ids']==b['ids'])
    if m in ('stockhostDeep','stockcpu','stockwide','stockhost','tail','tailwide'):
        b=probes.get(('stockDeep' if d>4096 else 'stock',d,k))
        if b and b['prompt']==r['prompt'] and b['ids']!=r['ids']: print('different IDs',m,d,k)
rows=collections.Counter()
for rec in map(json.loads,open('tasks.jsonl')):
    m,name,arm,d,rep=rec['key']
    r=Repo(name)
    if name not in discovery:
        for p in r.allowed & r.files.keys(): r.read(p)
    reqs=qs[tuple(rec['key'])]
    for t,q in zip(rec['trace'],reqs,strict=True):
        assert q['text']==t['raw']
        if str(t['result']).startswith('rejected'):
            if 'stale or unread' in t['result'] and r.stale:
                try: r.tool(json.loads(t['raw']))
                except ValueError: pass
            continue
        a=json.loads(t['raw'])
        if a[0]=='edit': assert r.tool(a)=='edited'
        if a[0]=='read':
            for p in a[1:]: r.read(p)
    assert r.tool(['diff'])==rec['changes'],rec['key']
    tree=validate(r.files,r.files['tests/test_public.py'])=='pass' and r.evaluate()
    assert not rec['success'] or tree,rec['key']
    if tree and not rec['success']: print('tree passed without completion',rec['key'])
    rows[m,'reported']+=int(rec['success'])
    rows[m,'tree']+=int(tree)
    rows[m,'attempts']+=1
for m in dict.fromkeys(k[0] for k in rows):
    print(m,*[rows[m,col] for col in ['attempts','reported','tree']])
