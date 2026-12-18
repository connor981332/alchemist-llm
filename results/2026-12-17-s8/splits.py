import gzip
for run in ('control1','narrow1','narrow2','control2'):
    def lines(kind):
        return [s.split() for s in gzip.open(run+'-'+kind+'.gz','rt')]
    host=lines('host')[-32*42:]
    assert len(host)==32*42 and all(r[1:3]==['Vulkan0','60'] for r in host[41::42])
    print(run,'ms/interval')
    for key in (['CPU','3'],['CPU','0'],['Vulkan0']):
        xs=[int(r[3]) for r in host if r[1:1+len(key)]==key]
        assert len(xs)==32*({'3':20,'0':1,'Vulkan0':21}[key[-1]])
        print(*key, round(sum(xs)/32000,3))
    dev=lines('device')[-16*37:]
    for m,count in [(260,80),(64,30)]:
        rows=[r for r in dev if r[2]=='m='+str(m)]
        assert sum(int(r[5]) for r in rows)==count*16
        print(m,'us/dispatch',round(sum(float(r[10]) for r in rows)/(count*16),3))
    for calls in (1,15,2,40):
        rows=[r for r in dev if int(r[5])==calls]
        print('calls per split',calls,'us/dispatch',round(sum(float(r[10]) for r in rows)/(calls*len(rows)),3))
