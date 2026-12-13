# Phase 4 continued: the remaining Inkling decode fusions, SIMD16 reductions on ANV, the phase 5 measurement

Written up in [finding 14](../../docs/findings/14-inkling-fusions-simd16-and-megakernel-measure.md). Fork branch `alchemist`
(connor981332/llama.cpp) on b13235 (no newer upstream release existed; upstream master was 3 commits past it). No
other GPU users during the runs (both model services stopped); no machine-check errors after the builds.

Unless noted: Inkling = `Inkling-2-Mini-UD-IQ3_XXS.gguf -ngl 99 -fa 1`, Qwen4 = `Qwen4-35B-A3B-UD-Q4_K_XL -ngl 99
-ncmoe 20 -fa 1`, both `-ctk q8_0 -ctv q8_0 -t 8`, via `scripts/bench.sh -b fork`. A-B-B-A files are named
`<step>-<base|fused>-<model>-p<pass>.llama-bench.txt`, run in the order base p1, fused p1, fused p2, base p2, each
`-r 3` with `-p 512 -n 128` and `-p 0 -n 128` (so every file has two pp512 and two tg128 rows). "base" is the same
binary with the temporary switch `GGML_VK_AB_BASE=1` (recorded in each file's `# env:` line), which disabled both the
change under test and its graph-optimizer protection; the switch was removed before each fork commit.

## Start (task 0)
- `build-and-test-start.txt`: clean build of `87474f874` (last session's deployed fork) and the full
  `test-backend-ops -b Vulkan0`: 26382/26383. The one failure is `SUM(type=f32,ne=[33,1,1,1])` at 1.75e-7 vs a 1e-7
  limit on random data; `-o SUM` passed 10/10 three times in a row, so it is flaky, not a regression.
- `perf-concurrent-inkling-tg4-start.txt`: `GGML_VK_PERF_LOGGER=1 GGML_VK_PERF_LOGGER_CONCURRENT=1`, time per barrier
  segment; one decode token = 2,410 segments, 50.2 ms under the logger. Loop controller ops ~7 ms, the rel-bias
  `MUL_MAT f32 m=1025 n=24 k=16` 1.97 ms (41 us each), one-row `RMS_NORM_MUL` segments 28.6 us each (x104, +40 with a CONT).

## Steps (fork commit each)

| step (fork commit) | barriers/graph* | Inkling tg128 | Inkling pp512 | Qwen4 tg128 |
|---|---|---|---|---|
| start (`87474f874`) | 2,445 | 21.53 | 380.1 | ~24.2 |
| `lctrl` loop controller (`2a1ef0be6`) | 1,728 (+96 inside the fused op) | 21.53 -> 22.76 (+5.7%) | = | = (noise) |
| `relb` relative-position bias (`033d2c997`) | 1,748 | 22.76 -> 23.39 (+2.8%) | = | = |
| `mmidmul` MUL_MAT_ID -> MUL for NVFP4 (`ac37b0ee2`) | 1,704 | 23.38 -> 23.58 (+0.9%) | = | = |
| `rms16` rms_norm SIMD16 on Alchemist (`c0dd1e909`) | 1,704 | 23.58 -> 27.04 (+14.7%) | 380 -> 432 (+13.6%) | ~24.2 -> ~25.9 (+7%) |
| `sg16` depth mix + topk_moe SIMD16 on Alchemist (`37e2353c0`) | 1,704 | 27.03 -> 27.49 (+1.7%) | = | ~25.5 -> ~26.2 |

\* `GGML_VK_SYNC_LOGGER=1`, `sync` lines over warmup + 2 tokens, divided by 3.

Notes per step:
- `lctrl`: 96 controllers per token. Two kernels with one barrier between them. Greedy Inkling output (96 tokens)
  identical to base.
- `relb`: the first version fused every batch size and cost pp512 0.7% (`superseded/relb1-*`: tg128 +2.3%,
  pp512 380.0 -> 377.3); capped at 256 output columns (decode, short drafts) it costs nothing on prompts. The
  barrier count went up by 20 (keeping PAD, MUL_MAT, SUB together takes the PAD out of segments it shared); the gain
  is the 41 us matmul replaced by a ~9 us kernel.
- `mmidmul`: the router-weight MUL after the expert down projection only fused for IQ4_NL (4 of 48 per token);
  NVFP4 (44 of 48) carries a weight scale (src[3]) that `ggml_vk_can_fuse` refused. Six new `MUL_MAT_ID_FUSION`
  cases (NVFP4, F8_E4M3 with `mul=1`) in the fork's tests.
- `rms16`: `perf-rms-{sg,nosg,sg8,sg16,sg32}-tg4.txt` (per-op perf logger; `sg` = default, no size required):
  RMS_NORM_MUL on one 2304-wide row 44.4 us default, 20.0 (SIMD8), 13.5 (SIMD16), 44.4 (SIMD32), 16.3 (no subgroup
  shader). Perplexity (`ppl-rms16-*`, llama.cpp `docs/` as text, 16 x 512): Inkling 4.5774 -> 4.5792, Qwen4 5.7031
  -> 5.7210 (+/-0.17, 0.22). Qwen4's greedy text changes at byte 134 but each arm is deterministic over 3 runs:
  summation order, not a defect. Full suite 26389/26389.

- `sg16`: `perf-sg-{default,dmix16,topk16}-tg4.txt`: depth mix 26.5 -> 20.5 us, topk_moe 22.0 -> 18.3 us per op.
  Perplexity `ppl-sg16-*`: Inkling 4.5792 -> 4.5828, Qwen4 5.7210 -> 5.7028. Greedy Inkling text changes at the first
  generated token ("the" vs ":", a near tie); both continuations coherent.

Cumulative: **Inkling tg128 21.53 -> 27.49 (+27.7%), pp512 380 -> 432 (+13.6%); Qwen4 tg128 ~24.2 -> ~26.2.**
`perf-inkling-tg4-after-rms16.txt`: per-op profile after `rms16` (before `sg16`), used for the bandwidth table in the
finding.

## Phase 5 measurement (task 2)
- `phase5-layer-barriers.txt`: tg128 with the barriers of one layer evaluation's graph nodes skipped (timing only,
  results wrong), `phase5-nosync-experiment.patch` (not committed): `GGML_VK_DBG_NOSYNC=lo:hi:mode`, mode 0 all, mode 1
  only in front of non-matmul ops. Node ranges from one `GGML_VK_SYNC_LOGGER` decode graph: layer 2 = nodes 354-527,
  eval 31 (loop pass) = 5282-5539, eval 29 (full attention) = 4692-5019. Base 27.76; mode 1 saves 0.10-0.21 ms per
  layer evaluation; all evaluations mode 1 35.08; everything skipped 46.78.
- `gridsync/`: standalone Vulkan microbenchmark (source, shader, build line in the header), `gridsync-results.txt`:
  per dependent step, dispatch + pipeline barrier 3.0 us (64-float row) / 4.5-5.0 us (2304), persistent kernel with a
  software grid barrier 2.2-2.5 / 3.9-4.3 us, single workgroup 1.9 / 6.4 us, dispatch without barrier 0.1-0.7 us.

## Final state
- `test-backend-ops-final.txt`: full `test-backend-ops -b Vulkan0` at the final fork commit.
- `fork-patches/`: this session's fork commits on top of `87474f874` (`git format-patch`, author email replaced).

## Deploy
`scripts/install-fork.sh` at `37e2353c0` -> `fork-37e2353c0`, `current` points at it. Both services started on it and
answered a short `bench_server.py` request (3,000 characters of llama.cpp's docs, 100 tokens; `deploy-check.txt`):
Inkling (service model IQ4_XS) 252.7 / 20.5 tok/s, Qwen4 180.7 / 23.1 tok/s (prompt / generation). A smoke test,
not a benchmark (different prompt from last session's check). Left stopped, as found. Machine-check count 0.
