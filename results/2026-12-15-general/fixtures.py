"""Unseen application changes. Reference code never enters a prompt."""
import sys
from pathlib import Path
prior = Path('../2026-12-15-agent')
sys.path.append(str(prior))
from repo import Repo, validate, clock
import ast, re, json

suite = {}
public = 'tests/test_public.py'

def add(key, goal, module, before, after, visible, private, extra=None, migrate=None):
    path = module.replace('.', '/')+'.py'
    files = dict(extra or {})
    if before:
        files[path] = before+'\n'
    imports = f'from {module} import *\n'
    files[public] = imports+visible+'\n'
    solution = {path: after+'\n', **(migrate or {})}
    suite[key] = goal, files, solution, imports+private

add('ledger','Correct net in books/post.py for refunds. Amounts are unsigned.',
    'books.post','def net(sales, refunds): return sum(sales)+sum(refunds)',
    'def net(sales, refunds): return sum(sales)-sum(refunds)',
    'assert net([8],[3])==5','assert net([], [4,3])==-7 and net([3],[])==3')
add('route','Fix the live shipping quote for partial crates. Check the public contract.',
    'shipping.live','from warehouse.dim import WIDTH\ndef quote(n): return n//WIDTH',
    'from warehouse.dim import WIDTH\ndef quote(n): return -(-n//WIDTH)',
    'assert quote(13)==2', 'assert [quote(i) for i in range(1000)]==[(i+11)//12 for i in range(1000)]',
    {'warehouse/dim.py':'WIDTH = 12\n','shipping/quote.py':'def quote(n): return n//10\n',
     'README.md':'Legacy quotes round down to complete crates only.'})
def row(i):
    return f'def zone{i}(x):\n    return x * 2\n'
rows = ''.join(map(row,range(30)))
add('zones','Only zone17 in tariff/grid.py should triple its input.', 'tariff.grid',
    rows, rows.replace(row(17),row(17).replace('* 2','* 3')),
    'assert zone17(5)==15','for i in range(30): assert globals()["zone"+str(i)](-7)==(-21 if i==17 else -14)')
add('api','Rename paint to tint in art.core without alias and migrate the art.view caller.',
    'art.core','def paint(c): return "#"+c','def tint(c): return "#"+c',
    'from art.view import show\nassert show("abc")==tint("abc")',
    'import art.core as m\nfrom art.view import show\nassert not hasattr(m,"paint") and show("00")=="#00"',
    {'art/view.py':'from art.core import paint\ndef show(x): return paint(x)\n'},
    {'art/view.py':'from art.core import tint\ndef show(x): return tint(x)\n'})
add('unique','Implement stream/order.py unique(xs) returning a list of distinct hashable values in first-seen order. Support generators.',
    'stream.order','','def unique(xs): return list(dict.fromkeys(xs))',
    'assert unique([4,3,4])==[4,3]','assert unique(iter([None,0,None,1]))==[None,0,1] and unique([])==[]')
add('sql','Fix report/query.py SQL TOTAL to count active rows per team, including teams with zero active rows. Table jobs(team,active) uses 1/0.',
    'report.query','TOTAL="SELECT team,count(*) FROM jobs GROUP BY team"',
    'TOTAL="SELECT team,sum(active) FROM jobs GROUP BY team"',
    '''import sqlite3
db=sqlite3.connect(":memory:")
db.executescript("create table jobs(team,active); insert into jobs values ('a',0),('a',1)")
assert dict(db.execute(TOTAL))=={'a':1}''',
    '''import sqlite3
db=sqlite3.connect(":memory:")
db.execute("create table jobs(team,active)")
db.executemany("insert into jobs values (?,?)",[(i%17,int(i%3==0)) for i in range(20000)]+[(18,0)])
assert dict(db.execute(TOTAL))=={**{k:sum(i%3==0 for i in range(k,20000,17)) for k in range(17)},18:0}''')
add('config','Fix production valid() so the minimum is inclusive and remains configurable. Follow live imports, not archive.',
    'edge.entry','from policy.link import minimum\ndef valid(x): return x > minimum()',
    'from policy.link import minimum\ndef valid(x): return x >= minimum()',
    'assert valid(7)','import settings.live as s\ns.limit=11\nassert valid(11) and not valid(10)',
    {'policy/link.py':'import settings.live as s\ndef minimum(): return s.limit\n',
     'settings/live.py':'limit=7\n','archive/entry.py':'def valid(x): return x>3\n'})
add('slug','Normalize slugs in web.names according to tests. Preserve internal punctuation.',
    'web.names','def slug(s): return s.lower()','def slug(s): return "-".join(s.lower().split())',
    'assert slug("  Big   Red! ")=="big-red!"','assert slug("X.Y\\tZ")=="x.y-z" and slug(" ")==""')
add('cache','In memo/store.py fix Cache sharing mutable data across instances. Keep the put method.',
    'memo.store','class Cache:\n    data={}\n    def put(self,k,v): self.data[k]=v',
    'class Cache:\n    def __init__(self): self.data={}\n    def put(self,k,v): self.data[k]=v',
    'a=Cache(); a.put("x",1); assert not Cache().data','a,b=Cache(),Cache(); b.put(0,None); assert b.data=={0:None} and not a.data')
add('range','Create span/tools.py overlap(a,b) returning length of intersection of two half-open integer interval tuples.',
    'span.tools','','def overlap(a,b): return max(0,min(a[1],b[1])-max(a[0],b[0]))',
    'assert overlap((0,3),(2,4))==1','for i in range(-20,20):\n for j in range(21): assert overlap((i,i+j),(-3,9))==len(set(range(i,i+j))&set(range(-3,9)))')

class Trial(Repo):
    def __init__(self, name):
        key, strategy, size = name.split('-')
        self.goal, files, solution, self.hidden = suite[key]
        self.files = files.copy()
        for i in range(int(size)):
            self.files[f'legacy/group{i//10}/unit{i}.py'] = ''.join(
                f'def metric_{i}_{j}(x):\n    return x + {j}\n' for j in range(10))
        self.base = self.files.copy()
        self.seen = {}
        self.allowed = set(self.files)-{public} | set(solution)
        self.stale = self.passed = False
        self.strategy = strategy

    def initial(self):
        if self.strategy in ("callers","span"):
            from retrieval import lookup
            result=lookup(self.files,self.goal,self.strategy)
            for p in result: self.read(p)
            return result
        if self.strategy=='full':
            return {p:self.read(p) for p in sorted(self.files)}
        if self.strategy=='list':
            return self.tool(['list'])
        start=clock()
        symbols={}
        for p,s in self.files.items():
            if p.endswith('.py'):
                symbols[p]=[n.name for n in ast.parse(s).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))]
        built=clock()
        paths={public}
        for p,names in symbols.items():
            if p in self.goal or any(re.search(r'\b'+n+r'\b',self.goal) for n in names):
                paths.add(p)
        if self.strategy=='graph':
            prev=set()
            while prev!=paths:
                prev=paths.copy()
                for p in prev:
                    for mod in re.findall(r'^(?:from|import) ([\w.]+)',self.files[p],re.M):
                        q=mod.replace('.','/')+'.py'
                        if q in symbols: paths.add(q)
        result={p:self.read(p) for p in sorted(paths)}
        if self.strategy=='inventory': result['symbols']=symbols
        with open('index.jsonl','a') as f:
            print(json.dumps([self.strategy,len(self.files),built-start,clock()-built,sorted(paths)]),file=f)
        return result

    def evaluate(self):
        return validate(self.files,self.hidden)=='pass'

if __name__=='__main__':
    for key,(_,files,patch,hidden) in suite.items():
        for test in (files[public],hidden):
            assert validate(files,test)!='pass',key
            result=validate(files|patch,test)
            assert result=='pass',(key,result)
        print(key,'red/green')
