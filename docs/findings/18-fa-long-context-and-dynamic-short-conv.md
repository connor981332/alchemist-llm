# 18. Long-context decode attention: a 3-row tile (+1.8% at 32K) and what limits the kernel; the dynamic-tap short conv fused

Session 2026-12-13 (third part), raw output in [`results/2026-12-13-a770-fa-longctx/`](../../results/2026-12-13-a770-fa-longctx/).
Fork `alchemist` rebased onto b13253 (finding 17 has the rebase), Mesa 26.3.1 ANV, i915, A770 16 GB.

## Short answer
- **The kernel benchmarks so far measured the wrong attention call.** `test-export-graph-ops` stops copying sources at
  the first null one; Inkling's FA has no `kv_rows` (src 5) but an indexed relative-position bias (src 6/7), so every
  exported op ran without the bias. The hand-written q8_0 shapes of finding 16 had no bias either. New perf cases
  (`test_flash_attn_ext_bias_indexed`, q8_0, KV-cache layout, 1.5K-64K cells) now match the model: the global call at
  32K cells is 695 µs (the in-model logger showed 602).
- **Where the time goes** (ablation, 32K cells, contiguous K/V): the whole call 495 µs; without the V part 322, without
  the K part 287, without mask/bias staging 416, without K and V 71. K alone or V alone streams at ~140-160 GB/s: each
  half is instruction/latency bound, not bandwidth bound. ISA: SIMD8, 4,003 instructions, no spills; the per-block loop
  is ~1,930 instructions per hardware thread per 32 cells (557 of them `sync`), ~250M instructions per call, which is
  ~200 µs at one instruction per clock on 512 EUs before any stall.
- **The change (fork commit `0b8b9e736`):** for GQA-3 one-token decode above 8K cells, a 3-row tile with all rows in one
  thread (the 4-row tile wastes a row and its two row groups load and dequantize the same K/V twice). No spills (SIMD8,
  5,000 instructions). Kernel, Inkling's real call: 16K 343 -> 296 µs, 32K 695 -> 580, 64K 1339 -> 1105 (-14 to -18%);
  below 8K it is slower (1.5K: 32 -> 52 µs), so it is used only above 8,192 cells. Plus: skip the "whole block -inf?"
  reduction when the mask-opt bits say the block's mask is zero and a bias is staged (-1 to -3%).
  **In the model (A-B-B-A): Inkling tg128 33.00 -> 33.09 (+0.3%), at 16K depth 30.17 -> 30.31 (+0.5%), at 32K 28.25 ->
  28.75 (+1.8%)**; prompts unchanged; Qwen4 runs the same code as before (GQA 8, no bias).
- **The KV-cache layout costs ~40%.** The same call with each head's K/V contiguous takes 495 µs at 32K instead of 695.
  The cache interleaves the 8 heads per cell (136-byte rows at a 1,088-byte stride); one workgroup per KV head touches
  partial cache lines. Remapping workgroups so the 8 heads of a split are neighbours changed only 2-5%.
- **Dynamic-tap short conv fused** (fork commit `8ba597086`): the 16 per-token K/V convs of the global layers with
  input-dependent taps were 15 dispatches each; now one. Inkling decode 2,222 -> 1,982 dispatches per token; **tg128 32.85 -> 33.36 (+1.6%), at 16K depth tg64 30.18 -> 30.60
  (+1.4%)**, prompts unchanged.

## 1. Measuring the right call
`test_flash_attn_ext_bias_indexed` (from the CUDA Inkling port, #33060) builds Inkling's attention with the indexed bias.
Added (fork, `tests/test-backend-ops.cpp`): a `cache_layout` option that creates K and V as `[head_dim, heads, cells]`
and permutes them like the KV cache, perf cases for one token at 1,536 (sliding window) to 65,536 cells, and eval cases
for one-token decode with that layout (f16 and q8_0; 6/6 against the CPU).

Inkling global call, q8_0, before the change (µs; `kernel-ab-3row.txt`, `sweep-*.txt`):

| cells | 1,536 | 4,096 | 8,192 | 12,288 | 16,384 | 32,768 | 65,536 |
|---|---|---|---|---|---|---|---|
| bias, KV-cache layout (as the model) | 32.9 | 52.2 | 154 | 225 | 343 | 695 | 1,339 |
| bias, contiguous per head | 31.5 | 52.4 | – | – | 254 | 495 | 969 |
| no bias, cache layout (finding 16's shapes) | 31.5 | 51.6 | – | – | 333 | 679 | 1,277 |

## 2. What limits the kernel
Ablation with temporary flag bits that skip parts of the loop (timing only, results wrong), contiguous layout, µs:

| skipped | 1,536 | 4,096 | 16,384 | 32,768 | 65,536 |
|---|---|---|---|---|---|
| nothing | 31.5 | 52.8 | 254 | 495 | 969 |
| V (load, dequant, P·V) | 28.0 | 42.8 | 164 | 322 | 630 |
| K (load, dot) | 22.2 | 32.6 | 145 | 287 | 557 |
| mask and bias staging | 27.8 | 46.9 | 214 | 416 | 821 |
| K and V | 17.9 | 21.9 | 42 | 71 | 127 |
| K, V, mask | 15.3 | 17.0 | 24 | 34 | 54 |

K alone (no V) reads 35 MB in ~250 µs, V alone in ~215: ~140-160 GB/s each, far from DRAM bandwidth, so the loads are
not the limit; the instructions around them are. ISA (`INTEL_DEBUG=cs`): SIMD8, 4,003 instructions, 431 sends, no spills.
The per-block loop has 1,930 instructions per hardware thread; 557 are `sync` (software scoreboard waits; many in the
mask "all -inf?" reduction, which reads one shared-memory slot per subgroup in series because Intel runs FA without
subgroup operations), 433 `mov`, 212 `add`, 173 `mul`, 136 `send`, 136 `mad`, 32 `dp4a`.

Tried (kernel, all correct unless noted):

| variant | 1,536 | 4,096 | 16,384 | 32,768 | 65,536 |
|---|---|---|---|---|---|
| base (2 rows/thread, 4-row tile) | 31.2 | 52.4 | 258 | 502 | 995 |
| K and V staged in shared memory | 40.0 | 68.1 | 299 | 571 | 1,110 |
| staged, 1 row per thread | 33.5 | 61.5 | 281 | 545 | 1,084 |
| 1 row per thread | 34.2 | 66.2 | 406 | 807 | 1,595 |
| 3-row tile, 3 rows per thread | 32.9 | 48.0 | 208 | 397 | 771 |

Shared-memory staging (upstream enables it on NVIDIA only) is slower here, also for Qwen4 (4K 125 -> 168 µs). The 3-row
tile only works for exactly GQA 3 with one query token per tile: forcing it onto folded multi-token tiles failed 54
tests (GQA 2 with three tokens folded into 4-6 rows), so the fork applies it only when `gqa_ratio == 3`, `N == 3`,
`gqa_tok == 1`.

Why the 3-row tile is slower below 8K: with one row group the final cross-thread reduction is a shared-memory tree over
128 threads with barriers, three rows times (max, sum, four vec4 of O). With 256 workgroups and 1-2 blocks per split at
short context that fixed cost dominates. Not measured further.

## 3. The change and its A-B-B-A
Fork commit `0b8b9e736` (one binary, temporary `GGML_VK_AB_BASE` switch gating both parts, removed before the commit;
`fa3-*.llama-bench.txt`, means of two runs per arm):

| | base | new |
|---|---|---|
| Inkling tg128 | 33.00 | 33.09 (+0.3%) |
| Inkling tg128 @16K | 30.17 | 30.31 (+0.5%) |
| Inkling tg128 @32K | 28.25 | 28.75 (+1.8%) |
| Inkling pp512 / @16K / @32K | 432.6 / 355.5 / 313.6 | 432.8 / 355.5 / 312.4 |
| Qwen4 tg128 / @16K (same code path) | 27.66 / 25.71 | 28.30 / 25.95 (noise: pp512 spread ±60 this run) |

Kernel (`kernel-ab-3row.txt`): Inkling's call 1.5K 32.9 -> 31.6, 4K 52.2 -> 52.1, 8K 154 -> 151, 12K 225 -> 203, 16K
343 -> 296, 32K 695 -> 580, 64K 1,339 -> 1,105; the no-bias shapes 16K 333 -> 288, 64K 1,277 -> 1,062; Qwen4's shapes
unchanged. Expected at 32K: 8 global calls x 115 µs = 0.9 ms of a 35.4 ms token (2.6%); measured 1.8%.
`FLASH_ATTN_EXT` 6108/6108 in both arms, the hand-written q8_0 shapes 11/11.

## 4. Dynamic-tap short conv
The K and V convs of Inkling's 8 global-layer evaluations per token have input-dependent taps: after the SSM_CONV,
`convolve()` adds per lag a VIEW -> TRANSPOSE -> CONT -> RESHAPE of the window and a MUL with that lag's tap, 4 lags,
then the residual ADD and SCALE: 41 graph nodes, 15 of them dispatches. The Vulkan short-conv fusion (finding 13) only
matched the tap-less form. Now (a port of the CUDA matcher, #33060):
- matcher: the tap chain after the RESHAPE, up to K = 4 (41 nodes; longer chains would overflow the fused-node
  bookkeeping, which grew from 24 to 48 entries and a 64-bit write mask). The taps input's reshape and views stay out of
  the subgraph check: their source is computed outside the group, which `ggml_can_fuse_subgraph_ext` rejects for views.
  (The first version included the tap view; the tests passed, unfused, and the model profile showed no change: check
  dispatch counts in the model, not only test results.)
- `graph_optimize` keeps the 41-node pattern together (both passes);
- shader: `y += sum_j tap[K-1-j, head(c), t] * x[t + j]` with a seventh binding for the taps.

SHORT_CONV tests 82/82 in both arms (the existing cases with H = 8 taps now take the fused path). Profile (`perf-sc-*`):
2,222 -> 1,982 dispatches per token, logger GPU time 34.8 -> 33.4 ms. A-B-B-A (`sc-*.llama-bench.txt`, temporary
`GGML_VK_AB_BASE_SC` switch gating the matcher and the `graph_optimize` pattern):

| | base | new |
|---|---|---|
| Inkling tg128 | 32.87 / 32.82 | 33.36 / 33.35 (+1.6%) |
| Inkling pp512 | 432.6 / 432.7 | 432.5 / 432.4 |
| Inkling tg64 @16K | 30.17 / 30.18 | 30.60 / 30.59 (+1.4%) |
| Inkling pp512 @16K | 355.4 / 356.0 | 354.9 / 354.9 |
| Qwen4 tg128 (no such conv; same code) | 27.14 / 28.28 | 28.60 / 28.40 (noise, pp512 spread ±30-40) |

Full suite on the final build (both commits): 26435/26435.

## 5. Not done / next
- A decode attention kernel that reads the KV cache contiguously: one workgroup for all 8 KV heads of a cell range (the
  contiguous layout is ~30% faster at 32K), fewer instructions per cell (q8_0 rows are only 2-byte aligned; each int is
  two 16-bit loads), and a cheaper end reduction so the 3-row tile also wins below 8K.
- Qwen4's attention (GQA 8, head size 256) was not changed.
