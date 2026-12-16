"""Compare prompt IDs and summarize resource counters across single-request probes."""
import gzip,json,statistics
ref={}
with gzip.open('requests.gz','rt') as f:
    for r in map(json.loads,f):
        mode,depth,*tail=r['label']
        if depth=='warm' or mode.startswith('agent'): continue
        key=depth,tail[0]
        match=ref.setdefault(key,r['prompt'])==r['prompt']
        s=r['samples']
        dt=r['end']-r['start']
        gb=sum(int(e.split()[-2]) for e in r['events'] if e.startswith('MS26 upload '))/1e9
        print(mode,depth,*tail,int(match),round(dt,3),round(gb/dt,3),
              statistics.median(x[1] for x in s),*[sum(x[i] for x in s) for i in (3,4,5)],
              *[max(x[i] for x in s)//1024 for i in (6,7)],
              round((s[-1][8]-s[0][8])/1e7/dt,2),round((sum(s[-1][-2:])-sum(s[0][-2:]))/100/dt,2))
