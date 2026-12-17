"""Task definitions. Real tasks: the parent of a commit made after the model's training data, without history. `goal` is our own wording.
visible: the upstream test is in the tree (and fails) from the start. Otherwise it is added only for the independent check."""
GH = 'https://github.com/'
PY = '/env/bin/python'
T = {}
def real(name, repo, url, sha, lang, kind, goal, test, check=None, files=(), prep='', visible=False, split='eval'):
    T[name] = dict(name=name, repo=repo, url=GH+url, sha=sha, lang=lang, kind=kind, goal=goal, test=test, check=check or test, files=list(files), prep=prep, visible=visible, split=split)

real('moreit-even', 'moreit', 'more-itertools/more-itertools', 'fbd5513', 'python', 'short edit',
 "`chunked_even(iterable, n)` does not validate n. A negative n raises a confusing error that comes from inside islice, and n=0 raises too, after items of the source iterator were already consumed. It should behave like the sibling functions `chunked`, `ichunked` and `sliced`: with n < 0 raise ValueError('n must be at least 0') without consuming anything from the iterable, with n == 0 yield nothing and consume nothing.",
 PY+' -m unittest -q tests.test_more.ChunkedEvenTests', files=['tests/test_more.py'])
real('nx-smallworld', 'networkx', 'networkx/networkx', 'c2da70b', 'python', 'debugging, cold repository',
 "`nx.navigable_small_world_graph(n)` sometimes returns a graph with self-loops, and the long-range edges it adds seem to go to the wrong nodes. Long-range targets must be drawn from the other nodes with probability proportional to d**-r, never the node itself. Also `nx.navigable_small_world_graph(1)` crashes; it should return a graph with the single node (0, 0) and no edges for any q.",
 PY+' -m pytest -q -x networkx/generators/tests/test_geometric.py', files=['networkx/generators/tests/test_geometric.py'])
real('nx-prefix', 'networkx', 'networkx/networkx', 'b09a78d', 'python', 'feature, cold repository',
 "Add a keyword-only argument `attr_name` (default \"source\") to `nx.prefix_tree(paths)`. It is the name of the node attribute that stores the original path element, also for the root (None) and the nil node (\"NIL\"). With attr_name=None no attribute is stored on any node. Leave `prefix_tree_recursive` as it is. Document the argument in the docstring.",
 PY+' -m pytest -q -x networkx/generators/tests/test_trees.py', files=['networkx/generators/tests/test_trees.py'])
real('sqlfluff-case', 'sqlfluff', 'sqlfluff/sqlfluff', '45f69eaa', 'python', 'debugging, cold repository',
 "Linting Oracle PL/SQL with rule ST02 crashes with `IndexError: list index out of range` on procedural CASE statements, for example\n    CASE\n        WHEN x IS NULL THEN RETURN 'N1';\n    END CASE;\nwith or without an ELSE branch. There the WHEN and ELSE clauses contain statements instead of expressions, so the rule has nothing to simplify and must not report anything. Ordinary CASE expressions must keep their behaviour.",
 PY+' -m pytest -q -x test/rules/yaml_test_cases_test.py -k ST02', files=['test/fixtures/rules/std_rule_cases/ST02.yml'])
real('click-envvar', 'click', 'pallets/click', 'c53d373', 'python', 'multi-place edit',
 "Two problems with `show_envvar=True` on options. (1) When `envvar` is a list or tuple, the error for a missing option prints the repr of the sequence. It should name each variable, quoted and separated by a comma and a space: `Missing option '--units' (env var: 'WEATHER_UNITS', 'UNITS').` A single string keeps its current output. (2) An empty `envvar` ([] or \"\") should behave exactly like no envvar: no `(env var: ...)` in the error, no `[env var: ]` in the help screen, and the automatic variable from `auto_envvar_prefix` is shown in the help if there is one.",
 PY+' -m pytest -q -x tests/test_options.py', files=['tests/test_options.py'])
real('yyjson-replace', 'yyjson', 'ibireme/yyjson', '3a9b7da', 'c', 'debugging, compiled',
 "`yyjson_mut_obj_replace(obj, key, val)` copies the tag and payload of `val` into the old value instead of putting `val` itself into the object. So after replacing a member with an empty array, adding an item to that array through the pointer the caller holds does not change what `yyjson_mut_obj_get` returns (and can corrupt the array). The value passed in must become the member of the object. Keep the order of the members.",
 'cmake --build build --target test_json_mut_val 2>&1 | tail -25 && ./build/test_json_mut_val', files=['test/test_json_mut_val.c'], prep='cmake -S . -B build -DYYJSON_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=Debug')
real('expat-version', 'expat', 'libexpat/libexpat', '7d7975b', 'c', 'debugging, compiled',
 "The parser accepts an XML declaration with an empty version, `<?xml version=''?>`. The specification requires at least one character. It should fail with XML_ERROR_XML_DECL, as it already does for an empty encoding. A test for it, test_xmldecl_empty_version, is in expat/tests/basic_tests.c and fails.",
 'cmake --build build 2>&1 | grep -E "error|warning: unused" ; ./build/tests/runtests 2>&1 | tail -12 && ./build/tests/runtests >/dev/null 2>&1', files=['expat/tests/basic_tests.c'],
 prep='cmake -S expat -B build -DEXPAT_BUILD_DOCS=OFF -DEXPAT_BUILD_FUZZERS=OFF -DEXPAT_BUILD_EXAMPLES=OFF', visible=True)
real('cli11-nan', 'cli11', 'CLIUtils/CLI11', 'fb7eb86', 'c++', 'short edit, compile-heavy',
 "An option checked with `CLI::Range(0.0, 1.0)` accepts `--ratio nan`, and `CLI::PositiveNumber` accepts nan too, because neither comparison reports NaN as out of range. `Range` must reject NaN for floating-point types with the usual validation error, also when its bounds are infinite (inf and -inf stay valid there). It must still compile for types that are not floating point.",
 'cmake --build build --target AppTest 2>&1 | grep -E "error|Error" | head -20 ; cmake --build build --target AppTest >/dev/null 2>&1 && ./build/tests/AppTest 2>&1 | tail -15 && ./build/tests/AppTest >/dev/null 2>&1',
 files=['tests/AppTest.cpp'], prep='cmake -S . -B build -DCLI11_BUILD_EXAMPLES=OFF -DCLI11_BUILD_DOCS=OFF -DCMAKE_BUILD_TYPE=Debug')
real('fmt-index', 'fmt', 'fmtlib/fmt', '330ae37', 'c++', 'debugging, compiled',
 "`fmt::sprintf` accepts positional width and precision arguments such as `%*1$d` and `%.*1$d`. When that index overflows an int, for example `%*99999999999999999999$d`, it is not reported as a missing argument. It must throw format_error \"argument not found\". The test printf_test.overflowing_positional_width_precision in test/printf-test.cc fails.",
 'cmake --build build --target printf-test 2>&1 | grep -E "error" | head -20 ; cmake --build build --target printf-test >/dev/null 2>&1 && ./build/bin/printf-test 2>&1 | tail -15 && ./build/bin/printf-test >/dev/null 2>&1',
 files=['test/printf-test.cc'], prep='cmake -S . -B build -DFMT_DOC=OFF -DCMAKE_BUILD_TYPE=Debug', visible=True)
real('yamlcpp-int8', 'yamlcpp', 'jbeder/yaml-cpp', 'cadd356', 'c++', 'debugging, compiled',
 "`YAML::Node(std::uint8_t{16})` creates a scalar with the raw byte \"\\x10\" instead of \"16\", so dumping and loading it fails with a bad conversion. Nodes made from unsigned char and signed char must hold the integer as text (std::int8_t{-7} gives \"-7\"), since reading them with as<>() already treats both as integers. Plain char keeps its behaviour: Node('a') is \"a\".",
 'cmake --build build 2>&1 | grep -E "error" | head -20 ; cmake --build build >/dev/null 2>&1 && ./build/test/yaml-cpp-tests 2>&1 | tail -12 && ./build/test/yaml-cpp-tests >/dev/null 2>&1',
 files=['test/node/node_test.cpp', 'test/integration/emitter_test.cpp'], prep='cmake -S . -B build -DYAML_CPP_BUILD_TESTS=ON -DYAML_CPP_BUILD_TOOLS=OFF -DCMAKE_BUILD_TYPE=Debug')
real('bytes-sign', 'bytes', 'tokio-rs/bytes', '7930d93', 'rust', 'short edit, compiled',
 "`Buf::try_get_int(nbytes)` and `Buf::try_get_int_le(nbytes)` do not sign-extend when nbytes < 8: reading the three bytes ff ff ff gives 16777215, while `get_int(3)` gives -1. Make the fallible versions return the same values as `get_int` and `get_int_le` (and so `try_get_int_ne`). Errors for missing data must not change.",
 'cargo test --offline -q --test test_buf 2>&1 | tail -25 ; cargo test --offline -q --test test_buf >/dev/null 2>&1', files=['tests/test_buf.rs'], prep='cargo test --offline -q --test test_buf')
real('petgraph-dsatur', 'petgraph', 'petgraph/petgraph', '34e9c96', 'rust', 'short edit, cold repository',
 "`dsatur_coloring` returns 1 as the number of colors for an empty graph. It should return 0, with an empty map.",
 'cargo test --offline -q -p petgraph --test coloring 2>&1 | tail -25 ; cargo test --offline -q -p petgraph --test coloring >/dev/null 2>&1', files=['crates/petgraph/tests/coloring.rs'], prep='cargo test --offline -q -p petgraph --test coloring')
real('itertools-dedup', 'itertools', 'rust-itertools/itertools', '340c8e9', 'rust', 'new implementation, multi-file',
 "Add `Itertools::dedup_by_key(self, key)`: it removes repeated consecutive elements for which the key function returns equal keys and keeps the first of each run, next to the existing `dedup` and `dedup_by`. The key function is `FnMut(&Self::Item) -> K` with `K: PartialEq`. The adaptor type is `DedupByKey`, exported in `structs` like `DedupBy`, lazy, and Clone and Debug like its siblings. The tests in tests/ that use it do not compile yet.",
 'cargo test --offline -q --test test_std --test laziness 2>&1 | grep -vE "^warning" | tail -30 ; cargo test --offline -q --test test_std --test laziness >/dev/null 2>&1',
 check='cargo test --offline -q --test test_std --test laziness --test quick --test specializations dedup',
 files=['tests/test_std.rs', 'tests/laziness.rs', 'tests/quick.rs', 'tests/specializations.rs'], prep='cargo test --offline -q --test test_std --test laziness --test quick --test specializations', visible=True)
real('commander-ipv6', 'commander', 'tj/commander.js', '6320660', 'javascript', 'short edit',
 "When a program runs an executable subcommand, the inspector port in `--inspect` style arguments is incremented for the child. With an IPv6 host that does not happen: `--inspect=[::1]` should become `--inspect=[::1]:9230` and `--inspect=[::1]:100` should become `--inspect=[::1]:101`. The same holds for the -brk, -port and -wait variants. Other forms keep their behaviour.",
 'node --test tests/incrementNodeInspectorPort.test.cjs 2>&1 | grep -vE "duration|^# (suites|cancel|skip|todo)" | tail -30 ; node --test tests/incrementNodeInspectorPort.test.cjs >/dev/null 2>&1', files=['tests/incrementNodeInspectorPort.test.cjs'])
real('hono-path', 'hono', 'honojs/hono', '408dd6b', 'typescript', 'multi-file edit, cold repository',
 "`UnsupportedPathError` takes the route path as its message, and RegExpRouter and TrieRouter callers rely on that to see which route is the problem. LinearRouter and PatternRouter throw it without a path, so the message is empty. Pass the route path exactly as it was given to `add`, in every place where these two routers throw it.",
 './node_modules/.bin/vitest run --config vitest.task.mjs src/router/linear-router src/router/pattern-router 2>&1 | tail -30 ; ./node_modules/.bin/vitest run --config vitest.task.mjs src/router/linear-router src/router/pattern-router >/dev/null 2>&1',
 files=['src/router/linear-router/router.test.ts', 'src/router/pattern-router/router.test.ts'])
real('marked-table', 'marked', 'markedjs/marked', '7781aae', 'typescript', 'debugging',
 "In GFM a table ends at the start of another block. A list that starts with a number other than 1 right after a table (`2. Check stock`), or an empty list item such as `10)`, is wrongly kept as a table row. Any ordered or bullet list marker must end the table. The spec test ordered_list_following_table in test/specs/new fails.",
 'node esbuild.config.js >/dev/null 2>&1 ; node --test --test-reporter=dot test/run-spec-tests.js 2>&1 | tail -40 ; node --test test/run-spec-tests.js >/dev/null 2>&1',
 files=['test/specs/new/ordered_list_following_table.html', 'test/specs/new/ordered_list_following_table.md'], visible=True)
# development tasks, used to build the agent and never reported as results
real('dev-hono', 'hono', 'honojs/hono', '528c479', 'typescript', 'short edit', "`replaceUrlParam` in the client builds a RegExp from the parameter name without escaping it, so names like `a(` throw and `a.b` matches `/:axb`. Treat the name literally.",
 './node_modules/.bin/vitest run --config vitest.task.mjs src/client/utils.test.ts 2>&1 | tail -30 ; ./node_modules/.bin/vitest run --config vitest.task.mjs src/client/utils.test.ts >/dev/null 2>&1', files=['src/client/utils.test.ts'], split='dev')
real('dev-moreit', 'moreit', 'more-itertools/more-itertools', 'c629214', 'python', 'debugging', "`numeric_range` objects longer than sys.maxsize cannot be compared or hashed: both raise OverflowError. Fix equality and hashing for them.",
 PY+' -m unittest -q tests.test_more.NumericRangeTests', files=['tests/test_more.py'], split='dev')
real('dev-yaml', 'yamlcpp', 'jbeder/yaml-cpp', '8eb618e', 'c++', 'debugging', "`YAML::DecodeBase64` rejects valid input when whitespace separates the two padding characters at the end (\"Zg= =\").",
 'cmake --build build 2>&1 | grep -E "error" | head -20 ; cmake --build build >/dev/null 2>&1 && ./build/test/yaml-cpp-tests 2>&1 | tail -12 && ./build/test/yaml-cpp-tests >/dev/null 2>&1', files=['test/binary_test.cpp'],
 prep='cmake -S . -B build -DYAML_CPP_BUILD_TESTS=ON -DYAML_CPP_BUILD_TOOLS=OFF -DCMAKE_BUILD_TYPE=Debug', split='dev')

# Their test runner needs a package that the pinned install does not export. Excluded before any model saw a task.
for k in ('hono-path', 'dev-hono'): T.pop(k)
