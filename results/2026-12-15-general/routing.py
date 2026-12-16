"""Upload range coverage, not routed token counts or physical transactions."""
import gzip,json,statistics
from collections import defaultdict
with gzip.open('requests.gz','rt') as f:
    for r in map(json.loads,f):
        mode,depth,*key=r['label']
        if depth!=2048: continue
        ranges=defaultdict(set)
        total=0
        calls=0
        for event in r['events']:
            if not event.startswith('MS26 upload '): continue
            _,_,name,lo,hi,n,us=event.split()
            ranges[name].update(range(int(lo),int(hi)+1))
            total+=int(n)
            calls+=1
        counts=list(map(len,ranges.values())) or [0]
        print(mode,key[0],calls,len(ranges),min(counts),statistics.median(counts),max(counts),round(total/1e9,3))
