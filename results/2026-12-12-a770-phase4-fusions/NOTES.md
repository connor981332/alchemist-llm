# Phase 4: Inkling decode fusions, barrier analysis, xe FA scratch in the memory plan

Written up in [finding 13](../../docs/findings/13-inkling-decode-fusions-and-barriers.md). Fork branch `alchemist`
(connor981332/llama.cpp), rebased from b13171 onto **b13235** this session. No other GPU users during the runs; no
machine-check errors after the builds.

Unless noted: Inkling = `Inkling-2-Mini-UD-IQ3_XXS.gguf -ngl 99 -fa 1`, Qwen4 = `Qwen4-35B-A3B-UD-Q4_K_XL -ngl 99
-ncmoe 20 -fa 1`, both `-ctk q8_0 -ctv q8_0 -t 8`, via `scripts/bench.sh`. A-B-B-A files are named
`<step>-<base|fused>-<model>-p<pass>.llama-bench.txt`, order base fused fused base, `-r 3 -p 0 -n 128` plus
llama-bench's default pp512; each file's `# env:` line holds the temporary switch used for "base" on one binary.

## Rebase (task 0)
- `rebase-old-*`: installed `fork-bf8edb448` (b13171 + our commits). `rebase-new-*`: the same commits rebased on
  b13235 (the two cherry-picks, #33779 and #34092, dropped as already upstream). Neutral: Inkling pp512 ~318 /
  tg128 18.59 both; Qwen4 tg128 ~24.4 both. Full `test-backend-ops -b Vulkan0`: 26383/26383.

## Profile and barrier analysis
- `perf-inkling-tg16-rebased.txt`: `GGML_VK_PERF_LOGGER=1 llama-bench -p 0 -n 16 -r 1` on the rebased fork, before
  any fusion: 5,447 dispatches/token, 69% of GPU time outside the weight matmuls.
- Barriers counted with `GGML_VK_SYNC_LOGGER=1` (one decode graph): 3,387 per token before this session's fusions;
  93% of them guard a true read-after-write dependency, 233 only a write-after-read/write-after-write reuse of memory.
- `barrier-experiment.{txt,patch}`: temporary switches (reverted) at the end of the fusions. Dropping every
  barrier that guards only a WAR/WAW hazard (2,463 -> 2,342 per token) made decode **0.3% slower** (21.53 -> 21.46,
  repeated twice), so nothing changed there. Dropping all dependency barriers (results wrong, timing only) gives
  40.7 t/s: the ceiling of the dependent-dispatch chain at today's kernels, 1.9x the fused decode.

## Fusions, one at a time (task 1)
Each one: fork commit, existing upstream test (the CUDA Inkling 2 fusions of #33060 brought `L2_CLIP`, `SITU`,
`DEPTH_MIX`, `SHORT_CONV`), A-B-B-A with a switch that gates both the fusion and its graph-optimizer protection.

| step (fork commit) | barriers/token | Inkling tg128 | Inkling pp512 | Qwen4 tg128 |
|---|---|---|---|---|
| start (rebased) | 3,387 | 18.59 | 317.5 | 24.4 |
| `clip` MUL -> L2_NORM -> SCALE (`4a13fcd58`) | 3,372 | 18.59 -> 18.65 (+0.3%) | +1.4% | = |
| `situ` activation (`fcd4f1ba7`) | 3,180 | 18.64 -> 19.00 (+1.9%) | +2.6% | = |
| `dmix` depth mix (`c8e6d3528`) | 2,825 | 19.00 -> 20.20 (+6.3%) | +15% | 24.43 -> 24.28 (noise, no mix in Qwen4) |
| `sconv` short conv (`a1f125025`) | 2,463 | 20.23 -> 21.53 (+6.4%) | +0.4% | = |

Cumulative Inkling tg128 **18.59 -> 21.53 t/s (+15.8%)**, pp512 317.5 -> ~381 (+20%). `superseded/`: the first clip
run, whose switch gated the fusion but not the optimizer change (unfair base arm, see the finding).

## xe FA scratch in the memory plan (task 2)
Fork commit `87474f874`: the f16 K/V scratch is reserved in the compute buffer (buffer type allocation size of the
FLASH_ATTN_EXT output) instead of growing `prealloc_x`. Inkling IQ4_XS with the service's arguments (192K, q8_0,
`-ub 2048`, experts of layers 0-5/18-23 on the CPU), measured with the new `scripts/vram_probe.sh` (DRM fdinfo).
- `vram-load-installed-vs-fork.txt`: after load, installed `fork-bf8edb448` 14,764 MiB vs this fork 15,597 MiB.
- `vram-inkling-186k-prompt-fork.txt`: one 186,701-token prompt (cache off, 4 tokens): 206.5 tok/s, peak 15,597 MiB
  = the load figure (no growth), no errors.
- `fit-params-installed-vs-fork.txt`: `llama-fit-params` with no manual placement; the fork puts about one more
  layer's experts on the CPU.
- `vram-placement-options.txt`: VRAM after load and tg128 (IQ4_XS, A-B-B-A) for placement options: +layer 17's experts
  on the CPU 15,047 MiB / -1.2%; +layers 6 and 17 14,499 MiB / -4.2%; 160K context 14,538 MiB; `-ub 1024` 13,957 MiB.
  The device budget next to the desktop is 14,659 MiB.
- `FLASH_ATTN_EXT` tests 6100/6100.

## After the fusions
- `perf-inkling-tg4-fused.txt`: perf logger, Inkling tg4, all four fusions: 3,460 dispatches/token.
- `perf-concurrent-inkling-tg4-fused.txt`: `GGML_VK_PERF_LOGGER_CONCURRENT=1`, time per barrier segment.
- `test-backend-ops-final.txt`: full `test-backend-ops -b Vulkan0` at the final fork commit.

## Fork patches
`fork-patches/`: all fork commits on top of b13235 (`git format-patch b13235..alchemist`, author email replaced);
0001-0004 are the earlier sessions' commits after the rebase, 0005-0009 this session's.

## Deploy
`scripts/install-fork.sh` at `87474f874` -> `fork-87474f874`, `current` points at it. Both services started on it and
answered a short `bench_server.py` request (3K-character prompt, 100 tokens): Inkling 291.6 / 16.8 tok/s, Qwen4
228.1 / 24.4 tok/s (prompt / generation). Left stopped, as found. Machine-check count 0.
