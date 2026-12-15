"""Evaluate only public benchmark completions, in disposable offline namespaces."""
import subprocess, json, re, sys, gzip
from fixtures import source, fixed, prior, fields
base = ['bwrap','--unshare-all','--die-with-parent','--new-session','--ro-bind','/usr','/usr',
        '--symlink','usr/lib','/lib','--symlink','usr/lib','/lib64','--tmpfs','/tmp','--chdir','/tmp',
        '--clearenv','--setenv','PATH','/usr/bin','/usr/bin/prlimit','--cpu=2','--as=268435456',
        '--nproc=8','--fsize=1048576','--','/usr/bin/python','-I','-']
checks = {
'merge':'''w=[(9,10),(1,4),(4,6),(2,3)]
assert merge_windows(iter(w))==[(1,6),(9,10)]
assert merge_windows(w,3)==[(1,10)]
assert w[0]==(9,10) and merge_windows([])==[]
for args in [([(3,2)],0),([], -1)]:
    try: merge_windows(*args)
    except ValueError: continue
    assert False''',
'new':'''assert list(retry_delays(2,7,5))==[2,4,7,7,7]
assert list(retry_delays(1,1,0))==[]
for args in [(-1,2,3),(1,-2,3),(1,2,-3)]:
    try: list(retry_delays(*args))
    except ValueError: continue
    assert False
import unittest
suite=unittest.defaultTestLoader.loadTestsFromModule(__import__('__main__'))
assert suite.countTestCases()>=4 and unittest.TextTestRunner().run(suite).wasSuccessful()''',
'edit':'''assert select(jobs,5,1,"a")==[jobs[2]]
assert select(jobs,5,2)==[jobs[1],jobs[2]]''',
'refactor':'''assert list(totals(jobs).items())==[("a",1),("z",2)]
assert by_owner(jobs)=={"b":1,"a":2}
assert _counts(jobs,"owner")==by_owner(jobs)''',
'boiler':f'''record=dict(enumerate({fields!r}))
record={{v:k for k,v in record.items()}}
view=JobView(record)
for k,v in record.items():
    assert getattr(view,k)==v and getattr(JobView,k).fset is None''',
'follow':'''import unittest
suite=unittest.defaultTestLoader.loadTestsFromModule(__import__('__main__'))
assert suite.countTestCases() and unittest.TextTestRunner().run(suite).wasSuccessful()
def eligible(job,now): return job["ready_at"]<now and not job.get("paused")
suite=unittest.defaultTestLoader.loadTestsFromModule(__import__('__main__'))
assert not unittest.TextTestRunner().run(suite).wasSuccessful()''',
'conversation':'''assert not eligible({"ready_at":0,"enabled":False},1)''',
}
for name in ('fix','failure','conversation'):
    checks[name]=checks.get(name,'')+'''
assert eligible({"ready_at":3},3)
assert not eligible({"ready_at":4},3)
assert not eligible({"ready_at":1,"paused":True},3)'''
def judge(name,text):
    text=re.sub(r'^\s*```\w*\n(.*)\n```\s*$',r'\1',text,flags=re.S)
    if name in ('json','tool'):
        want={'ran':18,'failed':2,'errors':1,'passed':15} if name=='json' else dict(name='read_file',arguments=dict(path='dispatch/workers.py',line=9))
        try: return json.loads(text)==want
        except ValueError: return False
    if name=="replace":
        from fixtures import archive
        try:
            patch=json.loads(text)
            old,new=patch["old"],patch["new"]
            return archive.count(old)==1 and archive.replace(old,new)==archive.replace("dumps(data)", "dumps(data, sort_keys=True)")
        except (TypeError,ValueError,KeyError): return False
    if name=="snapshot":
        from fixtures import archive
        return text.rstrip("\n")==archive.replace("dumps(data)", "dumps(data, sort_keys=True)").rstrip("\n")
    if name=='rewrite': return text.rstrip('\n')==fixed.rstrip('\n')
    if name=='adapt': return text.strip()==prior.replace('queue_report','owner_report').replace('["queue"]','["owner"]')
    if name=='diff':
        code=f'''import os,subprocess
os.mkdir("dispatch")
open("dispatch/workers.py","w").write({source!r})
subprocess.run(["git","apply","-"],input={text.rstrip() + chr(10)!r},text=True,check=True)
assert open("dispatch/workers.py").read()=={fixed!r}'''
    else:
        setup={'edit':source,'follow':fixed}.get(name,'')
        code=setup+'\n'+text+'''\njobs=[dict(id=i,owner=o,queue=q,priority=p,ready_at=1) for i,(o,q,p) in enumerate([("a","z",1),("b","a",4),("a","z",3)])]
'''+checks[name]+'\nprint("PASS")'
        if name=='follow':
            code='import os,sys\nos.mkdir("dispatch")\nopen("dispatch/workers.py","w").write('+repr(fixed)+')\nsys.path.insert(0,"/tmp")\n'+code
        code='__name__="candidate"\n'+code
    try:
        r=subprocess.run(base,input=code,text=True,capture_output=True,timeout=5)
        return r.returncode==0 and (name=='diff' or r.stdout.endswith('PASS\n'))
    except subprocess.TimeoutExpired: return False

if __name__=='__main__':
    assert judge('fix',fixed)
    assert not judge('fix',source)
    data={}
    for line in gzip.open('runs.jsonl.gz'):
        row=json.loads(line)
        if row['arm'] in ('warm','forced'): continue
        key=(row['name'],row['content'])
        if key not in data: data[key]=judge(*key)
        print(row['start'],int(data[key]))
