"""Persistent repository index for a coding agent. Standard library only.

Index(root, cache) keeps one record per distinct file content (sha256), so a changed file costs one parse and a
renamed or restored one costs nothing. refresh() compares size and mtime_ns, then content. All queries call it first.
select(goal, budget) returns source fragments for a prompt. Nothing here decides correctness: the agent can always
list, search and read the live tree, and edits are checked against the live tree by the caller.
"""
import ast, bisect, hashlib, json, math, os, re, sqlite3, time, warnings
from collections import Counter, defaultdict
from pathlib import Path

SKIP = {'.git', 'node_modules', 'target', 'build', '__pycache__', '.venv', 'dist', '.tox', '.mypy_cache', '.agent'}
LANG = {'.py': 'py', '.pyi': 'py', '.c': 'c', '.h': 'c', '.cc': 'c', '.cpp': 'c', '.hpp': 'c', '.cxx': 'c', '.hh': 'c', '.inc': 'c', '.in': 'txt',
        '.rs': 'rs', '.js': 'js', '.mjs': 'js', '.cjs': 'js', '.jsx': 'js', '.ts': 'js', '.tsx': 'js', '.mts': 'js'}
TEXT = {'.md', '.txt', '.toml', '.json', '.yaml', '.yml', '.cfg', '.ini', '.cmake', '.mk', '.rst', '.sh', '.def', '.tmpl', '.sql', '.tsv', '.csv'}
WORD = re.compile(r'[A-Za-z_$][\w$]*')
STOP = set('''the a an and or of to in for is are be it its this that with as on by from at not if when must should only all any
 return returns def class fn let const int void self none true false new use using static struct public private import include
 function var type pub mut impl else while do end error test tests assert file code add fix make support value values'''.split())
KEYWORDS = set('if for while switch return sizeof catch else do new delete throw match loop unsafe async await function typeof in of case defined'.split())


def subwords(name):
    parts = re.findall(r'[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+', name)
    return [p.lower() for p in parts]


def terms(text):
    out = []
    for w in WORD.findall(text):
        low = w.lower()
        if low not in STOP and len(low) > 1:
            out.append(low)
        sub = subwords(w)
        if len(sub) > 1:
            out += [s for s in sub if s not in STOP and len(s) > 1]
    return out


def mask(s, lang):
    """Same length as s with comments and string contents blanked, newlines kept."""
    out = list(s)
    i, n = 0, len(s)
    def blank(a, b):
        for k in range(a, min(b, n)):
            if out[k] != '\n': out[k] = ' '
    while i < n:
        c = s[i]
        two = s[i:i+2]
        if two == '//':
            j = s.find('\n', i); j = n if j < 0 else j
            blank(i, j); i = j
        elif two == '/*':
            j = s.find('*/', i+2); j = n if j < 0 else j+2
            blank(i, j); i = j
        elif c == '"' or (c == '`' and lang == 'js') or (c == "'" and lang != 'rs'):
            j = i+1
            while j < n and s[j] != c:
                if s[j] == '\\': j += 1
                elif s[j] == '\n' and c != '`' and lang != 'rs': break
                j += 1
            blank(i+1, j); i = j+1
        elif c == "'" and lang == 'rs':
            m = re.compile(r"'(\\.[^']*|[^\\'])'").match(s, i)
            if m: blank(i+1, m.end()-1); i = m.end()
            else: i += 1
        else:
            i += 1
    return ''.join(out)


DEFS = {
    'c': [re.compile(r'^[ \t]*#[ \t]*define[ \t]+(\w+)(?:[^\n]*\\\n)*[^\n]*', re.M)],      # the rest: c_blocks
    'rs': [re.compile(r'^[ \t]*(?:pub(?:\([^)]*\))?\s+)?(struct|enum|trait|union|mod|macro_rules!)\s+(\w+)[^;{]*\{', re.M),
           re.compile(r'^[ \t]*(impl)\b([^{;]*)\{', re.M),
           re.compile(r'^[ \t]*(?:pub(?:\([^)]*\))?\s+)?(?:default\s+)?(?:const\s+)?(?:async\s+)?(?:unsafe\s+)?(?:extern\s+"[^"]*"\s+)?(fn)\s+(\w+)[^;{]*\{', re.M),
           re.compile(r'^[ \t]*(?:pub(?:\([^)]*\))?\s+)?(const|static|type)\s+(?:mut\s+)?(\w+)[^;]*;', re.M)],
    'js': [re.compile(r'^[ \t]*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?(class|interface|enum)\s+([\w$]+)[^{;]*\{', re.M),
           re.compile(r'^[ \t]*(?:export\s+)?(?:default\s+)?(?:async\s+)?(function)\s*\*?\s*([\w$]+)[^{;]*\{', re.M),
           re.compile(r'^[ \t]*(?:export\s+)?(const|let|var|type)\s+([\w$]+)\s*(?::[^=\n]+)?=', re.M),
           re.compile(r'^[ \t]+(?:(?:public|private|protected|static|async|get|set|readonly)\s+)*(\*?)([\w$#]+)\s*\([^;{}]*\)\s*(?::[^{;]+)?\{', re.M)],
}
IMPORT = {
    'c': re.compile(r'^[ \t]*#[ \t]*include[ \t]*["<]([^">]+)[">]', re.M),
    'rs': re.compile(r'^[ \t]*(?:pub(?:\([^)]*\))?\s+)?(?:use\s+((?:crate|super|self)[\w:]*)|mod\s+(\w+)\s*;)', re.M),
    'js': re.compile(r'''(?:from|import|require\s*\(|import\s*\()\s*['"]([^'"]+)['"]'''),
}


C_TYPE = re.compile(r'\b(struct|class|union|enum|namespace)\s+(?:class\s+|struct\s+)?(?:[A-Z][A-Z0-9_]+\s+)?(\w+)[^(]*$|\b(struct|class|union|enum)\b')
C_CALL = re.compile(r'((?:\w+::)*~?\w+|operator\s*[^\s\w(]+)\s*\(')
C_TAIL = re.compile(r'^\s*(?:const|noexcept|override|final|mutable|volatile|[A-Z_]+|->|:|$)')

def c_blocks(m):
    """(name, kind, start, end) of types, namespaces and functions in masked C or C++, in one pass: the text between the last ; { } and a { names the block."""
    # preprocessor lines would join the header of the next block
    m = re.sub(r'^[ \t]*#(?:[^\n]*\\\n)*[^\n]*', lambda k: re.sub(r'[^\n]', ' ', k.group()), m, flags=re.M)
    out, stack, last = [], [], 0
    for k in re.finditer(r'[{};]', m):
        c, i = k.group(), k.start()
        if c == '{':
            head = m[max(last, i-1500):i]
            at = i-len(head)+len(head)-len(head.lstrip())
            name = kind = None
            inside = any(x and x[1] == 'def' for x in stack)
            if not inside and head.strip() and not head.rstrip().endswith(('=', ',', '(')):
                t = C_TYPE.search(head)
                calls = [x for x in C_CALL.finditer(head) if x[1] not in KEYWORDS and not re.match(r'(__attribute__|decltype|noexcept|alignas|template)$', x[1])]
                if t and t[2] and not (calls and ')' in head[t.end():]): name, kind = t[2], t[1]
                elif calls and ')' in head:
                    f = calls[0]
                    for x in calls:             # MACRO(api) type name(args): the last call at depth 0 before the body or the initializer list
                        before = head[:x.start()]
                        if before.count('(') == before.count(')') and not re.search(r'(?<!:):(?!:)', before): f = x
                    name, kind = f[1].strip(), 'def'
                elif re.fullmatch(r'\s*(?:extern\s*"\s*"|(?:inline\s+)?namespace)\s*', head): name, kind = '', 'namespace'
            stack.append((name, kind, at) if name is not None else None)
            last = i+1
        elif c == '}':
            x = stack.pop() if stack else None
            if x and x[0]: out.append((x[0], x[1], x[2], i+1))
            last = i+1
        else:
            if not m[last:i].count('(') > m[last:i].count(')'): last = i+1
    return out


def close(m, i):
    """Offset after the brace that closes the one at i, in masked text."""
    depth = 0
    for k in re.compile(r'[{}]').finditer(m, i):
        depth += 1 if k.group() == '{' else -1
        if depth == 0: return k.end()
    return len(m)


def parse(s, lang):
    """symbols [name, kind, first line, last line (1-based, inclusive), parent], imports, string literals."""
    syms, imps = [], []
    if lang == 'py':
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            tree = ast.parse(s)
        def walk(node, parent):
            for n in ast.iter_child_nodes(node):
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    first = min([n.lineno]+[d.lineno for d in n.decorator_list])
                    bases = [ast.unparse(b) for b in n.bases] if isinstance(n, ast.ClassDef) else []
                    syms.append([n.name, 'class' if bases or isinstance(n, ast.ClassDef) else 'def', first, n.end_lineno, parent])
                    imps.extend(['base:'+b for b in bases])
                    walk(n, n.name)
                elif isinstance(n, (ast.Assign, ast.AnnAssign)) and node is tree:
                    for t in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                        if isinstance(t, ast.Name): syms.append([t.id, 'const', n.lineno, n.end_lineno, ''])
                elif isinstance(n, ast.Import):
                    imps.extend(a.name for a in n.names)
                elif isinstance(n, ast.ImportFrom):
                    base = '.'*n.level+(n.module or '')
                    imps.append(base)
                    imps.extend(base+('' if base.endswith('.') else '.')+a.name for a in n.names)
                else:
                    walk(n, parent)
        walk(tree, '')
    elif lang in DEFS:
        m = mask(s, lang)
        starts = [0]+[k.end() for k in re.finditer('\n', s)]
        line = lambda off: bisect.bisect_right(starts, off)
        found = {}
        if lang == 'c':
            for name, kind, a, b in c_blocks(m): found.setdefault((line(a), name), [name, kind, line(a), line(b-1), ''])
        for pat in DEFS[lang]:
            for k in pat.finditer(m):
                g = k.groups()
                kind, name = (g[0] or 'def', g[1]) if len(g) == 2 else ('macro', g[0])
                name = (name or '').strip()
                if not name or name in KEYWORDS: continue
                a = k.start()+len(k.group())-len(k.group().lstrip())
                if k.group().endswith('{'):
                    b = close(m, k.end()-1)
                    if b < len(m) and m[b:b+1] == ';': b += 1
                elif kind == 'macro' or lang == 'rs':
                    b = k.end()
                else:
                    e = k.end(); depth = 0; b = len(m)
                    for q in re.compile(r'[{}()\[\];\n]').finditer(m, e):
                        c = q.group()
                        if c in '{([': depth += 1
                        elif c in '})]': depth -= 1
                        elif depth <= 0 and (c == ';' or (c == '\n' and q.start() > e+1)): b = q.start(); break
                found.setdefault((line(a), name), [name, kind, line(a), line(max(a, b-1)), ''])
        syms = sorted(found.values(), key=lambda x: (x[2], -x[3]))
        stack = []
        for x in syms:
            while stack and stack[-1][3] < x[2]: stack.pop()
            if stack and stack[-1][1] != 'namespace': x[4] = stack[-1][0]
            stack.append(x)
        for k in IMPORT[lang].finditer(s): imps.append(next(g for g in k.groups() if g))
    strings = sorted({x for x in re.findall(r'''["']([\w./:-]{3,60})["']''', s)})[:400]
    return syms, sorted(set(imps)), strings


class Index:
    def __init__(self, root, cache):
        self.root = Path(root)
        self.db = sqlite3.connect(cache)
        self.db.execute('create table if not exists content(hash text primary key, record text)')
        self.db.execute('create table if not exists files(path text primary key, size int, mtime int, hash text)')
        self.files = {}      # path -> hash
        self.rec = {}        # hash -> record
        self.stats = {}
        self.seen = {p: (s, m, h) for p, s, m, h in self.db.execute('select * from files')}
        self.dirty = True

    def text(self, path):
        return (self.root/path).read_text(errors='replace')

    def refresh(self):
        t = time.monotonic()
        files, parsed, read = {}, 0, 0
        new = []
        for d, dirs, names in os.walk(self.root):
            dirs[:] = sorted(x for x in dirs if x not in SKIP)
            for name in names:
                suffix = os.path.splitext(name)[1]
                if not (suffix in LANG or suffix in TEXT or name in ('Makefile', 'CMakeLists.txt', 'Dockerfile')): continue
                p = os.path.join(d, name)
                try: st = os.stat(p)
                except OSError: continue
                rel = os.path.relpath(p, self.root)
                if st.st_size > (3000000 if suffix in LANG and suffix not in ('.json', '.in', '.inc') else 400000): continue
                old = self.seen.get(rel)
                if old and old[0] == st.st_size and old[1] == st.st_mtime_ns:
                    files[rel] = old[2]
                    continue
                data = open(p, 'rb').read(); read += 1
                h = hashlib.sha256(suffix.encode()+data).hexdigest()
                files[rel] = h
                self.seen[rel] = (st.st_size, st.st_mtime_ns, h)
                new.append((rel, st.st_size, st.st_mtime_ns, h))
                if h in self.rec or self.db.execute('select 1 from content where hash=?', (h,)).fetchone(): continue
                s = data.decode(errors='replace')
                lang = LANG.get(suffix, 'txt')
                try: syms, imps, strings = parse(s, lang)
                except (SyntaxError, ValueError, RecursionError): syms, imps, strings = [], [], []
                lines = s.splitlines()
                words = Counter(terms(s))
                body = []
                for x in syms:
                    body.append(dict(Counter(WORD.findall('\n'.join(lines[x[2]-1:x[3]])))) if x[1] != 'namespace' else {})
                r = dict(lang=lang, n=len(lines), syms=syms, imps=imps, strings=strings, words=dict(words), body=body)
                self.rec[h] = r
                self.db.execute('insert or replace into content values(?,?)', (h, json.dumps(r)))
                parsed += 1
        gone = set(self.seen)-set(files)
        for p in gone: del self.seen[p]
        if new or gone:
            self.db.executemany('insert or replace into files values(?,?,?,?)', new)
            self.db.executemany('delete from files where path=?', [(p,) for p in gone])
            self.db.commit()
        missing = set(files.values())-set(self.rec)
        if missing:
            for h, r in self.db.execute('select * from content'):
                if h in missing: self.rec[h] = json.loads(r)
        if files != self.files:
            self.files = files
            self.link()
        self.stats = dict(files=len(files), read=read, parsed=parsed, gone=len(gone), seconds=time.monotonic()-t)
        return self.stats

    def link(self):
        self.defs = defaultdict(list)     # name -> [(path, symbol index)]
        self.df = Counter()
        self.users = defaultdict(set)     # identifier -> paths
        for p, h in self.files.items():
            r = self.rec[h]
            for i, x in enumerate(r['syms']): self.defs[x[0].split('::')[-1]].append((p, i))
            self.df.update(r['words'].keys())
            for b in r['body']:
                for w in b: self.users[w].add(p)
        self.avg = sum(sum(self.rec[h]['words'].values()) for h in self.files.values())/max(1, len(self.files))
        self.imports = {p: self.resolve(p) for p in self.files}
        self.importers = defaultdict(set)
        for p, qs in self.imports.items():
            for q in qs: self.importers[q].add(p)

    def resolve(self, p):
        """Files that p names: imports, and string literals that are a path or module of the tree (dynamic imports)."""
        r = self.rec[self.files[p]]
        out = set()
        here = os.path.dirname(p)
        if not hasattr(self, '_tails') or self._tails[0] is not self.files:
            tails = defaultdict(set)
            for q in self.files:
                stem = os.path.splitext(q)[0]
                for key in (q, stem):
                    parts = key.split('/')
                    for k in range(len(parts)): tails['/'.join(parts[k:])].add(q)
                if stem.endswith(('/__init__', '/index', '/mod')): 
                    parts = stem.split('/')[:-1]
                    for k in range(len(parts)): tails['/'.join(parts[k:])].add(q)
            self._tails = (self.files, tails)
        tails = self._tails[1]
        def near(c):
            c = sorted(c, key=lambda q: (-len(os.path.commonprefix([q, p])), len(q)))
            return c[:1]
        for x in r['imps']:
            if x.startswith('base:'): continue
            if r['lang'] == 'py':
                dots = len(x)-len(x.lstrip('.'))
                key = x.lstrip('.').replace('.', '/')
                if dots:
                    base = here
                    for _ in range(dots-1): base = os.path.dirname(base)
                    key = os.path.normpath(os.path.join(base, key)) if key else base
                    for c in (key+'.py', key+'/__init__.py'):
                        if c in self.files: out.add(c)
                else: out.update(near(q for q in tails.get(key, ()) if q.endswith('.py')))
            elif r['lang'] == 'rs':
                key = re.sub(r'^(crate|self|super)(::|$)', '', x).replace('::', '/')
                while key:
                    c = [q for q in tails.get(key, ()) if q.endswith('.rs')]
                    if c: out.update(near(c)); break
                    key = key.rpartition('/')[0]
            elif x.startswith('.'):
                key = os.path.normpath(os.path.join(here, x))
                for c in (key, key+'.ts', key+'.js', key+'.mjs', key+'/index.js', key+'/index.ts', re.sub(r'\.js$', '.ts', key)):
                    if c in self.files: out.add(c); break
            else: out.update(near(tails.get(x, ())))
        for x in r['strings']:
            for key in {x, x.replace('.', '/')}:
                if '/' in key or '.' in x:
                    c = tails.get(os.path.normpath(key), ())
                    if 0 < len(c) <= 2: out.update(c)
        out.discard(p)
        return out

    # ---- queries

    def score(self, goal):
        """BM25 over files plus exact symbol and path evidence."""
        q = Counter(terms(goal))
        n = len(self.files)
        named = set(WORD.findall(goal))
        out = {}
        for p, h in self.files.items():
            w = self.rec[h]['words']
            size = sum(w.values())
            s = 0.0
            for t in q:
                f = w.get(t, 0)
                if f: s += math.log(1+(n-self.df[t]+.5)/(self.df[t]+.5))*f*2.2/(f+1.2*(.25+.75*size/self.avg))
            stem = set(terms(os.path.splitext(p)[0].replace('/', ' ').replace('-', ' ')))
            s += 1.5*sum(math.log(1+n/(1+self.df[t])) for t in stem & set(q))
            if p in goal: s += 60
            elif os.path.basename(p) in goal: s += 30
            for x in self.rec[h]['syms']:
                name = x[0].split('::')[-1]
                if name in named and len(name) > 2: s += (12 if x[1] != 'const' else 6)/math.sqrt(len(self.defs[name]))
            if s: out[p] = s
        return out

    def is_test(self, p):
        return bool(re.search(r'(^|/)(tests?|__tests__|spec|testing)(/|$)|(^|/)test_|_test\.|\.(test|spec)\.', p))

    def find(self, name, limit=6):
        """Definitions and users of a symbol."""
        self.refresh()
        out = []
        for p, i in sorted(self.defs.get(name.split('.')[-1].split('::')[-1], []), key=lambda x: (self.is_test(x[0]), x[0]))[:limit]:
            x = self.rec[self.files[p]]['syms'][i]
            out.append([p, x[1], x[2], x[3], x[4]])
        users = []
        for p in sorted(self.users.get(name.split('.')[-1].split('::')[-1], ())):
            r = self.rec[self.files[p]]
            for x, b in zip(r['syms'], r['body']):
                if name in b and x[0] != name and x[1] not in ('class', 'impl', 'mod', 'struct'): users.append(f'{p}:{x[2]} {x[0]}')
        return dict(definitions=out, users=users[:25], more_users=max(0, len(users)-25))

    def select(self, goal, budget=9000, keep=(), parts=('lexical', 'callees', 'callers', 'tests', 'imports', 'windows')):
        """[(path, [(first, last)], total lines)], in stable path order. budget is in approximate tokens."""
        self.refresh()
        scores = self.score(goal)
        order = sorted(scores, key=lambda p: (-scores[p], p))
        code = [p for p in order if not self.is_test(p) and self.rec[self.files[p]]['lang'] != 'txt']
        named = set(WORD.findall(goal)) | {w for x in re.findall(r'[\w./-]+', goal) for w in [x]}
        q = Counter(terms(goal))
        want = {}        # (path, symbol index) -> priority
        seeds = []
        top = scores[code[0]] if code else 0
        for rank, p in enumerate(code[:8]):
            if scores[p] < .35*top: break
            r = self.rec[self.files[p]]
            ranked = []
            for i, (x, b) in enumerate(zip(r['syms'], r['body'])):
                if x[1] in ('namespace',): continue
                name = x[0].split('::')[-1]
                low = Counter()
                for w, f in b.items():
                    for t in terms(w): low[t] += f
                s = sum(math.log(1+len(self.files)/(1+self.df[t]))*f/(f+1+.02*sum(b.values())) for t in q if (f := low.get(t, 0)))
                s += sum(3*math.log(1+len(self.files)/(1+self.df[t])) for t in set(terms(name)) & set(q))
                if name in named: s += 25
                if s: ranked.append((s*scores[p]/top, -(x[3]-x[2]), i))
            for s, _, i in sorted(ranked, reverse=True)[:6]: seeds.append((s, p, i))
        seeds.sort(key=lambda x: (-x[0], x[1], x[2]))
        for k, (s, p, i) in enumerate(seeds[:12]): want[p, i] = 100-4*k
        if 'windows' in parts:                # the densest places of the best files, wherever the symbols begin and end
            found = []
            for p in code[:4]:
                if scores[p] >= .35*top: found += [(s*scores[p]/top, p, a, b) for s, a, b in self.windows(p, q, 1, None)[:4]]
            for k, (s, p, a, b) in enumerate(sorted(found, key=lambda x: (-x[0], x[1], x[2]))[:5]): want[p, (a, b)] = 97-6*k
        base = [x for x in want.items() if isinstance(x[0][1], int)]
        for (p, i), pri in base[:6]:
            r = self.rec[self.files[p]]
            if 'callees' in parts:
                reach = {p} | self.imports[p]
                for w in r['body'][i]:
                    for q2, j in self.defs.get(w, []):
                        if q2 in reach and (q2, j) not in want and len(self.defs[w]) <= 12: want[q2, j] = pri-35
            if 'callers' in parts:
                name = r['syms'][i][0].split('::')[-1]
                if len(name) > 2:
                    for q2 in sorted(self.users.get(name, ())):
                        if self.is_test(q2) or (q2 != p and p not in self.imports[q2] and len(self.defs[name]) > 1): continue
                        r2 = self.rec[self.files[q2]]
                        for j, (x, b) in enumerate(zip(r2['syms'], r2['body'])):
                            if name in b and (q2, j) != (p, i) and x[1] not in ('class', 'impl', 'mod', 'namespace', 'struct'): want.setdefault((q2, j), pri-45)
        if 'tests' in parts:
            names = {self.rec[self.files[p]]['syms'][i][0].split('::')[-1] for (p, i), _ in base[:6]}
            tests = []
            for p in self.files:
                if not self.is_test(p): continue
                r = self.rec[self.files[p]]
                for j, (x, b) in enumerate(zip(r['syms'], r['body'])):
                    hit = len(names & set(b))
                    if hit and x[1] not in ('class', 'mod', 'namespace', 'struct', 'impl', 'const'): tests.append((hit+scores.get(p, 0)/(top or 1), -(x[3]-x[2]), p, j))
            for k, (_, _, p, j) in enumerate(sorted(tests, reverse=True)[:3]): want.setdefault((p, j), 50-5*k)
        spans = defaultdict(list)
        used = 0
        cost = lambda p, a, b: sum(len(l)+1 for l in self.lines(p)[a-1:b])/3.3+4
        def put(p, a, b):
            nonlocal used
            have = spans[p]
            if any(x <= a and b <= y for x, y in have): return True
            c = cost(p, a, b)
            if used+c > budget:
                if not have: del spans[p]
                return False
            used += c
            have.append((a, b))
            return True
        for p in keep:
            if p in self.files: put(p, 1, self.rec[self.files[p]]['n'])
        for (p, i), pri in sorted(want.items(), key=lambda x: (-x[1], x[0][0], str(x[0][1]))):
            r = self.rec[self.files[p]]
            x = r['syms'][i] if isinstance(i, int) else [None, None, *i]
            if p not in spans and r['n'] <= 120:       # a small file is cheaper to show whole than to explain
                if put(p, 1, r['n']): continue
            a, b = x[2], x[3]
            if b-a > 160:                              # a class or a huge function: its first lines and its densest place
                w = self.windows(p, q, a, b)
                put(p, a, a+12)
                if w and w[0][0] > 0: a, b = w[0][1:]
                else: b = a+60
            if put(p, a, b) and 'imports' in parts and p in spans:
                head = self.header(p)
                if head: put(p, 1, head)
        out = []
        for p in sorted(spans):
            merged = []
            for a, b in sorted(spans[p]):
                if merged and a <= merged[-1][1]+4: merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
                else: merged.append((a, b))
            out.append((p, merged, self.rec[self.files[p]]['n']))
        return out

    def windows(self, p, q, a, b, size=44):
        """[(score, first, last)], best first, not overlapping: lines a..b of p by the rare goal terms they contain."""
        ls = self.lines(p)
        b = min(b or len(ls), len(ls))
        n = len(self.files)
        weight = {t: math.log(1+n/(1+self.df[t])) for t in q}
        hits = [(k, {t for t in terms(ls[k-1]) if t in weight}) for k in range(a, b+1)]
        hits = [(k, t) for k, t in hits if t]
        out = []
        for k0 in range(a, max(a+1, b-size//2), size//2):
            c = Counter(t for k, ts in hits if k0 <= k < k0+size for t in ts)
            if c: out.append((sum(weight[t]*f/(f+.6) for t, f in c.items()), k0, min(b, k0+size-1)))
        best = []
        for x in sorted(out, key=lambda x: (-x[0], x[1])):
            if all(x[2] < y[1] or x[1] > y[2] for y in best): best.append(x)
            if len(best) == 6: break
        return best

    def lines(self, p):
        h = self.files[p]
        if not hasattr(self, '_lines'): self._lines = {}
        if h not in self._lines: self._lines[h] = self.text(p).splitlines()
        return self._lines[h]

    def header(self, p):
        """Last line of the imports at the top of a file (capped)."""
        last = 0
        for k, l in enumerate(self.lines(p)[:80], 1):
            if re.match(r'\s*(import|from|use|mod|pub mod|pub use|#\s*include|const .*require|export .* from)\b', l): last = k
        return last

    def map(self, limit=60):
        """Directories with file counts, stable across tasks."""
        self.refresh()
        c = Counter(os.path.dirname(p) or '.' for p in self.files)
        rows = [f'{d}/ {n}' for d, n in sorted(c.items())]
        if len(rows) > limit:
            c2 = Counter('/'.join((os.path.dirname(p) or '.').split('/')[:2]) for p in self.files)
            rows = [f'{d}/ {n}' for d, n in sorted(c2.items())][:limit]
        return rows


if __name__ == '__main__':
    import sys, tempfile
    root, goal = sys.argv[1], ' '.join(sys.argv[2:])
    with tempfile.TemporaryDirectory() as tmp:
        ix = Index(root, tmp+'/i.db')
        print(ix.refresh()); print(ix.refresh())
        t = time.monotonic(); sel = ix.select(goal); print('select', round(time.monotonic()-t, 4))
        for p, sp, n in sel: print(p, sp, n)
