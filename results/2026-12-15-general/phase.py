from client import *
mode=sys.argv[1]
warm(mode)
ids=json.loads(P('../2026-12-15-turns/snapshot-32768.json').read_text())
for depth in map(int,sys.argv[2:]):
    p=(ids[:-256]*3)[:depth-256]+ids[-256:]
    def request(key,x,n=1,reuse=True):
        return infer(x,n,reuse,[mode,depth,key])
    answer=request('cold',p,8,False)
    if mode.startswith(('profile','prefill')): continue
    if 'State' in mode:
        q=p[:-36]+tokens(" List the changes in a single concise sentence.")+p[-26:]
        request('repeat',p,8)
        request('append',p+answer['ids']+tokens(' Continue.'),64)
        for j in range(4):
            request('fork'+str(j),p[:-(128+256*j)]+q[-26:],8)
        request('restore',q,256)
        request('fresh',q,256,False)
        if 'Pair' in mode: request('fresh2',q,256,False)
        continue
    for n in [16,31,32,36,63,64,96,127,128,255,256,511,512,768,1023,1024,2048]:
        p+=answer['ids']+ids[500:500+n]
        answer=request(n,p)
