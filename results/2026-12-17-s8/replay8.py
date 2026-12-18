"""Frozen replay protocol on the first six requests of the new sessions."""
import gzip, json, sys, runpy, os
from pathlib import Path
root = Path(__file__).resolve().parent.parent
old = root/'2026-12-17-decode'
sys.path[:0]=[str(old),str(root/'2026-12-16-real')]
w=Path(sys.argv[1])
p=w/'s8-replay.gz'
with gzip.open(w/'session8.jsonl.prompts.gz','rt') as src, gzip.open(p,'wt') as dst:
    for line in src:
        conf, arm, task, k, rep, i, *_=json.loads(line)
        if conf=='deployed' and arm=='explore' and task.startswith('s8-') and k==0 and i<3:
            dst.write(line)
sys.argv=['bench.py',str(w),'/dev/null','deployed']
import bench
for mode,env in [('control',{}),('narrow',{'S8_NARROW':'1'})]:
    bench.INFER[mode]=(os.environ['BIN'],env,'-b 2048 -ub 1024')
bench.COMMON=bench.COMMON.replace('--fit-target 1024','--fit-target 5376')
# Frozen script expects original target for its unused adaptive arm.
import memory.bounded
memory.bounded.configure=lambda b:b.COMMON
sys.argv=['replay.py',str(w),str(p),'replay.jsonl','deployed','explore','control,narrow']
runpy.run_path(str(old/'replay.py'))
