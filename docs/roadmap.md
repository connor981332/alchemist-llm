# Roadmap: where the performance probably is

Ranked by expected gain for agentic coding workloads on an A770. Estimates are back-of-envelope;
the first task in each item is to measure.

## 0. Foundation (do first)
- [ ] Reproducible benchmark harness: one command runs llama-bench + server benchmarks for a model
      and writes a results folder with `sysinfo.sh` output.
- [ ] A llama.cpp fork + build script (Vulkan, Release) so we can test patches; correctness via
      llama.cpp's `test-backend-ops -b Vulkan0`.
- [ ] Baselines for the standard models on the current upstream build.

## 1. XMX (cooperative matrix) for prompt processing — potentially 3-10x prompt speed
llama.cpp's Vulkan backend reports `matrix cores: none` on Alchemist although Mesa exposes
`VK_KHR_cooperative_matrix`. Prompt processing (~250-300 tok/s today) dominates agent turns.
- [ ] Find where/why coopmat is disabled for Intel pre-Xe2 in ggml-vulkan.
- [ ] Force-enable and benchmark pp; check correctness.
- [ ] If slow or broken: is it Mesa ANV's coopmat on DG2, or shader tiling choices? Fix where it lives.

## 2. Op fusion for decode — plausibly 1.5-2.5x for Inkling-style models
~5,200 dispatches/token, 71% of GPU time in tiny ops (finding 04).
- [ ] Rank fusable patterns from the perf log (RMS_NORM+MUL+ADD chains, SCALE, CONCAT, TANH, gates).
- [ ] Implement fusions in ggml-vulkan one at a time; upstream each with numbers.
- [ ] Measure barrier cost on Arc: can independent nodes be grouped to avoid pipeline barriers?

## 3. Smarter CPU/GPU placement for MoE — 10-35%, some immediately
- [ ] Loop-aware `--fit` / `--n-cpu-moe` (finding 03): small, self-contained upstream patch.
- [ ] Expert hotness: keep frequently used experts on GPU, others in RAM (research).
- [ ] Prefetch next-layer experts.

## 4. Smaller items
- [ ] Repack NVFP4 tensors to an integer format at load on GPUs without FP4 (~7% of Inkling decode).
- [ ] Mainline DSpark speculative decoding for Inkling (PR #32218).
- [ ] Try bartowski's IQ4_XS for Inkling (no NVFP4 tensors).
- [ ] Test the OpenVINO backend.
- [ ] Test the xe driver (force-probe) against i915 with the same harness.

## 5. Moonshot: a decode megakernel
A single persistent GPU program for one model on one card (e.g. Inkling on A770) instead of thousands
of dispatches. Shows the hardware's real ceiling even if it never goes upstream.

## Hardware for comparison
A cheap Battlemage card (B580) would show which fixes are Alchemist-specific; upstream maintainers
will want that distinction.
