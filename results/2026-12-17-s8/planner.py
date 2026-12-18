"""Offline admission for one measured Qwen4 placement. All sizes in MiB."""
import json
from pathlib import Path
from statistics import mean

memory = Path(__file__).resolve().parent.parent/'2026-12-17-decode/memory'
# Ceiling of final minus reserved compute from buffers.txt.
growth = {1024:0, 4096:550, 8192:1815}
def sweep(name):
    rows = [json.loads(line) for line in (memory/(name+'.jsonl')).read_text().splitlines()]
    assert len(rows)==12 and {(r['cap'],r['n']) for r in rows} == {
        (c,n) for c in growth for n in (2048,16384,32768,262080)}
    assert all(r['target']==5376 and r['estimated']==9159 for r in rows)
    return rows

def plan(free, desktop, safety, runtime, rows):
    # free is a pre-load sample. Reserve desktop against physical capacity
    # and safety against both limits. Do not count current desktop twice.
    limit = min(free,16288-desktop)-safety
    fits = {}
    for cap, extra in growth.items():
        peak = 9159 + runtime + extra
        if peak <= limit:
            fits[cap] = mean(r['first'] for r in rows if r['cap']==cap)
    return min(fits,key=fits.get,default=None)

train = sweep('forward')
runtime = max(r['hw']['vram_mib']-r['estimated']-growth[r['cap']] for r in train)
print('runtime residual',runtime)
for safety in (0,256,512,1024,2048):
    print('guard',safety,'choice',plan(14659,4096,safety,runtime,train))
assert plan(14659,4096,512,runtime,train)==4096
assert plan(10000,4096,512,runtime,train) is None
test = sweep('reverse')
for cap, extra in growth.items():
    peak = 9159 + runtime + extra
    actual = max(r['hw']['vram_mib'] for r in test if r['cap']==cap)
    print('cap',cap,'estimate',peak,'observed',actual,'error',peak-actual)
    assert actual <= peak+512
