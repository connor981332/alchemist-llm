"""Check completeness, reported token counts and replay identity."""
import gzip
import json
from statistics import mean

def read(path):
    with (gzip.open if path.endswith('.gz') else open)(path, 'rt') as src:
        return list(map(json.loads, src))

depths = [2048, 16384, 32768, 262080]
expected = [(cap,n) for cap in (8192,4096,1024) for n in depths]
forward, reverse = read('forward.jsonl'),read('reverse.jsonl')
for rows,order in [(forward,expected),(reverse,expected[::-1])]:
    assert [(r['cap'],r['n']) for r in rows] == order
    for r in rows:
        assert r['target']==5376 and r['estimated']==9159
        assert 0 < r['hw']['vram_mib'] <= 12192 and r['first'] > 0
        assert r['t']['prompt_n']==r['n'] and r['t']['predicted_n']==(16 if r['n']==262080 else 64)
print('cap prompt mean_first_s mean_decode_tps peak_MiB')
for x,y in zip(forward,reversed(reverse)):
    print(x['cap'],x['n'],round(mean([x['first'],y['first']]),2),
          round(mean(r['t']['predicted_per_second'] for r in [x,y]),2),
          max(x['hw']['vram_mib'],y['hw']['vram_mib']))
rows=read('replay.jsonl.gz')
assert len(rows)==1008
for i,conf in enumerate(['deployed','bounded','bounded','deployed']):
    part=rows[i*252:(i+1)*252]
    assert all(r['conf']==conf and r['rep']==i and not r['mismatch'] for r in part)
    assert all((x['task'],x['step'],x['i'])==(y['task'],y['step'],y['i']) for x,y in zip(rows,part))
    print(conf,round(sum(x['pms']+x['gms'] for x in part)/1000,2))
