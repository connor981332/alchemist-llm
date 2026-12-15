import json, statistics as st, csv, re, gzip
from collections import defaultdict
from pathlib import Path
med=st.median
runs=list(map(json.loads,open('runs.jsonl')))
def logs(mode):
    path=Path(mode+'.gz')
    return gzip.open(path,'rt') if path.exists() else open('/tmp/'+mode+'.log24')
def blocks(mode):
    group=[]
    for line in logs(mode):
        if 'processing task, is_child' in line: group=[]
        if line.startswith('MSD '):
            _,t,n,dt=line.split()
            last=[int(n),int(dt)/1000]
        if line.startswith('MSA '):
            _,offset,w,c,replay=map(str,line.split())
            assert int(w)+1==last[0]
            group.append([*last,int(offset),int(c),int(replay)])
        if line.startswith('MSR '): group[-1].append(int(line.split()[1]))
        if 'stop processing: n_tokens' in line: yield group
for mode in set(r['mode'] for r in runs)-{'serial','mtp'}:
    for r,b in zip([r for r in runs if r['mode']==mode],blocks(mode)):
        r['blocks']=b
data=defaultdict(list)
for r in runs:
    d=r['depth']
    if r['arm']=='warm' or r['mode'] in ('trace','routes'): continue
    truth=json.load(open(f'ref{d}.json'))
    r['diff']=next((i for i,(a,b) in enumerate(zip(truth,r['ids'])) if a!=b),'-')
    t=r['timing']
    assert len(r['ids'])==t['predicted_n']
    assert abs((len(r['ids'])-1)*1000/t['predicted_ms']-t['predicted_per_second'])<.001
    data[d,r['mode'],r['arm']].append(r)
def speed(rows): return [x['timing']['predicted_per_second'] for x in rows]
out=csv.writer(open('summary.csv','w'),lineterminator='\n')
out.writerow('depth mode arm diff tps min max ms_token vs_serial vs_mtp blocks decode_ms rm_us wall_block_ms cpu_core_ms gpu_ms render_pct MHz floor PL1_pct PL2_pct thermal_pct VRAM_MiB RSS_MiB draft_serial draft_mtp draft_1.5xMTP draft_2xMTP draft_1.5xSerial draft_2xSerial'.split())
for (d,m,a),rs in sorted(data.items()):
    ts=speed(rs)
    sm,mm=('plain','matched') if m in ('prefix','matched','plain','mtp7') and (d,'plain','plain') in data else ('serial','mtp')
    serial=med(speed(data[d,sm,sm]))
    mtp=med(speed(data[d,mm,mm]))
    rate=med(ts)
    bs=[b for r in rs for b in r.get('blocks',[])]
    samples=[]
    cpu=[]
    gpu=[]
    for r in rs:
        s=[x for x in r['samples'] if x[0]>=r['end']-r['timing']['predicted_ms']/1000]
        samples.extend(s)
        delta=lambda i:s[-1][i]-s[0][i]
        cpu.append(10*(delta(11)+delta(12))/delta(0))
        gpu.append(delta(8)/1e6/delta(0))
    # Count single-row tail evaluations without a draft as one commit each.
    extra=sum(len(r['ids'])-1-sum(b[3] for b in r.get('blocks',[])) for r in rs)
    assert extra>=0
    c=sum(len(r['ids'])-1 for r in rs)/(len(bs)+extra)
    if m=='mtp':
        c=sum(len(r['ids'])-1 for r in rs)/sum(len(r['ids'])-1-r['timing']['draft_n_accepted'] for r in rs)
    wall=1000*c/rate
    row=[d,m,a,'/'.join(str(x['diff']) for x in rs),rate,min(ts),max(ts),1000/rate,rate/serial,rate/mtp,len(bs),
         med(b[1] for b in bs) if bs else '-',med(b[5] for b in bs) if bs else '-',wall,med(cpu)*c/rate,med(gpu)*c/rate,med(gpu)/10,
         *[med(x[i] for x in samples) for i in [1,2]],*[100*st.mean(x[i] for x in samples) for i in [3,4,5]],
         *[max(x[i] for x in samples)/1024 for i in [7,6]],
         *[1000*c/base-wall for base in [serial,mtp,1.5*mtp,2*mtp,1.5*serial,2*serial]]]
    out.writerow([round(x,3) if isinstance(x,float) else x for x in row])
