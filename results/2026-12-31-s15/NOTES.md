# Session 15: Inkling split, automatic budget, soak and agent

December 31. Conclusions in [finding 41](../../docs/findings/41-inkling-split-agent.md). A770, kernel 7.3.6-17 (running), Mesa 26.3.1, `sysinfo.txt`.
linux-omarchy 7.3.11-2 is available and deferred. No llama service was active, `llama-gpu-awake` was, Ollama idle without a model. Nothing was stopped. No deployment, fork publication or upstream post.
No machine checks or GPU resets.

| Binary | Commit |
|---|---|
| clean | 7a5ab575f, `alchemist`, rebased onto b13874 (local, backup `alchemist-b13871-backup`) |
| ink | 1a6ba3197, `moonshot-s15` (local): Session 14's commits replayed on b13874 plus three (17 in all). `patches/` |

`moonshot-s14` (aee20f962) and `moonshot-s12` are unchanged. New commits: keeps the storage buffer limit for the split operations, logs allocations, refuses a too large explicit placement before the model is loaded.

Upstream ggml-vulkan since b13852: 621e704f5 (#34984, MoE cache, opt-in, cannot be used together with the split, off in all runs) and 7b4e98e2c (#36405). b13875 and b13876 came out during the session
and touch only SYCL and Jinja: not rebased.

## Reproduce
Set `SCRATCH`, put the binaries in `$SCRATCH/bin-clean` and `bin-ink`, run `mkinputs.py LLAMA_CPP_REPO $SCRATCH/in`. `env.sh` has the arms, `frozen.txt` the settings, `runs/` the exact runs.
- `profile/train.counts` routing counts, from `trace.py` on the calibration prompts of `mkinputs.py` only. `profile/place-count-trim.txt`: Session 14's placement without its 20 least used experts (`trim.py`)
- `mem.py` depth ladder, `refuse.py` oversized budgets, `thresh.py` threshold, `turns.py` held-out turns, `soak.py` mixed load
- `agent/PLAN.md`, `run.py`, `analyze.py`. Tasks and sandbox: `../2026-12-16-real/` with `prepare.py`. `margins.py`, `shifts.py`: replay of the first differences

## Raw files
- `agent.jsonl.gz` the four scored runs, `agent-report.txt` (`analyze.py` on it), `agent-run.txt` log. `agent-unscored.jsonl` the disposable example
- **Diagnostics after scoring:** `diag.jsonl.gz`, `diag-report.txt` neighbour placements (`layers` there is layers-b, `split` is split-b). `agent-diag.txt`, `margins-b.txt`, `margins-ref.txt`, `margins-shifts.txt` replays
- `mem-before.*` 10K, `mem-depth.*` to 194K, `mem-explicit.*` trimmed placement, `depth-need.txt` compute buffer by depth, `refuse-before.txt`, `refuse-after.txt` the fix
- `thresh.*`, `heldout.*`, `heldout63k.*`, `disabled.*`, `qwen.*`, `soak.*`, `base-bench.txt` (old = installed)
- `parity-*`, `kl-*`, `suite-*.gz`: `b1` is the build before the last two commits, `final` the final one

Paths and mail addresses are replaced, in JSON after parsing. Kernel log lines of the soak are left out because they hold network addresses. They had no GPU or machine check line.

## Repeat after the kernel update
`runs/heldout.sh` (10K and 63K), `runs/disabled.sh`, `runs/qwen.sh`, `runs/thresh.sh`, the depth ladder with `mem.py`, `runs/soak.sh`, `runs/agent.sh 47`, and `../2026-12-25-refresh/bench.sh`. Also Session 14's list for the higher ceiling.
Then the deferred tests: suspend, device loss, long stalls.

## Traps
- **Inkling's template has no generation prompt.** With a grammar the model cannot write its own message header. `run.py` appends it. The first unscored example showed this.
- The server evaluates the last 4 prompt tokens as their own batch: a prompt of N tokens gives N-4 and 4.
- The compute buffer shrinks after the first graph and grows with depth. The use after a short prompt says nothing about a full context.
- The agent harness samples the card too rarely and missed the split's peak while loading (it shows 9,057 MiB). Use the 50 ms samples of `ink.py`: 11,875 to 11,910.
- Two greedy repeats of one placement are near copies. To see chance, change the placement slightly.
- Session 12's `agent.jsonl.gz` has 2 of 84 lines broken by redacting the text instead of the parsed JSON.
