import gzip,json,collections
for r in map(json.loads,gzip.open('requests.gz')):
    m,*k=r['label']
    if len(k)!=2: continue
    t=r['timing']
    ev=[s.split() for s in r['events'] if s.startswith('MS26')]
    print(m,*k,t['cache_n'],t['prompt_n'],round(t['prompt_ms']),*[round(sum(int(a[-1]) for a in ev if a[1]==name)/1000,1) for name in ['target','draft','save','restore','upload']],round(sum(int(a[-2]) for a in ev if a[1]=='upload')/1e9,2),r['ids'][:3])
    if k[-1]=='branch': branch=r
    if k[-1]=='fresh': print('match',branch['ids']==r['ids'])
