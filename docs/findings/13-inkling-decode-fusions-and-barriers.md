# 13 — Inkling decode +15.8% from four fusions; the cost is barriers on the critical path; the xe FA scratch is now planned for

Phase 4 of the roadmap. Fork branch `alchemist` (connor981332/llama.cpp), rebased onto **b13235**, Mesa 26.3.1 ANV,
i915, A770 16 GB. Raw output: [`results/2026-12-12-a770-phase4-fusions/`](../../results/2026-12-12-a770-phase4-fusions/).

## Short answer
- Four Inkling 2 decode fusions in the fork, each tested and measured on its own (tg128 A-B-B-A, one binary, a
  temporary switch): the row clip (+0.3%), the SITU activation (+1.9%), the depth mix (+6.3%) and the short conv
  (+6.4%). **Inkling tg128 18.59 → 21.53 tok/s (+15.8%), pp512 +20%. Qwen4 unchanged** (it has none of these
  patterns). They port the CUDA Inkling 2 fusions upstream merged in #33060, so the existing `L2_CLIP`, `SITU`,
  `DEPTH_MIX` and `SHORT_CONV` tests cover them; all pass, as does the full suite.
- **What a fusion saves is barriers, not dispatches.** Decode waits on 3,387 pipeline barriers per token; 93% of
  them guard a real read-after-write dependency, so reordering can't remove them. A segment between two barriers
  costs ~7-8 µs even when the work in it is tiny. The four fusions removed 924 barriers (27%) and 1,987 dispatches.
- The 233 barriers that only guard memory reuse (write-after-read) aren't worth chasing: dropping them made decode
  0.3% slower. Dropping *every* barrier (wrong results, timing only) gives 40.7 tok/s: removing the dependent-
  dispatch waits is still worth ~1.9x, which is the case for the phase 5 megakernel.
- The xe flash attention f16 K/V scratch (finding 11) is now **reserved in the compute buffer** (the buffer type
  counts it after each FLASH_ATTN_EXT output), so `--fit` and the memory breakdown include it: at Inkling's 192K,
  `--fit` keeps about one layer's experts fewer on the GPU, and the manual placement holds the scratch from load on
  instead of growing into it at the first long prompt. See section 4 for the near-full-context run.
- The ANV subgroup lesson from finding 12 came up again: a shader using `subgroupAdd` was wrong on Alchemist until
  its pipeline required full subgroups of the device's size, even with indexing that doesn't assume a size.

## 1. Where decode time goes, and why barriers
Profile of Inkling tg16 at the start (`GGML_VK_PERF_LOGGER`): 5,447 dispatches per token, 69% of GPU time outside
the weight matmuls. Inkling runs 48 layer evaluations per token (24 layers, layers 6-17 three times), and each one
has the same small-op chains: the block-attention-residual depth mix (RMS_NORM, CONCAT, MUL_MAT, SOFT_MAX,
TRANSPOSE, CONT, MUL_MAT), the short conv in front of attention and the FFN (CONCAT, state store, SSM_CONV, ADD,
SCALE, residual ADD), the SITU activation (four SCALE/TANH/SIGMOID ops and two MULs) and the row clip.

`GGML_VK_SYNC_LOGGER` shows where the backend places barriers. It tracks memory ranges and puts a barrier only
when a node reads or overwrites something an earlier unsynced node wrote, and the graph optimizer already reorders
independent nodes to share a segment. Of 3,387 barriers per token, 3,154 are true read-after-write dependencies.
With `GGML_VK_PERF_LOGGER_CONCURRENT` (time per segment), segments holding only small ops average 7.8 µs: the GPU
drains, the barrier resolves, the next dispatch starts. One barrier removed per layer evaluation (×48) is worth
~0.7% of decode. Fusing a chain helps by the barriers it takes off the critical path.

Measured before changing anything, at the end (fork with all four fusions, temporary switches, reverted):

| barriers emitted | per token | tg128 tok/s |
|---|---|---|
| all (normal) | 2,463 | 21.53 |
| without the WAR/WAW-only ones | 2,342 | 21.46 (-0.3%) |
| none (wrong results, timing only) | 0 | 40.7 |

The WAR/WAW barriers cost nothing measurable, probably because they sit next to a RAW barrier the next node needs
anyway. So the remaining gain is in true dependencies: fusing more, or the megakernel.

## 2. The fusions
Upstream merged CUDA fusions for exactly these Inkling 2 patterns (#33060, `ggml-cuda/fusion.cu`, `inkling2.cu`)
together with `test-backend-ops` cases that build each pattern as a small graph. The Vulkan versions match the CUDA
matchers (same conditions, same subgraph checks) without the parts Inkling decode doesn't hit on this setup.

| fusion | ops replaced (per instance) | instances/token | barriers/token | Inkling tg128 | pp512 |
|---|---|---|---|---|---|
| row clip | MUL → L2_NORM → SCALE (or L2_NORM → SCALE) | 240 | 3,387 → 3,372 | 18.59 → 18.65 (+0.3%) | +1.4% |
| SITU | SCALE, TANH, SCALE, SIGMOID, MUL, VIEW, SCALE, TANH, SCALE, MUL | 96 | 3,372 → 3,180 | 18.64 → 19.00 (+1.9%) | +2.6% |
| depth mix | [RMS_NORM], CONCAT, [REPEAT], MUL_MAT, SOFT_MAX, TRANSPOSE, CONT, MUL_MAT | 119 | 3,180 → 2,825 | 19.00 → 20.20 (+6.3%) | +15% |
| short conv | CONCAT, state store (VIEW, VIEW, CPY), SSM_CONV, RESHAPE, ADD, SCALE, [ADD] | 176 of 192 | 2,825 → 2,463 | 20.23 → 21.53 (+6.4%) | +0.4% |

Notes:
- **Graph optimizer.** ggml-vulkan reorders nodes to put independent work in one segment. That broke the patterns
  (it pulled interior nodes away, and a later pass moved the views), so each pattern is kept together (`keep_pattern`)
  and its interior nodes are skipped by both reordering passes. The A-B switch has to gate this too: with the
  pattern kept but not fused, decode is 1.7% slower than base, which made the first clip measurement unfair
  (rerun; the old run is in `superseded/`).
- **Depth mix.** One workgroup per (query, token) does the norm of the current row, the n+1 dot products, the
  softmax and the weighted sum. A 256-thread version with a shared-memory reduction was slower than the unfused ops
  (52 µs per mix); 1024 threads with `subgroupAdd` is 27 µs, but failed 36 of 44 tests until the pipeline required
  full subgroups of the device size. Its prompt gain (+15%) is large because the unfused version runs a separate
  small matmul chain per token.
- **Short conv.** One thread per (channel, token, sequence) reads its window (cached state + new columns), writes
  the output and, at the last token, the new state. It can work in place (output over the input, state read from
  the cache cell it overwrites) only with one token per sequence, which the matcher checks. The 16 convs per token
  with input-dependent taps (the full-attention K/V path) and the rollback slots (speculative decoding) still run
  unfused.
- Qwen4 tg128 stayed within noise in every A-B-B-A (24.3-24.5); it has none of these patterns, and the optimizer
  checks are cheap.

Still unfused, by segment time (fork with all four): the loop controller (CONCAT, RMS_NORM, two small matmuls,
TANH, MUL, SUB, matmul, ADD; CUDA has it), the ffn_moe_weighted MUL after MUL_MAT_ID (a lone segment ×48), the
relative-position bias (PAD, MUL_MAT, SUB), the 16 dynamic-tap short convs, and the CONT before some depth mixes.

## 3. Rebase onto b13235
64 upstream commits; three touched ggml-vulkan: #34092 and #33779 (already cherry-picked, dropped in the rebase)
and #34072 (AMD RDNA3 only). Rebased fork vs installed `fork-bf8edb448`: Inkling pp512 ~318 / tg128 18.59 and Qwen4
tg128 ~24.4 for both; 26383/26383 tests.

## 4. The xe FA scratch in the memory plan
On discrete Alchemist, prompt flash attention with the q8_0 cache first dequantizes all of K and V to an f16 scratch
(finding 11). It was a backend-private buffer (`prealloc_x`) that grew at the first long prompt, so neither `--fit`
nor llama.cpp's memory breakdown saw it: ~733 MiB for Inkling at 192K (2 × 192K cells × 8 KV heads × 128 × 2 bytes).

The fork now has the Vulkan buffer type report a larger allocation size for a FLASH_ATTN_EXT node that will take
this path (Xe1, discrete, ≥64 queries, quantized K and V): its output plus the scratch. The graph allocator
reserves it in the compute buffer at load, sized for the full context, and reuses it between nodes like any other
intermediate; the FA op writes the scratch right after its output. If the space isn't there (other buffer types,
a row-list graph), it falls back to the old path. All 6,100 `FLASH_ATTN_EXT` tests pass.

Measured with `scripts/vram_probe.sh` (new: starts llama-server, reports DRM fdinfo `drm-resident-local0` after load,
optionally runs one long prompt while sampling every 5 s). Inkling IQ4_XS, the service's arguments (192K, q8_0, `-ub
2048`, experts of layers 0-5 and 18-23 on the CPU). The device budget next to the desktop is 14,659 MiB free.

| | VRAM after load | peak, 186,701-token prompt | prompt speed |
|---|---|---|---|
| installed fork (`bf8edb448`, scratch not counted) | 14,764 MiB | ~15,400-15,500 (finding 11: +625 MiB sampled at 184K) | 199.7 tok/s (finding 11, older fork) |
| this fork (scratch reserved) | 15,597 MiB | 15,597 MiB (no growth) | 206.5 tok/s, 4 tokens at 9.4 tok/s, no errors |

So the peak is about what it was; it is now held from load on and shows in the plan. `llama-fit-params` with the
same context and no manual placement now moves about one more layer's experts to the CPU than the installed fork.
The prompt speed of this change alone wasn't A-B tested; it adds one barrier per prompt FA node and changes only
where the scratch lives.

**Inkling's placement** (not changed; the service config is the maintainer's): at 15.6 GB the service is ~940 MiB
over the budget the driver reports next to the desktop, as it already was at the peak of long prompts. Options,
measured on the fork (tg128, `llama-bench -r 3`, A-B-B-A):

| option | VRAM after load | Inkling IQ4_XS tg128 | other cost |
|---|---|---|---|
| service placement | 15,597 MiB | 17.79 | — |
| + experts of layer 17 on the CPU | 15,047 MiB | 17.58 (-1.2%) | still over the budget |
| + experts of layers 6 and 17 on the CPU | **14,499 MiB** | 17.05 (-4.2%) | — |
| context 160K | 14,538 MiB | (unchanged) | 32K less context |
| `-ub 1024` | 13,957 MiB | (unchanged) | prompts 8-14% slower (finding 10) |

Recommendation: add layers 6 and 17 to the expert offload (`blk.(0|1|2|3|4|5|6|17|18|...|23).ffn_.*_exps.=CPU`). It
fits under the budget at the full 192K for a 4% decode cost, while this session's fusions added 16%; prompts, which
dominate agent turns, aren't slowed the way `-ub 1024` slows them. If the desktop has been fine with the service
so far, keeping the current placement is also defensible: the peak hasn't changed, only when it's reached.
