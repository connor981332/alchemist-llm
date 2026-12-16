import collections,gzip,re
for name in ('profileGPU','profilehost'):
    lines=gzip.open(name+'.gz','rt').readlines()
    i=next(i for i,s in enumerate(lines) if s.startswith('MS26 target 2048 '))
    start=max(j for j in range(i) if lines[j].startswith('MS26 draft '))+1
    times=collections.Counter()
    calls=collections.Counter()
    rows=0
    for s in lines[start:]:
        if s.startswith('MS26 target '): rows+=int(s.split()[2])
        if s.startswith('MS26 draft ') and rows>=32768: break
        m=re.match(r'(.+?): (\d+) x [\d.e+]+ us = ([\d.e+]+) us',s)
        if not m: continue
        key=next((key for key in ['MUL_MAT_ID','MUL_MAT','FLASH_ATTN','GATED_DELTA_NET','SSM_CONV','TOPK_MOE','TOP_K','QUANT','CPY'] if key in m[1]),'other')
        calls[key]+=int(m[2])
        times[key]+=float(m[3])/1e6
    print(name,rows,round(sum(times.values()),3),sum(calls.values()))
    for key,t in times.most_common(): print(key,calls[key],round(t,3),round(100*t/sum(times.values()),2))
