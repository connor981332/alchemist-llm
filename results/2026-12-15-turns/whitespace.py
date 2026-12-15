"""Diagnostic upper bound for formatting, deliberately ignores causal selection."""
import json,csv,re
from pathlib import Path
pieces=json.loads(Path('pieces.json').read_text())
def text(ids):
    return ''.join(pieces[str(i)] for i in ids)
with open('format.csv','w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['case','positions','raw_7','ignore_whitespace_7','additional'])
    for path in sorted(Path('.').glob('ref-*-0.json')):
        prompt=json.loads(Path(path.name[4:]).read_text())
        ids=json.loads(path.read_text())
        raw=norm=n=0
        for i in range(1,len(ids)-6):
            ctx=text(prompt+ids[:i])
            draft=text(ids[i:i+7])
            key=''.join(draft.split())
            if not key: continue
            raw+=draft in ctx
            norm+=key in ''.join(ctx.split())
            n+=1
        w.writerow([path.stem.split('-')[1],n,raw,norm,norm-raw])
