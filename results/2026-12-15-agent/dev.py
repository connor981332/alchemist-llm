from repo import *
from client import *

def task(name,arm,depth,rep):
    start=clock()
    r=Repo(name)
    formats=['file'] if arm=='file' else list(schemas) if arm=='auto' else [arm,'file']
    fast=arm=='fast'
    if fast: formats=['replace','file']
    system=('You edit Python. Respond with ONE JSON array per turn, no markdown. Tools: '
            '["list"], ["search",substring], ["read",path], ["diff"], ["test"], ["done"]. '
            'To edit send ["edit",operation,...] containing one or more nested operation arrays. Allowed operations: '
            + ' or '.join(schemas[f] for f in formats)+'. Prefer the first. Use file for creation. '
            'Read before editing. Preserve unrelated text exactly. After edits run test then done when passing.')
    initial={p:r.read(p) for p in sorted(r.allowed) if p in r.files}
    chat=[dict(role='system',content=system),dict(role='user',content=r.goal+'\n'+json.dumps(initial))]
    trace=[]
    prev=[]
    first=passed=failed=recovered=None
    for i in range(8):
        p=render(chat)
        if depth:
            data=json.loads(P('../2026-12-15-turns/snapshot-32768.json').read_text())
            p=p[:3]+(data[100:-256]*3)[:depth]+p[3:]
        common=next((j for j,(a,b) in enumerate(zip(prev,p)) if a!=b),min(len(prev),len(p)))
        label=[mode,name,arm,depth,rep,i]
        response=infer(p,512,i>0,label)
        prev=p+response['ids']
        raw=response['text']
        t=clock()
        a=[]
        try:
            a=json.loads(raw)
            assert isinstance(a,list) and a
            if a[0]=='edit' and any(x[0] not in formats for x in a[1:]): raise ValueError('invalid format')
            parsed=clock()
            out=r.tool(a)
        except (ValueError,KeyError,IndexError,AttributeError,TypeError,AssertionError,SyntaxError) as exc:
            parsed=clock()
            out='rejected '+str(exc)[:160]
            failed=failed or clock()-start
        elapsed=clock()-start
        if out=='edited':
            first=first or elapsed
            if failed and not recovered: recovered=elapsed-failed
        if out=='pass': passed=elapsed
        trace.append(dict(raw=raw,result=out,elapsed=elapsed,common=common,parse=parsed-t,tool=clock()-parsed))
        if out=='done': break
        chat.extend([dict(role='assistant',content=raw),dict(role='user',content=str(out) if fast else 'Tool response: '+json.dumps(out)+'\nReturn your next JSON tool call.')])
    t=clock()
    success=out=='done' and r.passed and r.evaluate()
    record=dict(key=label[:-1],success=success,trace=trace,first=first,passed=passed,recovery=recovered,
                validation=clock()-t,total=clock()-start,changes=r.tool(['diff']))
    with open('tasks.jsonl','a') as f: print(json.dumps(record),file=f)
    print(label,success,record['total'],flush=True)

mode=sys.argv[1]
warm(mode)
for spec in sys.argv[2:]:
    names,arms,depth,rep=spec.split(':')
    for name in (held if names=='held' else names.split(',')):
        for arm in arms.split(','): task(name,arm,int(depth),int(rep))
