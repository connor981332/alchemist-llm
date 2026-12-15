import re,csv,gzip,statistics as st
from pathlib import Path
from collections import defaultdict
def lines(name):
    if Path(name+'.gz').exists():return gzip.open(name+'.gz','rt')
    return open('/tmp/'+name+'.log24')
records=defaultdict(list)
row=defaultdict(float)
for line in lines('trace'):
    if line.startswith('MSS '):
        _,device,copy,compute,sync=line.split()
        row['prepare']+=int(copy)
        row[device]+=int(compute)
        row['sync']+=int(sync)
        row['splits']+=1
    match=re.search(r': (\d+) x .* us = ([.\d]+) us',line)
    if match:
        op=line.split(':')[0]
        key=('expert' if 'MUL_MAT_ID' in op else
             'output' if 'm=248320 ' in op else
             'narrow' if 'm=260 ' in op else
             'dense' if 'MUL_MAT' in op else
             'attn' if 'FLASH_ATTN' in op else
             'state' if 'GATED_DELTA' in op or 'SSM_CONV' in op else
             'rows' if 'SET_ROWS' in op else 'other')
        row[key]+=float(match[2])
        row['dispatches']+=int(match[1])
    if line.startswith('MSD '):
        done=row
        done['total']=int(line.split()[3])
        row=defaultdict(float)
    if line.startswith('MSA '):
        records[int(line.split()[2])].append(done)
keys='total CPU Vulkan0 prepare sync dense narrow output expert attn state rows other splits dispatches'.split()
with open('profile.csv','w') as f:
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow(['width','blocks',*keys])
    for w,blocks in records.items():
        writer.writerow([w,len(blocks),*[round(st.mean(b[k] for b in blocks)/(1 if k in keys[-2:] else 1000),3) for k in keys]])
if not (Path('/tmp/routes.log24').exists() or Path('routes.gz').exists()):quit()
routes=defaultdict(list)
layers={}
for line in lines('routes'):
    if line.startswith('MSI '):
        _,name,n,*values=line.split()
        ids=list(map(int,values))
        assert len(ids)==8*int(n) and all(len(set(ids[i:i+8]))==8 for i in range(0,len(ids),8))
        layers[int(name.split('-')[-1])]=len(set(ids))
    if line.startswith('MSD '):
        done=layers
        layers={}
    if line.startswith('MSA '):
        assert len(done)==40,len(done)
        routes[int(line.split()[2])].append(done)
with open('routes.csv','w') as f:
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow(['width','blocks','GPU0-11','mixed12','CPU13-39','overall','reuse_fraction'])
    for w,blocks in routes.items():
        vals=[st.mean(b[k] for b in blocks for k in indices) for indices in [range(12),[12],range(13,40),range(40)]]
        writer.writerow([w,len(blocks),*[round(x,4) for x in [*vals,1-vals[-1]/(8*(w+1))]]])
