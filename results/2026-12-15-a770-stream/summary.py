from pathlib import Path
import re, statistics as st, subprocess, os
os.chdir(Path(__file__).parent)
def report(label,size,t,pm):
    med=st.median(t)
    print(f'{label:12} {size:10} {len(t):3} {med:9.3f} {min(t):8.2f} {max(t):8.2f} {size/med/1000:7.2f}',pm)

print('stage WG          bytes   n median_us      min      max    GB/s   clock_MHz (median/min/max), throttle samples, PL1, thermal, optional PL2 PL4 PROCHOT RATL VR_TDC VR_THERMALERT')
runs={}
for f in sorted(Path().glob('run[123456].txt')):
    pm=iter(f.with_name('pm'+f.name[3:]).read_text().splitlines())
    for line in f.read_text().splitlines()[1:]:
        name,w,size,*times,ok=line.split()
        assert ok=='OK' and len(times)==11
        t,p=runs.setdefault((('warm-' if f.name[3]>'3' else '')+name,w,int(size)),([],[]))
        t.extend(map(float,times))
        p.extend([list(map(int,next(pm).split())) for _ in times])
for (name,w,size),(t,p) in runs.items():
    mhz,th,pl,thermal,rc,*extra=zip(*p)
    report(name+' '+w,size,t,(st.median(mhz),min(mhz),max(mhz),sum(th),sum(pl),sum(thermal),*map(sum,extra)))
for f in sorted(Path().glob('perf-inkling*.txt')):
    t=list(map(float,re.findall(r'q5_K m=201024 n=1 k=2304: 1 x ([.0-9]+) us',f.read_text())))
    assert len(t)>=9
    report(f.stem,318422016,t[-8:],f'excluded {len(t)-8} first {t[0]}')
for model in ['inkling','qwen4']:
    tg=re.findall(r'tg64[^|]*\|\s*([.0-9]+)',Path(f'tg-{model}.llama-bench.txt').read_text())
    for d,speed in zip([0,16384,32768],tg,strict=True):
        name=f'{model}-d{d}.txt'
        with open('profile-'+name,'w') as out:
            subprocess.run(['python3','../../scripts/decode_ceiling.py','profile','perf-'+name,'--tg',speed,'--cpu-ms','3.7' if model=='qwen4' else '0'],stdout=out,check=True)
