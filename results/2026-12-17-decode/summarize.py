import collections, gzip, json, re, statistics, sys
sys.path.insert(0,'../../scripts')
from decode_ceiling import LINE
for row in map(json.loads,open('profile.jsonl')):
    name=row['conf']
    data=gzip.open(f"{name}-{row['n']}.gz",'rt').read()
    sums=collections.Counter()
    if name.startswith('host'):
        blocks=re.findall(r'MS29 (\w+) (\d+)',data)
        count=0
        for key,t in blocks:
            if count>=33: sums[key]+=int(t)
            count += key=="Vulkan0"
    else:
        for block in data.split('Total time:')[33:-1]:
            for m in filter(None,map(LINE.match,block.splitlines())):
                op=m[1]
                group=next((g for k,g in [('MUL_MAT_ID','experts'),('m=248320','head'),('MUL_MAT','dense'),('FLASH_ATTN','attention'),('GATED_DELTA','delta'),('NORM','norm'),('HC_','HC')] if k in op),'other')
                sums[group]+=float(m[4])
                sums['GPU']+=float(m[4])
    print(name,row['n'],round(row['t']['predicted_per_token_ms'],2),{k:round(v/32000,3) for k,v in sums.items()})
for path in sys.argv[1:]:
    groups=collections.defaultdict(list)
    for r in map(json.loads,open(path)):
        groups[r['conf'],r['n']].append(r)
    for key,a in sorted(groups.items()):
        print(*key,'tg',*[round(r['t']['predicted_per_second'],2) for r in a],'first',*[round(r['first'],2) for r in a],'vram',*[r['hw']['vram_mib'] for r in a])
