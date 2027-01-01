#!/usr/bin/env python3
"""The harness without a model: scripted actions.  selftest.py WORKDIR PLAN.json   (after env.sh and arms.sh)
An edit that satisfies only the visible example must end the run at once, the hidden files must never be in the workspace, and the hidden check must fail on its own copy."""
import json, os, sys, tempfile
W, P = sys.argv[1:3]; D = tempfile.mkdtemp(dir=W); sys.argv = ['run.py', W, D, P, 'none-such']; H = os.path.dirname(os.path.abspath(__file__)); src = open(H + '/run.py').read(); src = src[:src.index("done = {(r['block']")]; g = {'__name__': 'run', '__file__': H + '/run.py'}; exec(compile(src, 'run.py', 'exec'), g); G = g['G']
old = 'iterator = iter(E.items())'; acts = [['list'], ['read', 'boltons/dictutils.py', 310, 340], ['edit', ['replace', 'boltons/dictutils.py', old, 'iterator = iter(E.items(multi=True))']], ['test']]; it = iter(acts); seen = []
def post(path, **b):
    if path == 'apply-template': return dict(prompt=json.dumps(b['messages'])[-50:])
    a = next(it); ws = G['W']/'runs'/'selftest-boltons-omd'; seen.append('urlutils' in open(ws/'tests/test_dictutils.py').read() and 'test_update_extend_self' in open(ws/'tests/test_dictutils.py').read()); return dict(content=json.dumps(a), timings=dict(prompt_n=1, prompt_ms=1, predicted_n=1, predicted_ms=1))
class Srv:
    def stats(self, a, b): return {}
    def memory(self): return {}
G['post'] = post; G['INF'] = 'selftest'; G['META'] = dict(block=0); G['task'](Srv(), 'boltons-omd', 'guided', 0)
r = json.loads(open(D + '/runs.jsonl').read()); ok = r['requests'] == 3 and r['reported'] and not r['correct'] and not any(seen); print('selftest', 'PASSED' if ok else 'FAILED', dict(requests=r['requests'], reported=r['reported'], correct=r['correct'], hidden_test_seen_in_workspace=any(seen)), r['check_tail'][-200:].replace('\n', ' | ')); sys.exit(not ok)
