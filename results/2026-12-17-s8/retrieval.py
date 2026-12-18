"""Aggregate path retrieval without retaining model text or paths in traces."""
import json,sys
for line in open(sys.argv[1]):
    r=json.loads(line)
    if not r['task'].startswith('s8-'): continue
    target=('packaging/utils' if r['task']=='s8-packaging' else
            'requests/'+(['structures']*5+['utils','models']+['sessions']*3)[r['step']])
    reads=[]
    first=None
    for i,t in enumerate(r['trace']):
        try: action=json.loads(t['raw'])
        except ValueError: continue
        if action[0]=='edit': break
        if action[0]=='read' and not t['out'].startswith('rejected'):
            reads.append(action[1])
            if action[1]=='src/'+target+'.py' and first is None: first=i+1
    print(r['inf'],r['arm'],r['task'],r['step'],len(reads),first)
