"""Development follow-up. Keep the full chat and edits through ten Requests issues."""
from agent import bench, shlex, sys
steps = bench.S['s8-requests']['steps']
public = """from requests.structures import CaseInsensitiveDict as D
d=D(X=3)
assert d.pop_many(iter(['x','X']),strict=True)==[3] and not d
"""
private = steps[-1]['hidden']['smoke.py']
def add(goal, smoke, hidden):
    global public, private
    public += smoke+'\n'
    private += smoke+'\n'+hidden+'\n'
    steps.append(dict(goal=goal+' The test tool runs cumulative regression examples including '+smoke,
                      test='PYTHONPATH=src python -c '+shlex.quote(public),
                      hidden={'smoke.py':public+private},extra_check='PYTHONPATH=src python smoke.py'))

add('Bug report. A generator of keys can be exhausted by validation. Fix strict removal with one-pass iterators in both methods.',
    "assert D(X=3).pop_many(iter(['x','X']),strict=True)==[3]",
    "assert D(X=4).take_many((k for k in ['X','x']),strict=True)['x']==4")
add('Add CaseInsensitiveDict.select(keys) returning a new mapping like take_many but leave the source untouched. Ignore missing keys.',
    "d=D(Ab=1); assert list(d.select(['ab']))==['Ab'] and len(d)==1",
    "d=D(A=None,B=2); x=d.select(iter(['b','q','a','B'])); assert isinstance(x,D) and list(x.items())==[('B',2),('A',None)] and len(d)==2")
add('Expose a new requests.utils.without_headers(headers, keys) returning a case insensitive copy without keys. Accept plain dicts. Use the new removal logic.',
    "from requests.utils import without_headers as w\nassert not w({'A':1},['a'])",
    "d={'A':1,'b':2}; x=w(d,iter(['a'])); assert isinstance(x,D) and x['B']==2 and len(d)==2")
add('Add PreparedRequest.copy_without_headers(keys). Preserve copy semantics for all other fields and never mutate original headers.',
    "from requests import Request\np=Request('GET','https://example.org',headers={'A':'1'}).prepare()\nassert 'A' not in p.copy_without_headers(['a']).headers",
    "assert p.headers['a']=='1' and p.copy_without_headers([]).url==p.url")
add('Add Session.discard_headers(keys) for default headers. Return the removed mapping and keep all other defaults.',
    "from requests import Session\ns=Session(); assert 'user-agent' in s.discard_headers(['User-agent'])",
    "assert 'User-Agent' not in s.headers and 'Accept' in s.headers and not s.discard_headers(['missing'])")
add('Extend discard_headers with keyword-only strict=False. Reuse atomic validation.',
    """s=Session()
try: s.discard_headers(['Accept','absent'],strict=True)
except KeyError: assert 'Accept' in s.headers
else: assert False""",
    "assert list(s.discard_headers(iter(['accept','Accept']),strict=True))==['Accept']")
add('Add Session.copy_headers(keys) returning only selected defaults, with no mutation. Use select. Ensure prepared requests still inherit the original defaults.',
    "s=Session(); assert list(s.copy_headers(['accept']))==['Accept'] and 'Accept' in s.headers",
    "x=s.copy_headers(['ACCEPT']); x.clear(); assert 'Accept' in s.prepare_request(Request('GET','https://example.org')).headers")
with bench.Server() as srv:
    bench.task(srv,'s8-requests','guided',0)
