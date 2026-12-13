# 14 — Inkling decode +27.7%: three more fusions and SIMD16 reductions on ANV; the megakernel measured, MoE mat-vecs are the bigger target

Phase 4 of the roadmap, and the phase 5 measurement. Fork branch `alchemist` (connor981332/llama.cpp) on b13235
(no newer upstream release existed), Mesa 26.3.1 ANV, i915, A770 16 GB. Raw output:
[`results/2026-12-13-a770-phase4-fusions2/`](../../results/2026-12-13-a770-phase4-fusions2/).

## Short answer
- **Inkling tg128 21.53 → 27.49 tok/s (+27.7%), pp512 380 → 432 (+13.6%); Qwen4 tg128 ~24.2 → ~26.2 (+8%)**, from five
  fork commits, each measured on its own (A-B-B-A on one binary with a temporary switch that also gated the graph-
  optimizer changes), with `test-backend-ops` before and perplexity where results can change:

  | change | Inkling tg128 | Inkling pp512 | Qwen4 tg128 |
  |---|---|---|---|
  | loop controller fusion (CUDA #33060 port) | 21.53 → 22.76 (+5.7%) | = | = |
  | relative-position bias fusion (#33060 port), ≤256 columns | 22.76 → 23.39 (+2.8%) | = | = |
  | MUL_MAT_ID → MUL fused for NVFP4 (weight scale) | 23.38 → 23.58 (+0.9%) | = | = |
  | **rms_norm shaders: require SIMD16 on Alchemist** | 23.58 → 27.04 (**+14.7%**) | 380 → 432 (+13.6%) | ~24.2 → ~25.9 (+7%) |
  | depth mix and topk_moe: SIMD16 on Alchemist | 27.03 → 27.49 (+1.7%) | = | ~25.5 → ~26.2 |

- **The biggest win wasn't a fusion.** Mesa ANV compiles the rms_norm subgroup shaders for SIMD32 when the pipeline
  requires full subgroups but no size, and a one-row norm then takes 44 µs instead of 13.5 µs at SIMD16. That's the
  third ANV subgroup lesson (findings 12, 13): on Alchemist, a shader with subgroup ops should require full subgroups
  *and* a size, and 16 is the size to try first.
- **Phase 5: fusing one layer's non-matmul ops saves at most 0.10-0.21 ms** of a 36 ms token (one layer evaluation of
  48), measured by dropping those barriers (timing only). All 48 layers: at most 27.76 → 35.08 tok/s (+26%), before
  the in-kernel syncs a fused kernel still needs (~2-2.5 µs each, below). So a full megakernel is not the next step.
- **The bigger target is the MoE mat-vec kernels:** they read the expert weights at 52-155 GB/s, against 408 GB/s for
  the output mat-vec in the same model (A770 peak ~560). They take ~31% of a decode token; at ~400 GB/s they'd take a
  quarter of that, worth ~+30% decode if achieved (estimate, not measured). IQ2_S is the worst (52 GB/s).

## 1. Starting point
Profile of Inkling tg4 on the deployed fork (`GGML_VK_PERF_LOGGER_CONCURRENT`, time per barrier segment): one token =
2,410 segments, 50.2 ms under the logger. By segment time, the open items of finding 13 came to: the loop controller
~7 ms (its two-row RMS_NORM alone 1.97 ms, 96 × 20.5 µs), the relative-position-bias matmul 1.97 ms (48 × 41 µs for a
1025×24×16 product), and the ffn_moe_weighted MUL ~0.4 ms. It also showed one-row `RMS_NORM_MUL` segments at 28.6 µs
(×104, plus 40 with a CONT): far above the ~8 µs that a small dependent segment costs, so a kernel problem, not a
barrier problem.

## 2. The fusions
All three port the CUDA Inkling 2 fusions merged upstream in #33060 and use their `test-backend-ops` cases.

- **Loop controller** (CONCAT, RMS_NORM, RESHAPE, MUL_MAT down, MUL_MAT forget, TANH, MUL, SUB, MUL_MAT gain, TANH,
  MUL, ADD, optionally after the CONT copies of the message, or of the input and the message, from columns of a
  [k, n, T] tensor): two kernels like CUDA's. The first folds both RMS norms into the down product (one workgroup per
  rank row and token), the second does the gain and forget products, the tanh and the combine; one barrier between
  them. The copies are skipped (the kernels read the columns with strides). Up to 8 tokens. 96 per token; ~620
  barriers fewer per token. The fusion has up to 19 nodes, more than the 13 entries of ggml-vulkan's per-fusion flags
  array, which the first build overflowed (`fill_n`); the array is now 24.
- **Relative-position bias** (PAD with zero rows, MUL_MAT, SUB): one thread per output element. Fusing every batch
  cost pp512 0.7% (the matmul is faster for prompts), so it is capped at 256 output columns (decode and short
  speculative batches); the cap also applies to the graph optimizer's protection. Barriers went *up* by 20 per token
  (keeping the three nodes together moves the PAD out of segments it shared), but the 41 µs matmul became a ~9 µs
  kernel.
- **MUL_MAT_ID → MUL** (the router weights): only 4 of 48 down projections per token fused, the IQ4_NL ones. The
  other 44 are NVFP4 and carry a per-expert weight scale (`src[3]`) that the mat-vec shader folds in through the F0
  slot, the slot the fused MUL uses, so `ggml_vk_can_fuse` refused every MUL_MAT_ID with a scale. With a folded scale
  the router weights now go to the F1 slot (`SCALE1`, applied after the scale). The fork's tests gained NVFP4 and
  F8_E4M3 `MUL_MAT_ID_FUSION` cases with the MUL.

Greedy Inkling output (96 tokens) stayed byte-identical through these three.

## 3. SIMD16 for small reductions on ANV
The rms_norm pipelines (and their mul/add/rope/set_rows variants) use `subgroupAdd` and require full subgroups but no
size. Per-op time for RMS_NORM_MUL on a 2304-wide row (Inkling decode, perf logger):

| subgroup size | default (none required) | 8 | 16 | 32 | non-subgroup shader |
|---|---|---|---|---|---|
| µs | 44.4 | 20.0 | **13.5** | 44.4 | 16.3 |

So ANV picks SIMD32 by default, and SIMD32 is slow for this shader. The fork now requires 16 on Alchemist when the
device allows it. The same test on the two shaders that required the reported size (32): depth mix 26.5 → 20.5 µs,
topk_moe 22.0 → 18.3 µs; both now use 16 on Alchemist. The prompt gain (+13.6%) comes from the same norms on 512-row
batches.

Results change at the level of summation order: perplexity (llama.cpp `docs/` as text, 16 × 512 tokens) Inkling
4.5774 → 4.5792 → 4.5828, Qwen4 5.7031 → 5.7210 → 5.7028 (± 0.17 / 0.22) over the two changes; greedy text
changes in places (a near-tie at Inkling's first token after the second change), each arm deterministic over repeats.
Full suite 26389/26389.

Not checked: other subgroup shaders. The matmul and mat-vec pipelines already pin their sizes; the remaining ones (soft_max,
argsort, l2_norm, …) weren't measured.

## 4. Phase 5: what fusing a layer would save
Two measurements instead of building the fused layer kernel first.

**In the model.** A temporary switch skips the dependency barriers of the graph nodes in one range
(`phase5-nosync-experiment.patch`, results wrong, timing only), either all of them (mode 0) or only those in front of
non-matmul ops (mode 1: the barriers a fused non-matmul kernel would remove). 1,730 barriers per token, ~36 per layer
evaluation. tg128, same session (`phase5-layer-barriers.txt`):

| barriers skipped | tok/s | ms per token saved |
|---|---|---|
| none (base) | 27.76 | — |
| layer 2 (sliding window), mode 1 / mode 0 | 27.84 / 29.24 | 0.10 / 1.82 |
| loop pass, eval 31, mode 1 / mode 0 | 27.86 / 28.52 | 0.13 / 0.96 |
| full attention, eval 29, mode 1 / mode 0 | 27.92 / 28.67 | 0.21 / 1.14 |
| all 48 evaluations, mode 1 | 35.08 | 7.5 |
| all barriers | 46.78 | 14.6 |

Fusing one layer's non-matmul ops can save at most 0.1-0.2 ms per layer evaluation. Most of what dropping all
barriers gains comes from the ones in front of matmuls, i.e. from letting matmuls overlap with each other and with the
small ops. That says the matmuls don't fill the GPU (section 5), not that a fused kernel could skip those waits: the
dependencies are real.

**What a fused kernel's syncs cost.** `gridsync/`: a standalone Vulkan microbenchmark (C++, glslc), a chain of 256
dependent RMS-norm-like steps, GPU timestamps, µs per step (`gridsync-results.txt`):

| row | dispatch + pipeline barrier | dispatch, no barrier | persistent, software grid barrier | persistent, one workgroup |
|---|---|---|---|---|
| 64 floats | 3.0 | 0.1-0.4 | 2.2-2.5 | 1.9 |
| 2304 floats (G ≥ 8) | 4.5-5.0 | 0.5-0.7 | 3.9-4.3 | 6.4 |

A dispatch itself is cheap (<1 µs); the barrier wait is what costs. But a dependent step through memory costs ~2 µs
even inside one workgroup, and a grid barrier saves only ~0.5-0.8 µs per step over a pipeline barrier. In the model a
small segment costs ~8 µs, more than here (different pipelines per step, larger launches), so a fused layer would win
somewhat more than these numbers suggest, but it can't beat ~2 µs per remaining dependency.

**Estimate for the full non-matmul fusion** (all 48 layer evaluations): ceiling +26% (7.5 ms), minus ~25 remaining
dependencies per layer at ~2-2.5 µs (2.4-3 ms per token): about **+15%, for a large, model-specific shader** that
would have to replicate the depth mix, short convs, loop controllers, norms and SITU and be kept in sync with upstream.

**What a megakernel would take:** a persistent kernel per layer (or per token) holding Inkling's whole non-matmul
graph, with grid barriers between dependent steps; all workgroups resident (≤ 32 Xe cores × occupancy); the matmuls
either inside (rewriting the quantized mat-vecs for IQ2_S/IQ3_XXS/NVFP4/Q8_0 to run on a slice of the grid) or
between kernel launches (then the barrier around each matmul stays); the KV cache, conv states and loop messages
addressed directly. Weeks of work, and the ceiling above is smaller than section 5's.

## 5. Next target: MoE mat-vec bandwidth
From the per-op profile after these changes (`perf-inkling-tg4-after-rms16.txt`, one token 41.7 ms under the logger):

| kernel (per token) | count | µs each | MB read each | GB/s |
|---|---|---|---|---|
| MUL_MAT_ID_VEC iq2_s, gate+up 2304×2304, 8 experts | 17 | 257 | 13.3 | **52** |
| MUL_MAT_ID_VEC nvfp4, down 2304×1152, 8 experts | 44 | 114 | 11.9 | 104 |
| MUL_MAT_ID_VEC iq3_xxs, gate+up | 29 | 105 | 16.3 | 155 |
| MUL_MAT_ID_VEC iq4_nl, down | 4 | 80 | 11.9 | 149 |
| MUL_MAT_VEC q8_0 1024×2304 (attention) | 86 | 20 | 2.5 | 125 |
| MUL_MAT_VEC q5_K 201024×2304 (output) | 1 | 781 | 318 | 408 |

The MoE mat-vecs take ~12.9 ms of the 41.7 (31%) and read ~1.3 GB per token; at 400 GB/s that's ~3.2 ms. Per expert
each reads only ~1.6 MB, so the kernels may not launch enough work per expert to cover latency, and IQ2_S's dequant
is 3x slower than IQ3_XXS's. The perf logger serializes ops, so the in-model numbers include no overlap; confirm
with `kernel_bench.sh` on the exact shapes before changing kernels.

## 6. Not done
- The 16 short convs per token with input-dependent taps (K/V of the full-attention layers): ~0.8-1 ms per token by
  segment time; the CUDA matcher is ~40 nodes for K = 4.
- The CONT in front of some depth mixes shares a segment with other work (no barrier of its own); nothing to gain.
- Inkling's placement (finding 13 section 4) is still open; nothing was checked in the service.
