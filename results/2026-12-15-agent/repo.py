"""Synthetic package fixtures and transactional, in-memory tool surface."""
import ast, difflib, json, re, subprocess, tempfile
from pathlib import Path
from time import monotonic as clock

A,B,C='dispatch/rules.py','dispatch/api.py','dispatch/window.py'
prefix='"""Queue rules. Keep public helpers independent."""\n\n'
helpers=''.join(f'def tier_{i}(count):\n    return count >= {i*5}\n\n' for i in range(1,7))
src=prefix+helpers+'def ready(now, due):\n    return now > due\n'
api='from dispatch.rules import ready\n\ndef allowed(t):\n    return ready(t, 5)\n'
cases={}
def case(name,goal,old,new,public,hidden,extra=None):
    files={A:src,B:api,'dispatch/__init__.py':'','README.md':'Use integer ticks. Keep callers compatible.\n'}
    files.update(extra or {})
    files['tests/test_public.py']=public+'\n'
    cases[name]=(goal,files,old,new,hidden)

def rules(name,goal,old,new,public,hidden):
    case(name,goal,[(A,old)],[(A,new)],'from dispatch.rules import *\nassert '+public,
         'from dispatch.rules import *\nassert '+hidden)

rules('due','Fix the failing deadline test. Equal ticks are ready.','now > due','now >= due',
      'ready(3,3)','not ready(1,2) and ready(5,4)')
rules('repeat','Only tier_4 should require strictly more than 20.','count >= 20','count > 20',
      'not tier_4(20)','tier_4(21) and tier_5(25)')
rules('feature','Add optional delay=0 to ready. Require now strictly after due + delay.',
      'due):\n    return now > due','due, delay=0):\n    return now > due + delay',
      'not ready(3,2,1)','ready(3,2) and ready(4,2,delay=1)')
case('create','Create dispatch/window.py with clamp(n, lo, hi) inclusive. Raise ValueError if lo > hi.',
     [(C,'')],[(C,'def clamp(n, lo, hi):\n    if lo > hi:\n        raise ValueError\n    return max(lo, min(n, hi))\n')],
     'from dispatch.window import clamp\nassert clamp(9,2,5)==5',
     'from dispatch.window import clamp\nassert clamp(0,1,3)==1 and clamp(2,1,3)==2\ntry: clamp(1,2,0)\nexcept ValueError: pass\nelse: assert False')
held=['stale','twins','rename','policy']
rules('stale','Fix tier_2 to start at 12 inclusive. Preserve concurrent changes.','count >= 10','count >= 12',
      'not tier_2(11)','tier_2(12) and not tier_2(10)')
twins='def local(t):\n    return t > 0\n\ndef remote(t):\n    return t > 0\n'
case('twins','Only remote should allow zero. Keep local strict.',
     [(A,'remote(t):\n    return t > 0')],[(A,'remote(t):\n    return t >= 0')],
     'from dispatch.rules import remote\nassert remote(0)',
     'from dispatch.rules import *\nassert not local(0) and not remote(-1) and remote(1)',{A:src+'\n'+twins})
case('rename','Rename ready to is_due in rules and update the import and call in api. Remove ready.',
     [(A,'def ready('),(B,'import ready'),(B,'return ready(')],
     [(A,'def is_due('),(B,'import is_due'),(B,'return is_due(')],
     'from dispatch.api import allowed\nfrom dispatch.rules import is_due\nassert allowed(6)',
     'import dispatch.rules as r\nfrom dispatch.api import allowed\nassert not hasattr(r,"ready") and not allowed(5) and r.is_due(2,1)')
rules('policy','Old docs say tier_6 starts at 30. New contract takes precedence. Start at 32 inclusive.',
      'count >= 30','count >= 32','not tier_6(31)','tier_6(32) and tier_6(40) and tier_5(25)')

schemas={
 'file':'["file",path,complete_text]',
 'replace':'["replace",path,unique_old,new]',
 'range':'["range",path,first_line_1based,exact_old_lines,new_lines]',
 'diff':'["diff",path,unified_diff_with_headers]',
 'block':'["block",path,"<<<<<<< SEARCH\\nold\\n=======\\nnew\\n>>>>>>> REPLACE"]',
 'function':'["function",path,def_name,new_definition]',
 'insert':'["insert",path,unique_before_anchor,text_to_insert_before_it]',
 'delete':'["delete",path,unique_text]'}
def apply(s,op,v):
    if op=='file':
        new,=v
        return new
    if op=='function':
        name,new=v
        node,=[n for n in ast.parse(s).body if isinstance(n,ast.FunctionDef) and n.name==name]
        lines=s.splitlines(True)
        return ''.join(lines[:node.lineno-1])+new.rstrip('\n')+'\n'+''.join(lines[node.end_lineno:])
    if op=='diff':
        patch,=v
        lines=s.splitlines(True)
        out=[]
        pos=0
        head,plus,*body=patch.splitlines(True)
        if not head.startswith('--- ') or not plus.startswith('+++ '): raise ValueError
        while body:
            m=re.fullmatch(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@.*',body.pop(0).rstrip())
            if not m: raise ValueError
            a,b,c,d=[int(i or 1) for i in m.groups()]
            start=a-int(b>0)
            if not pos<=start<=len(lines): raise ValueError
            out+=lines[pos:start]
            pos=start
            if len(out)!=c-int(d>0): raise ValueError
            while body and not body[0].startswith('@@'):
                t=body.pop(0)
                if t[0] not in ' +-': raise ValueError
                if t[0]!='+':
                    if lines[pos]!=t[1:]: raise ValueError
                    pos+=1
                if t[0]!='-': out.append(t[1:])
            if pos!=start+b or len(out)!=c-int(d>0)+d: raise ValueError
        return ''.join(out+lines[pos:])
    if op=='range':
        n,old,new=v
        lines=s.splitlines(True)
        if not old or not 1<=n<=len(lines) or ''.join(lines[n-1:n-1+len(old.splitlines())])!=old: raise ValueError
        return ''.join(lines[:n-1])+new+''.join(lines[n-1+len(old.splitlines()):])
    if op=='block':
        block,=v
        old,new=re.fullmatch(r'<<<<<<< SEARCH\n(.*?)\n=======\n(.*?)\n>>>>>>> REPLACE',block,re.S).groups()
        if block.count('\n=======\n')!=1: raise ValueError
    elif op=='delete': old,=v; new=''
    elif op=='insert': old,add=v; new=add+old
    elif op=='replace': old,new=v
    else: raise ValueError
    i=s.find(old)
    if not old or i<0 or s.find(old,i+1)>=0: raise ValueError('missing or ambiguous anchor')
    return s[:i]+new+s[i+len(old):]

def validate(files,test):
    with tempfile.TemporaryDirectory() as root:
        for path,text in files.items():
            p=Path(root,path)
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text(text)
        args=['bwrap','--unshare-all','--die-with-parent','--new-session','--ro-bind','/usr','/usr',
              '--symlink','usr/lib','/lib','--symlink','usr/lib','/lib64','--ro-bind',root,'/repo',
              '--chdir','/repo','--clearenv','/usr/bin/prlimit','--cpu=2','--as=268435456',
              '--nproc=8','--fsize=1048576','--','/usr/bin/python','-IBS','-']
        with tempfile.TemporaryFile() as log:
            try:
                r=subprocess.run(args,input=('import sys\nsys.path.insert(0,"/repo")\n'+test+'\nprint("PASS26")').encode(),
                                 stdout=log,stderr=log,timeout=4)
            except subprocess.TimeoutExpired: return 'timeout'
            log.seek(0)
            data=log.read().decode(errors='replace')
            return 'pass' if r.returncode==0 and data.endswith('PASS26\n') else 'error '+data[-400:]

class Repo:
    def __init__(self,name):
        self.name=name
        self.goal,files,self.old,self.new,self.hidden=cases[name]
        self.files=files.copy()
        self.base=files.copy()
        self.seen={}
        self.allowed={p for p,_ in self.old}
        self.stale=name=='stale'
        self.passed=False
    def read(self,p):
        self.seen[p]=self.files[p]
        return self.files[p]
    def tool(self,a):
        op,*v=a
        if op=='list': return sorted(self.files)
        if op=='read': return self.read(*v)
        if op=='search': return [[p,i,l] for p,s in self.files.items() for i,l in enumerate(s.splitlines(),1) if v[0] in l]
        if op=='diff': return ''.join(''.join(difflib.unified_diff(self.base.get(p,'').splitlines(True),s.splitlines(True),p,p)) for p,s in self.files.items())
        if op=='test':
            result=validate(self.files,self.files['tests/test_public.py'])
            self.passed=result=='pass'
            return result
        if op=='done' and self.passed: return 'done'
        if op!='edit' or not v: raise ValueError('test before done')
        if self.stale:
            self.stale=False
            self.base[A]=self.files[A]='# concurrent review\n'+self.files[A]
        work=self.files.copy()
        for kind,p,*args in v:
            if p not in self.allowed or (p in self.files and self.seen.get(p)!=self.files[p]):
                raise ValueError('stale or unread '+str(p)+', read again')
            work[p]=apply(work.get(p,''),kind,args)
            if len(work[p])>8192: raise ValueError
        if work==self.files: raise ValueError
        self.files=work
        self.passed=False
        return 'edited'
    def evaluate(self):
        # Require byte preservation outside the requested changes.
        expected=self.base.copy()
        for (p,old),(_,new) in zip(self.old,self.new):
            expected[p]=expected.get(p,'').replace(old,new,1)
        ok=all(self.files.get(p,'').rstrip('\n')==s.rstrip('\n') for p,s in expected.items() if p!=C)
        return ok and validate(self.files,self.hidden)=='pass'

# Separate discovery set. No source supplied until the agent requests it.
discovery=['boundary','grace','port','windows']
rules('boundary','The queue test fails. Locate and fix the tier_3 cutoff. It must start at 16.',
      'count >= 15','count >= 16','not tier_3(15)','tier_3(16) and not tier_3(14) and tier_4(20)')
rules('grace','Add an optional integer grace=0 argument to ready. Return true only after due + grace.',
      'due):\n    return now > due','due, grace=0):\n    return now > due + grace',
      'not ready(6,5,1)','ready(6,5) and ready(7,5,grace=1)')
case('port','Rename tier_1 to eligible in its module and update its caller and import. No alias.',
     [(A,'def tier_1('),(B,'import tier_1'),(B,'return tier_1(')],
     [(A,'def eligible('),(B,'import eligible'),(B,'return eligible(')],
     'from dispatch.api import allowed\nfrom dispatch.rules import eligible\nassert allowed(5)',
     'import dispatch.rules as r\nfrom dispatch.api import allowed\nassert not hasattr(r,"tier_1") and not allowed(4) and r.eligible(6)',
     {B:'from dispatch.rules import tier_1\n\ndef allowed(n):\n    return tier_1(n)\n'})
case('windows','Create dispatch/window.py implementing chunks(items, size), yielding successive lists of size items, including a shorter last list. Support iterators. Raise ValueError for nonpositive size.',
     [(C,'')],[(C,'def chunks(items, size):\n    if size <= 0:\n        raise ValueError\n    group = []\n    for x in items:\n        group.append(x)\n        if len(group) == size:\n            yield group\n            group = []\n    if group:\n        yield group\n')],
     'from dispatch.window import chunks\nassert list(chunks([1,2,3],2))==[[1,2],[3]]',
     'from dispatch.window import chunks\nassert list(chunks(iter(range(4)),2))==[[0,1],[2,3]] and not list(chunks([],1))\nfor n in (0,-1):\n    try: list(chunks([],n))\n    except ValueError: continue\n    assert False')
