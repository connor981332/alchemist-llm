"""Reusable AST spans, imports and reverse references. Time cache reads too."""
from pathlib import Path
from time import monotonic
import ast,json,hashlib,re

def lookup(files,goal,method):
    t=monotonic()
    root=Path('/tmp/ms27')
    cache=root/'symbols.json'
    entries=json.loads(cache.read_text()) if cache.exists() else {}
    built=0
    index={}
    for p,s in files.items():
        if not p.endswith('.py'): continue
        key=hashlib.sha256(s.encode()).hexdigest()
        if key not in entries:
            nodes=ast.parse(s).body
            entries[key]={
                'symbols':{n.name:[n.lineno-1,n.end_lineno] for n in nodes if isinstance(n,(ast.ClassDef,ast.FunctionDef))},
                'imports':[n.module.replace('.','/')+'.py' for n in nodes if isinstance(n,ast.ImportFrom) and n.module]+
                          [a.name.replace('.','/')+'.py' for n in nodes if isinstance(n,ast.Import) for a in n.names]}
            built+=1
        index[p]=entries[key]
    if built: cache.write_text(json.dumps(entries))
    ready=monotonic()
    terms=set(re.findall(r'\w+',goal))
    paths={'tests/test_public.py'}
    for p,item in index.items():
        if p in goal or terms.intersection(item['symbols']):
            paths.add(p)
    if method=='callers':
        paths.update([p for p,v in index.items() if paths.intersection(v['imports'])])
        before=set()
        while before!=paths:
            before=paths.copy()
            for p in before: paths.update(set(index[p]['imports']) & index.keys())
    out={}
    for p in sorted(paths):
        spans=index[p]['symbols']
        matches=terms.intersection(spans)
        if method=='span' and matches:
            out[p]=''.join(''.join(files[p].splitlines(True)[slice(*spans[n])]) for n in sorted(matches))
        else:
            out[p]=files[p]
    with open('persistent.jsonl','a') as f:
        print(json.dumps([method,len(files),built,ready-t,monotonic()-ready,cache.stat().st_size,sorted(paths)]),file=f)
    return out
