import glob, os, re, time
from pathlib import Path
gt=Path(glob.glob('/sys/class/drm/card*/gt/gt0')[0])
print('unix process MHz throttle RSS_KiB VRAM_KiB engine_ns cpu_ticks idle_ticks')
while True:
    for p in Path('/proc').glob('[0-9]*'):
        try:
            name=(p/'comm').read_text().strip()
            if name not in ('llama-bench','llama-server'): continue
            drm=''.join(f.read_text() for f in (p/'fdinfo').iterdir() if 'renderD' in os.readlink(p/'fd'/f.name))
            def value(key,src=drm):
                return max(map(int,re.findall(key+r':\s+(\d+)',src)),default=0)
            cpu=list(map(int,open('/proc/stat').readline().split()[1:9]))
            print(int(time.time()),name,(gt/'rps_act_freq_mhz').read_text().strip(),(gt/'throttle_reason_status').read_text().strip(),value('VmRSS',(p/'status').read_text()),value('drm-resident-local0'),value('drm-engine-(?:render|compute)'),sum(cpu),sum(cpu[3:5]),flush=True)
        except OSError: pass
    time.sleep(1)
