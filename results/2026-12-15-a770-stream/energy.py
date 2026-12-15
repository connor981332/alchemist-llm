"""Measure energy between the stage header and OK (warmup included)."""
from pathlib import Path
import os, subprocess, time
os.chdir(Path(__file__).parent/'build')
hw=next(Path('/sys/class/drm/card1/device/hwmon').glob('hwmon*/energy1_input'))
def sample():
    return time.monotonic_ns(),int(hw.read_text())
print('power1_max_uW',hw.with_name('power1_max').read_text().strip())
with open('intel.log','w') as log:
    p=subprocess.Popen(['./stream'],stdout=subprocess.PIPE,stderr=log,bufsize=0,
                       env=dict(os.environ,SOAK='1',INTEL_DEBUG='cs',MESA_SHADER_CACHE_DISABLE='true'))
    print(p.stdout.readline().decode().strip())
    while True:
        header=b''
        while header.count(b' ')<2:
            c=p.stdout.read(1)
            if not c: break
            header+=c
        if not header: break
        t,e=sample()
        line=p.stdout.readline()
        t1,e1=sample()
        assert line.endswith(b' OK\n')
        print((header+line).decode().strip(),t1-t,e1-e,round(1000*(e1-e)/(t1-t),1),flush=True)
    assert p.wait()==0
