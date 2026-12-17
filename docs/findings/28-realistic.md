# 28. Real repositories: inference 1.24×, no representative 2×

**No representative 2×, and the predeclared comparison regressed.** On 21 held-out steps from
15 real commits in 11 open-source projects (Python, C, C++, Rust, JavaScript, TypeScript) and 4 synthetic
tasks, the combined system (adaptive-ubatch inference + repository index agent) completed 16 steps
in 1558 s. The deployed server with model-directed exploration also completed 16, in 1369 s:
**0.88× correct steps per hour.** A single harness failure (666 s on one step) explains the loss.
The cleanest number is the replay: **the same 252 recorded requests, identical prompts and outputs,
took 1327 s on the deployed server and 1070 s on the research build, 1.24× in both orders.**
Prefill got 1.55× faster. Decode did not change and is now 57% of the time.

[Reproduction, raw data and scripts](../../results/2026-12-16-real/NOTES.md) •
[evaluation plan, written before the runs](../../results/2026-12-16-real/PLAN.md) •
[evaluation tables](../../results/2026-12-16-real/eval-report.txt) •
[replay](../../results/2026-12-16-real/replay-report.txt) •
[sessions](../../results/2026-12-16-real/sessions-report.txt)

## The benchmark

The agents and inference configurations were frozen before any evaluation task was run (`freeze`,
`PLAN.md`). Tasks are the parents of real commits from July to December 2026, with our own wording.
Each one's upstream tests are the independent check, and they are hidden from the model.
Every task was validated before use: the hidden tests fail on the parent and pass with the reference fix.
Repositories have 4 to 6935 files and real build systems (CMake, cargo, npm, pip with compiled dependencies).
Each run uses a fresh `bwrap` sandbox with no network, no git history and no hidden tests.
Two development tasks tuned the harness. They exposed a looping failure: the model repeated an identical read up to 14
times. The fix, applied before freezing and identical for all arms, rejects repeated actions. After ten actions
without an edit, or after a rejected repeat, the grammar allows only an edit.
Budgets: 20 actions, 4096 tokens per action, 600 s, temperature 0.

Arms: `explore` (directory listing and search, the model runs tests), `guided` (tests run after every
edit, session 5's best), `index` (guided + 5000 tokens selected by the repository index + a `find` tool).
Inference: `deployed` (installed b13312 build, service settings) and `ubatch` (fork on b13397, ubatch grows to 8192
while the context is mostly empty, extensions under 1024 tokens keep CPU experts on the CPU). Qwen4 35B-A3B, MTP 3, effort off,
262K context, q8_0 cache. One repetition: at temperature 0 a repeat only measures nondeterminism.

| Configuration | Correct / 21 | False completion | Wall s | Correct / h | Median s | p90 s | First edit, median s | Generated tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| deployed + explore | 16 | 1 | 1369 | 42.1 | 49.2 | 99.3 | 34.1 | 29,063 |
| deployed + guided | **19** | 2 | 1130 | 60.5 | 47.5 | 101.9 | 40.4 | 19,303 |
| deployed + index | 16 | **4** | 953 | 60.5 | 32.2 | 82.7 | 29.1 | 17,475 |
| ubatch + explore | 16 | 2 | 1000 | 57.6 | 42.8 | 96.8 | 26.9 | 21,705 |
| ubatch + guided | 17 | 3 | **914** | **67.0** | 39.2 | 85.1 | 25.8 | 16,324 |
| ubatch + index | 16 | 2 | 1558 | 37.0 | **32.3** | 91.4 | 26.7 | 51,146 |

| Comparison (same 21 steps) | Correct | Correct per hour | Steps both solve: geometric-mean speedup |
|---|---|---:|---:|
| **Primary: deployed+explore → ubatch+index** | 16 → 16 | **0.88×** | 1.41× (12 steps) |
| Inference only, explore agent | 16 → 16 | 1.37× | 1.36× (14) |
| Inference only, guided agent | 19 → 17 | 1.11× | 1.29× (17) |
| Protocol, deployed: explore → guided | 16 → 19 | 1.44× | 1.05× (16) |
| Index vs guided, deployed | 19 → 16 | 1.00× | 1.21× (15) |
| Index vs guided, ubatch | 17 → 16 | 0.55× | 1.04× (14) |
| Best measured: deployed+explore → ubatch+guided | 16 → 17 | **1.59×** | 1.36× (15) |

Read these with care: each cell is one run per step, and agents take different paths when the arithmetic changes.
One step decides the primary result. On the third step of `syn-plugins`, ubatch+index produced an edit cut off by the
4096-token cap. At temperature 0 the identical prompt produced the identical cut-off output 12 times, and the wall budget is only
checked between actions: **666 s, one failure**. Leaving that step out of both arms gives 15 correct in 1337 s versus 16 in 892 s: 1.60×. That is excluded after the fact, so it is not the result.
This defect sits in the shared harness and can hit any arm. It is reported, not repaired after the fact.

- **Index:** fastest median (32 s) and fastest first edit. But it reports completion on wrong
  trees most often (4 with deployed). Its starting context let the model edit before it understood the
  tests. Correctness did not improve in any configuration.
- **Categories:** for deployed+explore → ubatch+guided, C 2.45× (3 steps, one fewer failure), Python 1.45× (8/8 both),
  consecutive synthetic changes 1.52×. Rust and C++ regressed or broke even (yamlcpp went wrong, bytes-sign 31→97 s).
  Regressions exist in every pairing. Categories have 1–8 steps and are listed in `eval-report.txt`, not as claims.
- **Hidden-test failures (false completion):** `syn-schedule` (new implementation, long output) was reported done and wrong in all six cells:
  hidden tests check behaviour that the visible tests do not cover. That is the model's limit, not speed.
- **Hardware during the runs:** 2400 MHz median throughout; any throttle flag (mostly PL2) on 8–18% of samples (max 57% of one index run);
  GPU busy 48–56%, CPU 4.6–7.6%. Peak RSS 34,354 MiB, peak VRAM 14,593 MiB (ubatch) / 13,745 (deployed).

## Inference alone: replay

`replay.py` sends every recorded deployed+explore request again in order, with the output forced by a
grammar to the recorded text. The prompt cache therefore sees exactly the same conversation and both servers do identical work.

| Pass | Server | Prompt tokens evaluated | Prompt s | Generated | Generate s | Total s | MTP accepted |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | deployed | 127,312 | 705.6 | 29,063 | 621.8 | 1327.4 | 21,294/22,740 |
| 2 | ubatch | 127,996 | 456.4 | 29,067 | 614.0 | 1070.4 | 21,282/22,800 |
| 3 | ubatch | 127,996 | 455.3 | 29,067 | 614.3 | 1069.6 | |
| 4 | deployed | 127,312 | 705.1 | 29,063 | 622.3 | 1327.4 | |

All 252 outputs were identical in every pass. By request size, deployed → ubatch prompt seconds were:
under 64 tokens 79.4 → 37.5, 64–255 113.2 → 43.8, 256–1023 245.3 → 166.5, 1024–4095 267.5 → 208.0.
**Most of the gain is on small extensions, from not uploading experts for a few dozen tokens** (`threshold.txt`:
extending a cached 6000-token prompt by 100 tokens takes 1.84 s with threshold 32 and 0.65 s on the CPU; CPU stays faster through
2000 tokens (6.15 versus 7.01 s), uploading wins at 3000 (8.5 versus 9.3 s)). For this workload, even infinitely fast prefill
would give 1327/614 = **2.16×**. Without faster decode, inference cannot deliver much more than 2×.

## Checkpoints are exact, batch cuts are not

Restoring a checkpoint reproduces state, KV cells and all 65/65 logits bitwise, including after four other branches and at
positions 4096, 4095, 1800 and 2040 (`state-q8-*.txt`). The divergence in finding 27 comes from the batch cut instead: prompt cut at P versus P+1
(`trace-cuts.txt`). The CPU backend with an f32 cache reproduces it (`trace-cpu.txt`), so it is not a Vulkan defect. Rounding differences around
1e-7 grow through the hyper-connection norms and near-tied experts. **Correction to finding 27:** its 205-distinct-id snapshot
prompt is degenerate (top-1 agreement 0.85, KL ~1 between cuts). On ordinary code two cuts agree on 0.99 of tokens, KL 3–5e-3, and never
flip a confident (>0.9) prediction (1644/1644, 1497/1497). Prose 0.94. Larger ubatches keep NLL within 0.003 of the reference (`agree*.txt`).

Through the server with MTP (`sessions-report.txt`), checkpoint reuse works for every append-only protocol:

| Protocol (6K / 16K base) | Evaluated tokens | Cached s, deployed | Fresh s, deployed | Cached s, ubatch | Fresh s, ubatch |
|---|---:|---:|---:|---:|---:|
| append 300 tokens | 237 / 304 | 2.28 / 2.45 | 20.8 / 53.1 | 1.08 / 1.34 | 11.5 / 28.2 |
| undo the last turn, send another | 304 | 2.32 / 2.26 | 20.8 / 53.1 | 1.31 / 1.31 | 11.2 / 28.1 |
| undo three of six turns | 304 | 2.27 / 2.30 | 22.8 / 56.5 | 1.27 / 1.36 | 12.8 / 30.3 |
| retry the same prompt | 4 | 0.12 / 0.11 | 18.9 / 52.6 | 0.11 / 0.12 | 10.8 / 27.8 |
| tool result after the model's answer | 201 | 1.98 / 1.97 | 20.6 / 53.1 | 0.98 / 0.99 | 11.2 / 28.5 |
| return after three other conversations | 237 / 304 | 2.29 / 2.45 | 20.8 / 53.1 | 1.11 / 1.32 | 11.3 / 29.1 |
| change 50 tokens in the middle | 6000 / 16000 | 18.9 / 52.7 | 18.9 / 52.8 | 10.9 / 28.4 | 10.9 / 28.7 |
| 30 turns (6K → 14.4K), then one more | 201 | 1.96 | 47.8 | 0.95 | 25.4 |

Fewer than 300 evaluated tokens means the appended text began with tokens the server had already generated. RSS grew from 21.8 to 25.8 GiB
over 30 cases with the default host prompt cache. A change inside the prompt recomputes everything (recurrent layers cannot resume there).
Cached and fresh answers were identical in 9 of 30 cases. Otherwise they first differed after 4–33 generated tokens, at gaps of 0.003–1.5 nats
between the two best candidates. Neither side is wrong: both are valid batch cuts. Bitwise equality with a fresh run is impossible for this model
unless the cut positions are fixed. **Persistent sessions are safe to use. Speed comes from append-only, tool-call-boundary reuse.**

## CPU/GPU concurrency loses to batching

Timeline instrumentation (`LLAMA_LANES_TRACE`, `timeline.py`) separates host submission/CPU expert time from device time.
At 8K with ubatch 1024 and host experts: one lane 23.9 s, host 12.5 s, device 9.6 s, idle 1.9 s. The perfect-overlap bound is about
12.5–13.5 s (1.8×). The two-lane wavefront prototype (`moonshot-lanes`) runs consecutive ubatches on the CPU and GPU concurrently with bitwise identical logits,
state and ids: 8K 17.7–18.1 s (1.33×). At 16K: 48.8 s → two lanes 37.7–38.3, three lanes 35.9–36.5, and two lanes with 16 threads 46–47 (E cores hurt).
**But uploading the experts once per large ubatch beats every lane configuration:** 16K at ubatch 2048 35.4 s (13.2 s of it upload with an idle GPU),
4096 27.8 s, 8192 24.6 s (device 21.2). Overlapping uploads with two lanes saves another 6–10% at 2048/4096. The adaptive ubatch
(`moonshot-ubatch`, `LLAMA_UBATCH_MAX`) grows the ubatch while `ubatch × used cells ≤ n_ubatch × n_ctx`, so with today's model
placement and full 262K context the compute buffer stays at its ub 1024 reservation. Server cold prefill (one pass, `serve-explore.jsonl`) 4K / 16K:
deployed 12.5 / 54.1 s, adaptive 8.5 / 30.1 s, same 8217.6 MiB model placement, same 301-token extension time (1.4 s).

## Prefill kernels

At ubatch 8192 (no MTP), flash attention takes 30% of prefill at 8K, 39% at 16K and 45% at 32K. Per ubatch it saturates at ~6.9 s between 24K and 32K cells
because top-K selects a bounded set of rows. Dense q8_0 (m=12288, k=2048) takes 10–12%, experts ~17%, gated delta ~3%. Prefill ran at 732/663/598 tok/s.
MTP initialization adds ~3.3 s at 16K (not optimized).
The sparse attention reads overlapping row lists from the q8_0 cache, so each cell is gathered and dequantized many times. On Alchemist this
path skipped the existing dequantize-once pass ("Intel Xe1 regresses", PR 25494). Enabling it for row lists (`moonshot-fa`, `GGML_VK_FA_DEQUANT_CACHE`)
gave **+2.4% prefill at 16K (667/672 vs 652/655 tok/s) and +2.4% at 32K (582/592 vs 573), A/B/B/A in one binary.** The full Vulkan backend suite
passed on that build, 27306/27306, which also covers the new codegen default. That is a real but small gain. No kernel larger than 45% of prefill exists, so a single-kernel project cannot double prefill.

## Inkling regression b13338 → b13359

Bisected to 8a57e23d6 (upstream #33830, native fp8 matmul): 38.17 → 37.97 tok/s, −0.55%, spread over many ops (+140 µs of 29.4 ms), no single kernel. The rebased fork on b13397 measured
34.53 with code-generated epilogues on: those epilogues take nodes away from the hand-written fusions (NVFP4 MUL_MAT_ID+MUL etc.). With them off by default on
Alchemist (new fork commit) it measured **40.30 (+5.6% over the installed 38.18)**, identical in both orders. Qwen4 tg128 was 26.1–27.7 for all builds, equal within noise.

## Repository index

`repoindex.py` (stdlib only): content-addressed per-file entries, symbols/boundaries for Python, C/C++, Rust and JS/TS, imports and reverse imports, callers/callees, tests that name a symbol,
BM25 over symbols and line windows, stable ordering, budgeted selection, incremental refresh (0.4 ms for 105 unchanged files). Protections in the runner apply to all arms:
a full read before any whole-file write, hash checks against the version read, anchors that must match exactly once, and stale-file rejection.
On 88 other real commits from 17 repositories, the fraction of changed places inside the selected 9000 tokens was: lexical 0.40, +callees 0.42, +callers 0.47, +tests 0.40,
+line windows 0.55, all 0.58. At 4000 tokens 0.53, at 18000 0.63, and the right file 0.81. Selection 37 ms; cold index 0.1–2.9 s. Weak spots: toml (0), yyjson (0.15), sqlfluff (0.35).
End to end it was faster but not more correct (table above). It did not beat model-directed exploration with guided testing.

## Where the remaining potential is

| Direction | Coverage of a measured turn | Practical ceiling | Effort / risk | Smallest decisive experiment |
|---|---|---|---|---|
| Agent protocol (guided, loop guard, output cap) | all of it, correctness too | 1.4–1.6× + fewer failures | low / low | fix the cut-off-output repeat, rerun the 21 steps twice |
| Small-extension placement (threshold, adaptive ubatch) | prefill, 35–53% of a turn | done: 1.24× on identical work | low / low | deploy after maintainer approval |
| Decode (MTP, mat-vec, dispatch count) | 47–57% of a turn after prefill fixes | 1.3–2× at 28–31% of bandwidth ceiling | high / medium | Qwen4 per-token dispatch time, fork queue (1)–(2) |
| Prefill kernels (attention, dense) | 30–45% of cold prefill | ~1.3× of cold prefill | medium / medium | attention cost per selected row against a dense f16 reference |
| CPU/GPU concurrency | small extensions only | 1.33× at ub 1024, below batching | high / medium | none needed: batching dominates |
| Repository index | first edit, cold repositories | faster median, no correctness gain | medium / medium | index that also selects tests, judged on correctness |
| Persistent sessions | warm turns | already works (≤2.5 s per turn) | low / low | keep turns append-only in the client |
| Speculative verification beyond MTP | decode | 17–20% (finding 24) | high / high | none now |
| Model compiler / native Intel code / new engine | everything | unknown, ≥ kernel ceilings | very high | not justified: no single kernel or barrier is large enough |

Nothing measured justifies an engine. The most effective next step is decode speed plus a sturdier agent. No new engine proof of concept was built.

Decode ceiling (tg64 on the b13397 fork, `ceiling.sh`): Inkling 39.71 / 35.36 / 32.90 tok/s at short / 16K / 32K (33 / 32 / 33% of the 408 GB/s ceiling),
Qwen4 with 20 CPU expert layers 23.54 (± 3.87) / 24.76 / 26.84 (25 / 27 / 31%). The short Qwen4 figure is noisy, and desktop programs held about 4 GB of VRAM at the time.
