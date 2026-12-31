import re,sys,statistics as st
from collections import defaultdict
L=re.compile(r"(.+?): (\d+) x ([\d.e+]+) us = ([\d.e+]+) us")
cols=[]
for f in sys.argv[1:]:
    g=open(f,errors='ignore').read().split('Total time:')[:-1]
    d=defaultdict(list); tot=[]
    for b in g[-30:]:
        t=0
        for m in map(L.match,b.split('----------------')[-1].splitlines()):
            if m: d[re.sub(r'^MUL_MAT_ID(_|\+)MUL ','MMID*MUL ',m[1].strip())].append(float(m[4])); t+=float(m[4])
        tot.append(t)
    d['TOTAL']=tot; cols.append({k:st.median(v) for k,v in d.items()})
ks=sorted(set().union(*cols),key=lambda k:-max(c.get(k,0) for c in cols))
for k in ks[:26]: print(*(f"{c.get(k,0):8.0f}" for c in cols),k[:75])
