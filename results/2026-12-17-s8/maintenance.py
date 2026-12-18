"""Develop a dispatch accounting tool against actual Session 8 files in a disposable checkout."""
from agent import bench,sys,shlex
steps=[]
public="""import sys
sys.path.insert(0,'scripts')
import dispatch_report as d
from pathlib import Path
p=Path('trace/control1-device.gz')
"""
private=''
def issue(goal, example, check):
    global public, private
    public += example+'\n'
    private += check+'\n'
    steps.append(dict(goal=goal+' Visible example (previous examples must still pass): '+example,
                      test='python -c '+shlex.quote(public),hidden={'independent.py':public+private},
                      extra_check='python independent.py'))

issue('Build a reusable stdlib scripts/dispatch_report.py for our actual Vulkan profiling logs. Inspect the existing profiler scripts first. Provide records(path) yielding (label, dispatch_count, total_microseconds) for each operation in order from plain text and gzip, ignoring unrelated lines.',
      "a=list(d.records(p)); assert len(a)==630 and a[-1][1]==15",
      "assert a[-1][2]==145.617 and a[-1][0]=='MUL_MAT_VEC q8_0 m=64 n=1 k=2048'")
issue('Support signed exponents, scientific notation and leading whitespace in records. Ignore zero counts and nonfinite times.',
      """Path('sample').write_text('  OP: 2 x 1e-2 us = 2E-2 us\\n')
assert list(d.records('sample'))==[('OP',2,.02)]""",
      """Path('check').write_text('X: 0 x 1 us = 2 us\\nY: 1 x 1 us = 1e999 us\\n')
assert not list(d.records('check'))""")
issue('We need true per-dispatch times, not averages of averages. Add aggregate(rows) returning {label: (calls,total_us,mean_us)} accepting any iterable, ordered by first occurrence.',
      "assert d.aggregate(iter([('A',2,10),('A',3,20)]))=={'A':(5,30,6)}",
      "assert list(d.aggregate(iter([('B',1,1),('A',2,3)])))==['B','A']")
issue('Extract last N complete decode intervals from the filtered device traces in trace/. Add device(path,n) returning aggregate over those intervals. Each has 20 pairs of 260 rows, 15 singles of 64 rows, then groups of 40 and 15 respectively. Reject malformed selected intervals or insufficient input with ValueError. Ignore leading warmup.',
      "x=d.device(p,16); assert sorted(v[0] for v in x.values())==[480,1280]",
      """assert round(d.device(p,16)[a[-1][0]][2],3)==7.901
try: d.device(p,100)
except ValueError: pass
else: assert False""")
issue('Add a CLI to the module. python scripts/dispatch_report.py device FILE -n N prints only a JSON object identical to device(FILE,N). Include helpful usage.',
      """import subprocess,json
def cli(*args): return subprocess.check_output(['python','scripts/dispatch_report.py',*map(str,args)])
assert json.loads(cli('device',p,'-n',16))[a[-1][0]][0]==480""",
      "assert json.loads(cli('device',p,'-n',2))[a[-1][0]][0]==60")
issue('Add host(path,n) and host subcommand, same CLI. S8 lines in trace/*-host.gz give backend, expert op count, elapsed microseconds. Last n intervals each contain one CPU graph without experts, 20 CPU graphs with three experts each and 21 Vulkan0 graphs ending in one with 60. Return mean ms per interval by category using keys expert, control and vulkan. Reject incomplete selected intervals.',
      """h=Path('trace/control1-host.gz')
assert set(d.host(h,32))=={'expert','control','vulkan'} and round(json.loads(cli('host',h,'-n',32))['expert'],3)==5.696""",
      "assert round(d.host(h,32)['control'],3)==.096 and round(d.host(h,32)['vulkan'],3)==3.275")
issue('Implement compare(left,right) for aggregate dictionaries, returning {label: (right_mean_us-left_mean_us, percent_change)}. Reject different labels, mismatched counts and zero baseline with ValueError.',
      "assert d.compare({'a':(1,2,2)},{'a':(1,1,1)})=={'a':(-1,-50)}",
      """for b in [{},{'a':(2,4,2)}]:
 try: d.compare({'a':(1,2,2)},b)
 except ValueError: pass
 else: assert False""")
issue('Add paired(directory) and paired DIRECTORY CLI. Compare control vs narrow matching suffix 1 and 2 using 16 intervals per device file. Return label -> [mean delta us across orders, minimum delta us, maximum delta us].',
      "assert round(json.loads(cli('paired','trace'))[a[-1][0]][0],2)==-1.22",
      "assert d.paired('trace')[a[-1][0]][1]<d.paired('trace')[a[-1][0]][2]<0")
issue('Support - for stdin in the device CLI. Preserve gzip and normal path use and avoid temporary files.',
      """import gzip
raw=gzip.open(p,'rb').read()
out=subprocess.check_output(['python','scripts/dispatch_report.py','device','-','-n','16'],input=raw)
assert json.loads(out)==json.loads(cli('device',p,'-n',16))""",
      "assert d.device(p,1)[a[-1][0]][0]==30")
issue('Guard against accidental warmup-only summaries. All host and device entry points must reject nonpositive interval counts. CLI failures should use exit 2 with no traceback.',
      """bad=subprocess.run(['python','scripts/dispatch_report.py','device',str(p),'-n','0'],capture_output=True)
assert bad.returncode==2 and b'Traceback' not in bad.stderr""",
      """for f,file in [(d.host,h),(d.device,p)]:
 try: f(file,-1)
 except ValueError: pass
 else: assert False""")
bench.S['s8-maint']=dict(lang='python',kind='maintenance',steps=steps)
with bench.Server() as srv:
    bench.task(srv,'s8-maint','guided',0)
