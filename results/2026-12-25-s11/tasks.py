#!/usr/bin/env python3
"""Correct answers per hour on small coding tasks with hidden tests (stdlib only; needs bwrap: the generated code runs without network or home).
  tasks.py OUT.jsonl ORDERS NAME[,ENV=V...][,XARGS=args] ...   env: BIN, BASE, LOGDIR"""
import glob, json, os, re, shlex, subprocess, sys, tempfile, time, urllib.request
T = [
("merge_intervals(xs)", "merge overlapping or touching closed intervals given as a list of (start, end) tuples, returned sorted", "assert f([(1,3),(2,6),(8,10),(10,12)])==[(1,6),(8,12)]; assert f([])==[]; assert f([(5,6),(1,2)])==[(1,2),(5,6)]; assert f([(1,10),(2,3)])==[(1,10)]"),
("parse_duration(s)", "convert strings like '1h30m', '45s', '2d4h' to seconds; raise ValueError for anything malformed, including the empty string", "assert f('1h30m')==5400; assert f('45s')==45; assert f('2d4h')==187200\nfor b in ('','5','h','1x','1h 3m','-1h'):\n  try: f(b)\n  except ValueError: pass\n  else: raise AssertionError(b)"),
("topo_sort(graph)", "topologically sort a dict mapping node to the list of nodes it depends on (dependencies first, ties in alphabetical order, dependencies that are not keys are nodes too); raise ValueError on a cycle", "assert f({'b':['a'],'c':['b'],'a':[]})==['a','b','c']; assert f({'x':['z','y']})==['y','z','x']; assert f({})==[]\ntry: f({'a':['b'],'b':['a']})\nexcept ValueError: pass\nelse: raise AssertionError"),
("wrap_text(s, width)", "greedy word wrap returning a list of lines; words longer than width are split into chunks of width, starting on their own line; whitespace runs count as one separator", "assert f('the quick brown fox',10)==['the quick','brown fox']; assert f('',5)==[]; assert f('abcdefghij',4)==['abcd','efgh','ij']; assert f('a  b\\n c',3)==['a b','c']"),
("eval_expr(s)", "evaluate an arithmetic expression with + - * / parentheses, unary minus and spaces, without using eval or exec; return a float", "assert abs(f('2+3*4')-14)<1e-9; assert abs(f('-(2+3)*2')+10)<1e-9; assert abs(f(' 8 / 4 / 2')-1)<1e-9; assert abs(f('2*-3')+6)<1e-9; assert abs(f('10-2-3')-5)<1e-9"),
("lru_get_put(capacity, ops)", "simulate an LRU cache: ops is a list of ('get', k) or ('put', k, v); return the list of results of the gets (None on a miss); get and put both refresh a key", "assert f(2,[('put',1,1),('put',2,2),('get',1),('put',3,3),('get',2),('get',3),('get',1)])==[1,None,3,1]; assert f(1,[('put',1,1),('put',1,5),('get',1)])==[5]; assert f(2,[('put',1,1),('put',2,2),('put',1,9),('put',3,3),('get',2),('get',1)])==[None,9]"),
("roman(n)", "convert an integer from 1 to 3999 to a Roman numeral; raise ValueError outside this range", "assert f(1994)=='MCMXCIV'; assert f(3999)=='MMMCMXCIX'; assert f(4)=='IV'\nfor b in (0,4000):\n  try: f(b)\n  except ValueError: pass\n  else: raise AssertionError"),
("diff_dicts(a, b)", "recursively compare two nested dicts and return a sorted list of dotted paths (keys are strings) whose values differ or exist on one side only; when both values are dicts report only the differing children", "assert f({'a':1,'b':{'c':2,'d':3}},{'a':1,'b':{'c':5},'e':0})==['b.c','b.d','e']; assert f({},{})==[]; assert f({'a':{}},{'a':1})==['a']; assert f({'a':{'b':1}},{'a':{'b':1}})==[]"),
("spiral(m)", "return the elements of a rectangular matrix (list of rows) in clockwise spiral order from the top left", "assert f([[1,2,3],[4,5,6],[7,8,9]])==[1,2,3,6,9,8,7,4,5]; assert f([[1,2,3,4]])==[1,2,3,4]; assert f([[1],[2],[3]])==[1,2,3]; assert f([])==[]; assert f([[1,2],[3,4],[5,6]])==[1,2,4,6,5,3]"),
("glob_match(pattern, s)", "match a whole string against a pattern where ? is any one character and * is any run of characters, without fnmatch or re; it must be fast for patterns with many stars", "assert f('a*c','abbbc') is True; assert f('a?c','ac') is False; assert f('*','') is True; assert f('*a*b*','xxaYYbz') is True; assert f('a','ab') is False; assert f('*a'*20+'b','a'*200) is False"),
("csv_row(line)", "parse one CSV line into a list of fields, with double-quoted fields that can contain commas and doubled quotes, without the csv module", "assert f('a,b,c')==['a','b','c']; assert f('\"a,b\",c')==['a,b','c']; assert f('\"he said \"\"hi\"\"\",x')==['he said \"hi\"','x']; assert f('')==['']; assert f('a,,')==['a','','']"),
("min_window(s, t)", "return the shortest substring of s that contains all characters of t with multiplicity (the leftmost one on ties), or '' if there is none", "assert f('ADOBECODEBANC','ABC')=='BANC'; assert f('a','aa')==''; assert f('aa','aa')=='aa'; assert f('abab','ab')=='ab'"),
]
OUT, ORDERS, ARMS = sys.argv[1], int(sys.argv[2]), sys.argv[3:]; PORT = 18099; model = sorted(glob.glob(os.path.expanduser('~/.local/share/models/qwen4*/*00001*.gguf')))[0]
def post(path, body):
    r = urllib.request.Request(f'http://localhost:{PORT}{path}', json.dumps(body).encode(), {'Content-Type': 'application/json'}); return json.load(urllib.request.urlopen(r, timeout=600))
def check(text, name, test):
    code = re.findall(r'```(?:python|py)?\n(.*?)```', text, re.S)
    with tempfile.TemporaryDirectory() as d:
        open(d + '/t.py', 'w').write((max(code, key=len) if code else text) + f'\nf = {name}\n{test}\nprint("PASSED-ALL")\n')
        cmd = ['bwrap', '--unshare-all', '--die-with-parent', '--ro-bind', '/usr', '/usr', '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64', '--symlink', 'usr/bin', '/bin', '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp', '--ro-bind', d, '/w', '--chdir', '/tmp', '--clearenv', 'python3', '-I', '/w/t.py']
        try: return 'PASSED-ALL' in subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout
        except subprocess.TimeoutExpired: return False
arms = [(a.split(',')[0], dict(e.split('=', 1) for e in a.split(',')[1:])) for a in ARMS]; rows = []
for order in range(ORDERS):
    for name, env in (arms if order % 2 == 0 else arms[::-1]):
        env = dict(env); x = shlex.split(env.pop('XARGS', '')); log = f"{os.environ.get('LOGDIR', '.')}/tasks-{name}-{order}.log"
        args = [os.environ['BIN'] + '/llama-server', '-m', model, '-fa', 'on', '-t', '8', '-ctk', 'q8_0', '-ctv', 'q8_0', '-np', '1', '-lm', 'none', '--port', str(PORT), '--no-webui', '--jinja', '--spec-type', 'draft-mtp', '--spec-draft-n-max', '3'] + shlex.split(os.environ['BASE']) + x
        with open(log, 'w') as f:
            p = subprocess.Popen(args, env={**os.environ, 'GGML_OP_OFFLOAD_MIN_BATCH': '288', 'LLAMA_UBATCH_MAX': '4096', 'LLAMA_ADMIT': '2', **env}, stdout=f, stderr=f)
            try:
                while True:
                    if p.poll() is not None: sys.exit(f'{name}: exited {p.returncode}, see {log}')
                    try: urllib.request.urlopen(f'http://localhost:{PORT}/health', timeout=2); break
                    except OSError: time.sleep(.2)
                post('/completion', dict(prompt='Hello', n_predict=32, temperature=0, ignore_eos=True))
                for i, (sig, spec, test) in enumerate(T):
                    q = f'Write a Python 3 function `{sig}`: {spec}. Standard library only. Answer with one Python code block containing the function and its imports, no tests and no explanation.'
                    r = post('/v1/chat/completions', dict(messages=[dict(role='user', content=q)], max_tokens=1500, temperature=0, seed=1, cache_prompt=False, reasoning_effort='off')); t = r['timings']
                    rows.append(dict(arm=name, order=order, task=i, ok=check(r['choices'][0]['message'].get('content') or '', sig.split('(')[0], test), ms=t['prompt_ms'] + t['predicted_ms'], n=t['predicted_n'], gms=t['predicted_ms'], dn=t.get('draft_n', 0), da=t.get('draft_n_accepted', 0)))
                    print(json.dumps(rows[-1]), file=open(OUT, 'a'))
            finally: p.terminate(); p.wait()
for name, _ in arms:
    x = [r for r in rows if r['arm'] == name]; s = sum(r['ms'] for r in x)/1e3; ok = sum(r['ok'] for r in x)
    print(f"{name:12} correct {ok}/{len(x)}  {s:6.1f} s  {3600*ok/s:6.0f} correct/h  {sum(r['n'] for r in x)} tokens  {sum(r['gms'] for r in x)/sum(r['n'] for r in x):.2f} ms/tok  accepted {sum(r['da'] for r in x)/max(1,sum(r['dn'] for r in x)):.1%}  failed tasks {sorted({r['task'] for r in x if not r['ok']})}")
