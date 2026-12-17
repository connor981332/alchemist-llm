# Evaluation plan, written before any evaluation task was run

Frozen: `bench.py`, `repoindex.py`, `tasks.py`, `synth.py` (checksums in `freeze`). Tuned only on `dev-moreit`, `dev-yaml` and on retrieval for
other commits (`recall.py`). No changes to agents, prompts, budgets or inference settings after this point; a changed runner means a new full run.

- **Tasks:** 15 real (parents of commits from July to December 2026, our wording, upstream tests as the independent check) and 4 synthetic
  (one of them three consecutive changes): 21 steps. Python, C, C++, Rust, JavaScript, TypeScript. 4 to 6935 files.
- **Matrix:** inference `deployed` (installed build, service settings) and `ubatch` (fork on b13397, ubatch grows up to 8192 while the context is short,
  extensions under 1024 tokens keep their experts on the CPU) x agents `explore`, `guided`, `index`.
- **Same for all:** weights, quantization, effort off, temperature 0, 20 actions, 4096 tokens per action, 600 s, tools, sandbox, loop and commit rules.
- **Primary comparison:** `ubatch`+`index` against `deployed`+`explore`: independently correct steps per hour of total wall time, failures included.
  2x is reached only if the ratio is at least 2 and the number of correct steps is not lower.
- **Secondary:** paired speedup on steps that both solve (geometric mean, and per category); time to first valid edit; false completions
  (reported done, independent check fails); the same ratios for inference alone and representation alone.
- **Transparent inference gain:** replay of the recorded requests of `deployed`+`explore` with the same prompts and output lengths on both configurations,
  because agents take different paths when the arithmetic differs.
- **Categories:** short edit; debugging; new implementation or feature; multi-file; consecutive changes; cold repository (over 500 files); compiled.
