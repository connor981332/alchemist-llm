import gzip, json, math, statistics, sys
from collections import defaultdict
rows = [json.loads(line) for line in gzip.open(sys.argv[1],'rt')]
print('set cell n ok false correct/h median p90 wall prompt decode peakMiB cacheTokens rejected')
for group in ('all','prior','transfer'):
    cells=defaultdict(list)
    for r in rows:
        if group!='all' and (group=='transfer') != r['task'].startswith('s8-'):
            continue
        cells[r['inf']+'-'+r['arm']].append(r)
    keys = [{(r['task'],r['step']) for r in cell} for cell in cells.values()]
    assert all(k==keys[0] for k in keys)
    for name,cell in sorted(cells.items()):
        times=sorted(r['total'] for r in cell)
        n=len(times)
        assert n==len(keys[0])
        def total(key):
            return sum(r[key] for r in cell)
        print(group,name,n,total('correct'),sum(r['reported'] and not r['correct'] for r in cell),
              round(3600*total('correct')/sum(times),2),round(statistics.median(times),2),
              times[math.ceil(.9*n)-1],round(sum(times),2),round(total('prompt_s'),2),
              round(total('gen_s'),2),max(r['hw']['vram_mib'] for r in cell),
              sum(t['cached'] or 0 for r in cell for t in r['trace']),total('rejected'))
if len(rows)==20:
    for r in rows:
        print(r['inf'],r['step'],r['correct'],r['reported'],r['total'],r['hw']['vram_mib'],
              max(((t['cached'] or 0)+t['prompt_n'] for t in r['trace']),default=0))
