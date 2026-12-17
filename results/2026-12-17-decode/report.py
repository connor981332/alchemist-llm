import collections, gzip, json, math, statistics, sys
rows = [json.loads(line) for line in (gzip.open if sys.argv[1].endswith('.gz') else open)(sys.argv[1],'rt')]
groups = collections.defaultdict(dict)
for r in rows:
    key = r['rep'],r['task'],r['step']
    cell = r['inf']+'+'+r['arm']
    assert key not in groups[cell]
    groups[cell][key] = r
assert len(groups)==4 and all(len(d)==42 and d.keys()==groups['deployed+explore'].keys() for d in groups.values())
for cat in ['all']+sorted({r['kind'] for r in rows}):
    print(cat,'cell rep n correct false wall correct/h median p90')
    for cell,d in sorted(groups.items()):
        for rep in [0,1,None]:
            a=[r for r in d.values() if cat in ('all',r['kind']) and rep in (None,r['rep'])]
            t=sorted(r['total'] for r in a)
            ok=sum(r['correct'] for r in a)
            print(cell,rep,len(t),ok,sum(r['reported'] and not r['correct'] for r in a),
                  round(sum(t),2),round(3600*ok/sum(t),2),round(statistics.median(t),2),t[math.ceil(.9*len(t))-1])
    for c,d in sorted(groups.items()):
        for other,e in sorted(groups.items()):
            if other<=c: continue
            for key,x in sorted(d.items()):
                if cat!=x['kind']: continue
                y=e[key]
                if x['correct']!=y['correct'] or x['total']!=y['total']:
                    print(cat,*key,c,int(x['correct']),x['total'],other,int(y['correct']),y['total'])
