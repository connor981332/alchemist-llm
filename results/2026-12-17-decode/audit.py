import gzip,json,collections
rows=list(map(json.loads,gzip.open('eval.jsonl.gz')))
for conf in ['deployed+explore','deployed+guided','ubatch+explore','ubatch+guided']:
    a=[r for r in rows if r['inf']+'+'+r['arm']==conf]
    print(conf,len(a),sum(r['correct'] for r in a),sum(r['total'] for r in a),[(r['task'],r['step']) for r in a if not r['correct'] and not r['rep']])
    for k in sorted(set(r['kind'] for r in a)):
        rates=[]
        for i in (0,1):
            def stats(c):
                x=[r for r in rows if r['kind']==k and r['rep']==i and r['inf']+'+'+r['arm']==c]
                return sum(r['correct'] for r in x)/sum(r['total'] for r in x)
            rates.append(stats(conf)/(stats('deployed+explore') or float('inf')))
        if max(rates)>2: print(k,rates)
