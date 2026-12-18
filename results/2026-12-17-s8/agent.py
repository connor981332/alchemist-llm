"""Run after exporting the two pinned git archives into W/trees."""
import sys, shlex
from pathlib import Path
here = Path(__file__).resolve().parent
old = here.parent/'2026-12-17-decode'
sys.path[:0] = [str(old), str(old/'memory'), str(here.parent/'2026-12-16-real')]
import bench
import bounded

def sequence(name, imports, changes):
    public = private = imports + '\n'
    steps = []
    for goal, example, hidden in changes:
        public += example + '\n'
        private += hidden + '\n'
        command = "PYTHONPATH=src python -c " + shlex.quote(public)
        steps.append(dict(goal=goal+' Run '+command+'.', test=command,
                          hidden={'smoke.py':public+private}))
        steps[-1]['extra_check']='PYTHONPATH=src python smoke.py'
    bench.S[name] = dict(lang='python', kind='transfer', steps=steps)

# Supply the current public test separately from the agent's editable files.
sequence('s8-requests','from requests.structures import CaseInsensitiveDict as D',[
    ('Add D.pop_many(keys) on CaseInsensitiveDict. Remove present keys in input order and return their values as a list. Ignore missing and repeated keys.',
     "d=D(A=1,b=2); assert d.pop_many(['B','b','c'])==[2] and list(d)==['A']",
     "d=D(A=None); assert d.pop_many(iter(['a','A']))==[None] and not d"),
    ('Extend pop_many with keyword-only strict=False. In strict mode raise KeyError on the first absent key before removing anything. Repeated names count once, case insensitively.',
     """d=D(A=1)
try: d.pop_many(['A','b'],strict=True)
except KeyError: assert d['a']==1
else: assert False""",
     "d=D(X=3); assert d.pop_many(iter(['x','X']),strict=True)==[3]"),
    ('Add take_many(keys, *, strict=False) with the same removal and validation rules, returning a CaseInsensitiveDict of removed entries in request order with original stored spelling. Share logic.',
     "d=D(A=1,b=2); assert list(d.take_many(['B','a']))==['b','A'] and not d",
     """d=D(Ab=None)
try: d.take_many(['AB','q'], strict=True)
except KeyError: assert len(d)==1
else: assert False
x=d.take_many(iter(['ab','AB'])); assert isinstance(x,D) and list(x.items())==[('Ab',None)]""")])
sequence('s8-packaging','from packaging.utils import group_names as g',[
    ('Add group_names(names) in packaging.utils grouping original project names by canonical name in first-seen order, preserving duplicates and supporting iterators.',
     "assert g(['A_b','a-b'])=={'a-b':['A_b','a-b']}",
     "assert list(g(iter(['Z','a','z'])).items())==[('z',['Z','z']),('a',['a'])] and g([])=={}"),
    ('Add keyword-only validate=False to group_names, using the existing project-name validation when enabled.',
     """from packaging.utils import InvalidName
try: g(['a b'],validate=True)
except InvalidName: pass
else: assert False""",
     "assert g(iter(['x.y','X-y']),validate=True)=={'x-y':['x.y','X-y']} and g(['%'])=={'%':['%']}"),
    ('Add keyword-only unique=False to group_names. If true suppress exact duplicate spellings only, preserving order within each group.',
     "assert g(['A','A','a'],unique=True)=={'a':['A','a']}",
     "assert g(iter(['Z','z','Z']),validate=True,unique=True)=={'z':['Z','z']} and g(['Z','Z'])=={'z':['Z','Z']}")])
if bench.INF=='bounded':
    bench.COMMON=bounded.configure(bench)

if __name__=='__main__':
    with bench.Server() as srv:
        for name in sys.argv[4].split(','):
            bench.task(srv,name,sys.argv[5],0)
