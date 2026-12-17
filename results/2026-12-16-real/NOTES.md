# Moonshot 6 • beyond the synthetic benchmark

See [finding 28](../../docs/findings/28-realistic.md). Qwen4 35B-A3B UD-Q4_K_XL, MTP 3, effort off, A770 16 GB, i9-13900K.

## Provenance

- Started with both trees clean. Model services `llama-qwen4` and `llama-inkling` were inactive and stayed inactive; `llama-gpu-awake` active
  throughout (it acts for busy llama-server processes). No package updates were listed. No system, driver or production change.
  Production stays b13312 `fork-e22e09ea4`; every `deployed` run used that installed binary.
- Fork: fetched upstream tags, backed up the old branch as `alchemist-b13359-backup`, rebased the 28 local commits onto **b13397 (31b1a6119)**, then added
  `61702e739` (lean q8_0 mat-vec stores through the epilogue hook) and `7fee56d3d` (generated epilogues off on Alchemist unless
  `GGML_VK_ALCHEMIST_CODEGEN` is set). `test-backend-ops -b Vulkan0` passed 27306/27306 on the rebased branch before the
  default change (`backend.gz`). The final code, including that change, was tested through `moonshot-fa` (below).
- Research branches in the fork, local only, exported as patches in `patches/`:
  `moonshot-lanes` (two-lane prefill, split callback, `examples/ms28/diag.cpp` with modes state, pp, trace and agree),
  `moonshot-ubatch` (`LLAMA_UBATCH_MAX`, src only), `moonshot-fa` (`GGML_VK_FA_DEQUANT_CACHE`, on top of moonshot-ubatch).
- Desktop activity was not controlled. During the last kernel A/B, desktop programs held about 4 GB of VRAM. Those runs therefore placed
  the experts of layers 4–40 on the CPU, the same placement in both arms.
- Machine Check count 0 at start and after every build.

## Files

| File | What |
|---|---|
| `sysinfo.txt` | environment |
| `regress.sh`, `regress.txt`, `bisect.txt`, `opdiff.py` | Inkling/Qwen4 tg128 for installed, b13338, b13359, fork codegen on/off, forward and reversed; bisection; per-op diff |
| `diag.sh`, `diagcpu.sh` | runner for the fork's `ms28-diag` (Vulkan with the service placement, and CPU). Set `DIAG` to the binary |
| `state-q8-*.txt`, `trace-cuts.txt`, `trace-cpu.txt`, `agree*.txt` | checkpoint restore exactness, batch-cut divergence (Vulkan and CPU), token agreement and NLL |
| `lanes.sh`, `timeline.py`, `lanes-sweep.txt`, `lanes-upload.txt`, `ubatch-sweep.txt` | host/device timelines, two/three lanes, ubatch and upload sweeps |
| `buffers.txt`, `*-uncapped.txt` | compute buffer sizes; the uncapped tables reserved logits for every row and are kept only for the record |
| `serve.py`, `serve-explore.jsonl` | server configurations, cold prefill, extension, decode (single pass) |
| `threshold.py`, `threshold.txt` | extension time versus offload threshold, forward and reversed |
| `ppops.py`, `pp-ops.txt` | prefill kernel time by class at 8K/16K/32K (ubatch 8192) |
| `fa-ab.txt` | prototype A/B at 16K and 32K |
| `candidates.py`, `tasks.py`, `prepare.py`, `synth.py`, `prepared.json` | task selection, task definitions, sandbox and validation, synthetic tasks |
| `repoindex.py`, `recall.py`, `recall*.json` | repository index and retrieval evaluation on 88 other commits |
| `bench.py`, `PLAN.md`, `freeze`, `eval-list` | end-to-end runner, plan and checksums written before the evaluation |
| `eval.jsonl.gz`, `eval-report.txt`, `analyze.py` | all 126 evaluation runs with traces, diffs and hardware samples; the tables |
| `replay.py`, `replay.jsonl.gz`, `replay-report.txt`, `replaysum.py` | identical-work replay |
| `sessions.py`, `sessions.jsonl`, `sessions-report.txt` | persistent-session protocols through the server |
| `backend.gz`, `fa-backend.gz` | full Vulkan backend tests: 27306/27306 on the rebased branch, and 27306/27306 on `moonshot-fa`, which contains the final `alchemist` code |
| `ceiling.sh`, `tg-*.txt`, `ceiling-*.txt` | decode ceiling update |
| `patches/` | fork commits of this session (`alchemist-tail` = the two commits added after the rebase) |
| `pp-*.txt.gz` | raw prefill perf logs |

The recorded prompts (`eval.jsonl.prompts.gz`, 5.5 MB of third-party source) and the cloned repositories are not committed.
`tasks.py` lists each repository's URL and commit; `prepare.py` rebuilds the trees.

## Reproduce

All scripts take the work directory as their first argument or in `MS28`. It holds `repos/`, `trees/`, `hidden/`, `envs/` and the builds
`ubatch/build` (for `bench.py`'s `ubatch` configuration) and the installed server. Use a fresh directory, port 18924 free, no other GPU users.

```bash
W=/path/to/workdir
python3 prepare.py $W                      # clone at the recorded commits, build, validate (needs network once; NPM_DIR=... for npm)
python3 bench.py $W $W/eval.jsonl ubatch "$(cat eval-list)" explore,guided,index
python3 bench.py $W $W/eval.jsonl deployed "$(cat eval-list)" explore,guided,index
python3 analyze.py $W/eval.jsonl
python3 replay.py $W $W/eval.jsonl.prompts.gz $W/replay.jsonl deployed explore deployed,ubatch && python3 replaysum.py $W/replay.jsonl
TOKENS=ids.json python3 sessions.py $W $W/sessions.jsonl deployed,ubatch
MS28=$W TOKENS=ids.json python3 threshold.py 32 400 100000
python3 recall.py $W
```

## Limitations

- One run per step and cell. Agents follow different paths when the arithmetic changes, so per-category numbers (1–8 steps) are anecdotes.
- The harness re-sends an identical prompt after an output is cut off at 4096 tokens, and at temperature 0 it gets the same output back.
  The wall limit is only checked between actions. One step lost 666 s this way.
- The index arm's context budget (5000 tokens) was tuned on two development tasks only.
- Server cold-prefill configurations (`serve-explore.jsonl`) were measured once; the replay is the order-controlled inference comparison.
- The `ubatch` configuration is a research build, not deployed. Deployment is the maintainer's decision.
