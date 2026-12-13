# 12 — Decode: the add+RMS-norm fusion works on Intel after all (+3.2% Inkling); small ops cost ~9 µs each

Phase 4 of the roadmap, first step. Fork branch `alchemist` at `bf8edb448` (connor981332/llama.cpp, on b13171),
Mesa 26.3.1 ANV, i915, A770 16 GB. Raw output: [`results/2026-12-12-a770-phase4/`](../../results/2026-12-12-a770-phase4/).

## Short answer
- ggml-vulkan has a fusion where the residual ADD also writes per-workgroup partial sums of squares, so the
  following RMS_NORM is spread across the GPU instead of running as one workgroup. It was **disabled on Intel
  in 2025 (#15281) over a "possible driver bug". The bug is in ggml:** the shaders assume full subgroups of a
  fixed size, but ANV picks SIMD8/16/32 per shader unless the pipeline requires a size. With the fusion turned on
  as is, 21 tests fail (errors 4-24%). Requiring full subgroups of the device's size on those pipelines makes
  all 26354 tests pass.
- Turned on by default for Alchemist in the fork: **Inkling tg128 18.02 → 18.60 tok/s (+3.2%)**, tight runs.
  Qwen4 +0.5% (noise; its decode time goes mostly to the CPU-resident experts).
- The dispatch count doesn't change (5447 per Inkling token). Small ops still average **9.3 µs each in the
  model**, against 3 µs for an isolated 4096-element ADD. Waiting between dependent dispatches is the main
  cost, so each further fusion is worth about 1-3%.

## 1. The add+RMS-norm partials fusion
How it works (#15281): when an ADD (or a fused multi-add) is followed by an RMS_NORM of a single row, the add
shader reduces `sum(x²)` per workgroup (subgroupAdd, then a tree over `num_threads / gl_SubgroupSize`
subgroups) and writes one partial per workgroup. The `rms_norm_partials` shader then adds the partials
(again with subgroupAdd) and only does the per-element scale, on many workgroups.

Why it failed on Intel: these pipelines were created without a required subgroup size. In SPIR-V 1.6 the
subgroup size may vary, and ANV compiles each shader at SIMD8, 16 or 32 as it sees fit, so the reduction's
assumptions about subgroup count and fullness don't hold. Measured:

| | ADD_RMS_NORM / RMS_NORM_MUL_ADD / ADD_RMS_NORM_MUL tests | full suite |
|---|---|---|
| fusion on, driver picks subgroup size | 21 fail (error 0.04-0.24) | 26333/26354 |
| fusion on, full subgroups of `subgroup_size` (add_rms, multi_add_rms, rms_norm partials) | all pass | **26354/26354** |

The fork commit sets `require_full_subgroups` and `required_subgroup_size = device->subgroup_size` on those
pipelines for Intel. It enables the fusion only on Alchemist, the only Intel GPU tested.

### Speed (llama-bench `-p 0 -n 128 -r 3`, q8_0 KV, same binary, A-B-B-A, `GGML_VK_DBG_*` switches since removed)

| | base p1 | fused p1 | fused p2 | base p2 | change |
|---|---|---|---|---|---|
| Inkling IQ3_XXS `-ngl 99` tg128 | 18.02 / 18.01 | 18.60 / 18.60 | 18.60 / 18.59 | 18.03 / 18.01 | **+3.2%** |
| Qwen4 UD-Q4_K_XL `-ncmoe 20` tg128 | 24.23 / 24.06 | 24.53 / 24.39 | 24.32 / 24.38 | 24.37 / 24.44 | +0.5% (noise) |

Prompt speed is unchanged (the fusion only applies to single-row norms). In the perf log, Inkling's
RMS_NORM_MUL time per token drops from 6.9 to 4.9 ms.

## 2. Where decode time goes now (Inkling, `GGML_VK_PERF_LOGGER`, tg16)
5447 dispatches per token; 31% of GPU time in weight matmuls (385 dispatches), 69% in 5062 other dispatches
at 9.3 µs on average. The largest remaining small-op groups per token: RMS_NORM_MUL 4.9 ms (152), MUL 4.0 ms
(558), SCALE 3.7 ms (533), ADD 2.9 ms (408), CONCAT 2.5 ms (413), RMS_NORM 4.6 ms (200), CONT 2.0 ms (384).

Isolated (`test-backend-ops perf`, many runs in a row): ADD of 4096 floats 3.0 µs; RMS_NORM of one 4096 row
10.5 µs with the 512-thread variant (14.3-14.6 µs with 128 or 256 threads, so the default is already the best).
In the model the same ops take 2-3 times longer: most of the per-op cost is waiting for the previous dispatch
(pipeline barrier), not the op's own work.

## What this means for phase 4 and 5
- Fusions remove a dispatch and a barrier each. Inkling's graph has a few repeating patterns (mul → l2_norm →
  scale clip, rms_norm/concat mixes); each pattern is worth roughly 1-3% of decode. Worth doing, one at a time.
- Larger wins need fewer barriers overall: running independent branches between barriers (ggml-vulkan already
  reorders some), or the phase 5 megakernel. At ~5000 dependent small dispatches × ~6 µs of waiting, that is
  roughly 30 ms of a 54 ms token on Inkling (an estimate from the averages above, not measured directly).

## Caveats
One machine, Mesa 26.3.1. Other Intel GPUs (Xe2, integrated Xe1) are not enabled, since untested. The
per-dispatch waiting estimate is derived from perf-logger averages, not a direct barrier measurement.
