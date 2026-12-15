"""Price the full empirical prefix distribution on first serial traces.
Diagnostics only. Candidate decisions happen at all positions, including overlapping ones.
"""
import csv,gzip,json
from pathlib import Path
from collections import defaultdict,Counter
from statistics import mean
from fixtures import tasks
curves={(int(r['depth']),int(r['arm'])):float(r['wall_block_ms'])
       for r in csv.DictReader(open('../2026-12-15-perfect/summary.csv'))
       if r['mode']=='prefix' and r['arm'] in ('1','2','3','4','7')}
data=defaultdict(list)
for r in csv.DictReader(gzip.open('matches.csv.gz','rt')):
    if int(r['index'])==0: continue
    n=int(r['suffix'])
    group='held' if int(r['depth']) or r['case'] in ('merge','snapshot','replace') else 'original'
    data[group,int(r['depth']),('0-2' if n<3 else '3-5' if n<6 else '6-9' if n<10 else '10-15' if n<16 else '16+')].append(int(r['practical']))
with open('policy.csv','w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow('split depth suffix width positions histogram mean_commits ms_per_commit rejection_fraction'.split())
    for (group,d,bin),a in sorted(data.items()):
        for width in (1,2,3,4,7):
            hist=Counter(min(x,width) for x in a)
            commits=sum((k+1)*v for k,v in hist.items())/len(a)
            reject=1-hist[width]/len(a)
            cost=curves[d or 512,width]+3*reject
            w.writerow([group,d,bin,width,len(a),json.dumps([hist[i] for i in range(width+1)]),round(commits,3),round(cost/commits,3),round(reject,3)])
