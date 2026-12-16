from client import *
mode=sys.argv[1]
warm(mode)
for depth in map(int,sys.argv[2:]):
    ids=json.loads(P('../2026-12-15-turns/snapshot-32768.json').read_text())
    p=(ids[:-256]*3)[:depth-256]+ids[-256:]
    assert len(p)==depth
    def run(key,x,n=1):
        return infer(x,n,key not in ('cold','fresh'),[mode,depth,key])
    run('cold',p,12)
    if mode.startswith('prefill'): continue
    if mode.startswith("profile"): continue
    q=p[:-36]+tokens(" List the changes in a single concise sentence.")+p[-26:]
    run('same',p,12)
    run('branch',q,12)
    if mode in ('stockOne','stockZero'): continue
    if depth<=4096 or mode=='tailhostCheck': run('fresh',q,12)
    if mode=='tailhostCheck': continue
    for size in [1,4,16,31,32,35,36,48,64,96,128,256,384,512,768,1023,1024,1025,2048]:
        if mode in ('stock','stockcpu','tail') and size in (384,768): continue
        q=q+ids[500:500+size]
        run(size,q)
