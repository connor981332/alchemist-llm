# Roadmap

## Goal
Make a 16 GB Arc Alchemist card (A770; the work should carry over to A750/A580/A380) a good machine for
local agentic coding, by fixing the open software stack where it falls short. We move fast in our own
fork first; getting fixes **upstream** so every Alchemist owner gets them is a goal, but it doesn't gate
the work.

The research phase (2026-12) showed the hardware is held back by software: prompt-processing matmuls
run at ~3% of the XMX peak, flash attention never uses XMX, and Inkling decode spends 71% of GPU time on
tiny dispatches. Parameter tuning has mostly been done (findings 01-03). **The remaining big gains need
code changes**, mainly in llama.cpp's Vulkan backend (`ggml/src/ggml-vulkan/`).

## Principles
- **Fork first, upstream later** (maintainer's decision, 2026-12-12). Speed of our own findings comes first:
  fixes land on a branch of the fork (connor981332/llama.cpp) and are measured there, and the services may run
  the fork build instead of the official prebuilt. Each fix that is ready for upstream goes on the
  **Upstream backlog** below; nothing is posted upstream (PR, issue, comment) without the maintainer's OK.
- **Target layer: ggml-vulkan.** Not SYCL (finding 05). Driver/compiler problems (Mesa ANV, its Intel
  compiler) get a precise upstream bug report with a reproducer; we fix them ourselves only if small.
- **Measure, don't guess** (`AGENTS.md`, `docs/methodology.md`). Kernel work: `test-backend-ops`
  correctness first, then kernel-level timing, then llama-bench, then server-level runs.
- **Real workloads decide priority:** agent turns are long prompts (10-60K tokens of context) plus
  a few hundred to a few thousand generated tokens, on Qwen4 and Inkling.

## Now (update this section at the end of every session)
- **Phase:** 4 (decode) in progress, 3 partly done; phase 5 (megakernel) measured and deferred. **The services run our
  fork** (branch `alchemist`, on b13235, `fork-2682115d0` installed with `scripts/install-fork.sh`; rollback in finding 11).
- **Inkling placement** (maintainer's decision 2026-12-13, applied): experts of layers 0-6 and 17-23 on the CPU, peak
  14,441 MiB at 195K tokens (budget ~14,659); backup `inkling.env.bak-2026-12-13`; `configs/` matches.
- **Last session (2026-12-13, findings 15 and 16):**
  - Mat-vec kernels (finding 15): Inkling tg128 27.49 -> 30.93, Qwen4 26.05 -> 28.45 (IQ grid tables out of shared
    memory, NVFP4 word loads, q6_K MUL_MAT_ID workgroups, no MMVQ for small one-token q8_0).
  - **Flash-attention decode (finding 16): Inkling tg128 30.92 -> 33.02 (+6.8%), at 16K depth 27.01 -> 30.16
    (+11.7%); Qwen4 +2.8% / +5.6% at 16K; prompts unchanged.** The GQA-3 tile had all four rows in one thread and
    spilled 251 registers (256 cells: 92 -> 20 µs); twice the KV splits took ~25% off at 4K-64K cells.
  - Tried and dropped: wider MoE loads (NVFP4 table-free decode, IQ3_XXS 16-bit loads: 0.0%), the xe decode kernel on
    Alchemist (slower at long context), Qwen4's q6_K output settings (already best). Lesson: check every fast
    tile configuration against the CPU (`test-backend-ops test --test-file`); several were fast because they were wrong.
- **Waiting on the maintainer:** nothing new. Upstream candidates are in the backlog below (nothing posted).
- **Next session:** (1) Long-context decode attention: at 32K depth 8 global calls x 602 µs are 12.5% of an Inkling
  token (~120 GB/s of q8_0 K/V; ~400 would save ~9%); the scalar shader is compute-bound (3,352 SIMD8 instructions per
  32 cells). Ideas: dequantize K once per workgroup for all 3 query rows (the 4-row tile wastes one), a decode kernel
  with a 3-row tile, or tune the xe kernel for decode. Measure at the services' depths (10-60K). (2) The 16 dynamic-tap
  short convs (~2-3%): extend the Vulkan short-conv matcher to the per-lag CONT/MUL/ADD chain. (3) MoE mat-vecs nearer
  bandwidth (NVFP4 ~125 GB/s, IQ3_XXS ~155 in the model): not load width; try more rows/experts in flight per
  workgroup or a repacked layout. (4) Qwen4 q6_K output (1.4 ms, 2-byte-aligned blocks): repack at load. Rebase when a
  new upstream release appears.

## Phases

### Phase 0: Foundation — done
- [x] Benchmark harness: llama-bench + server runs into `results/<session>/` with `sysinfo.sh` (`scripts/bench.sh`).
- [x] Fork + build script (Vulkan, Release) and `test-backend-ops -b Vulkan0` (`scripts/build-llama.sh`;
      fork connor981332/llama.cpp, checkout `~/Work/llama.cpp`).
- [x] Fork build matches the official prebuilt (finding 07; rechecked after the BIOS change in finding 08).

### Phase 1: Close the measurement gaps — done (finding 09)
What has to be known before committing weeks to a kernel.
- [x] Where XMX is and isn't used, and how fast (finding 08).
- [x] Prompt and decode speed at agent-sized contexts (16K-64K depth), and how much is attention.
- [x] Qwen4 / Inkling batch size (`-ub`) sweep: tuning that is free today.
- [x] A kernel-level benchmark for the exact matmul shapes the models run, for fast iteration.

### Phase 2: First fix (small, on purpose) — done
Learn the fork-patch-measure loop on something low-risk.
- [x] Find the cause of the Inkling decode regression with coopmat on (finding 10: the coopmat f32 matmul
      pipelines; fix gives tg128 +9.9%). Alchemist coopmat was enabled upstream in #32706 (2026-12-10).
- [x] Fix committed in the fork (branch `alchemist`). Sending it upstream is deferred: see the Upstream backlog.

### Phase 3: XMX kernels for DG2 — the main project
Prompt matmuls run at 3-5 TFLOPS through coopmat vs ~138 TFLOPS FP16 XMX peak (finding 08). At 32K of
context, flash attention is 57-71% of prompt GPU time at 1.0-1.6 TFLOPS (finding 09), so it comes first.
- [x] XMX flash attention on discrete DG2, for prompts (finding 11): the xe path with the q8_0 cache
      dequantized to f16, deployed. Open: the xe decode kernel (2.7% slower than scalar),
      and tuning the xe prefill tiles for the A770 (the attention kernel alone is ~2x faster, still ~3.6 TFLOPS).
- [ ] Coopmat matmul tiling for DG2's 8x8x16 shape: no register spills (47-56 per shader on Mesa 26.3.1),
      load B fragments once, larger per-subgroup tiles. Check Mesa 26.2 vs 26.3 for a compiler regression.
      Also explain why MUL_MAT_ID runs ~2x slower in the model than in isolation (routing skew?).
- [~] int8 XMX (8x8x32 s8 shape) for K-quants and Q8_0 (finding 11): the RDNA shader ported and correct
      (opt-in `GGML_VK_ALCHEMIST_INT8_CM`), but 2x slower than DP4A because of register spills at SIMD8. Needs a
      kernel designed for SIMD8 (same problem as the f16 tiling item above).

### Phase 4: Decode and placement
- [~] Op fusion for decode (findings 04, 12, 13, 14). Done: add+RMS-norm partials on Alchemist (+3.2% Inkling);
      Inkling row clip, SITU, depth mix, short conv (+15.8%); barrier placement checked (true dependencies, nothing
      to gain from reordering); loop controller, rel bias, MUL_MAT_ID → MUL for NVFP4 (+9.5%). Left: dynamic-tap
      short conv (~2%).
- [x] SIMD16 for small reduction shaders on Alchemist (finding 14): rms_norm (+14.7% Inkling decode, +13.6% prompts,
      +7% Qwen4 decode), depth mix, topk_moe. Rest checked in finding 15: nothing large left (scalar FA already avoids
      subgroup ops on Intel).
- [x] Inkling placement for the VRAM budget (findings 13, 15): experts of layers 6 and 17 also on the CPU, applied.
- [~] MoE mat-vec bandwidth (findings 14, 15): IQ grid tables out of shared memory (IQ2_S 2.6x), NVFP4 word loads,
      q6_K workgroups, no MMVQ for small one-token q8_0 (+12.5% Inkling, +9.2% Qwen4). Left: NVFP4/IQ3_XXS still
      ~125-155 GB/s in the model (needs more loads in flight). Wider loads alone gave nothing (finding 16).
- [~] Flash-attention decode (finding 16): the 4-row GQA tile spilled registers (92 -> 20 µs at 256 cells), more KV
      splits (+6.8% Inkling decode, +11.7% at 16K). Left: long context is compute-bound at ~110 GB/s (global calls
      1.28 ms at 64K cells, 18% of an Inkling token at 32K); needs a kernel that dequantizes K once for all query rows.
- [x] Count the xe FA scratch in memory planning (finding 13): reserved in the compute buffer.
- [ ] Loop-aware `--fit` / `--n-cpu-moe` (finding 03): small upstream patch.
- [ ] Qwen4 prompt processing is bound by copying CPU-resident experts over PCIe (finding 08/09):
      expert placement, hotness, prefetch.
- [ ] Smaller: repack NVFP4 to an integer format at load (~7% of Inkling decode); DSpark speculative
      decoding for Inkling (PR #32218); xe kernel driver vs i915; OpenVINO backend.

### Phase 5: Moonshot — a decode megakernel
One persistent GPU program for one model on one card instead of thousands of dispatches. Shows the
hardware's real ceiling even if it never goes upstream. Scope (finding 12): Inkling spends ~30 ms of a ~54 ms
token in small dependent dispatches, so the ceiling from removing them is near 2x decode. First step: a
prototype that fuses one whole Inkling layer's non-matmul ops into one dispatch, to measure what one layer
gains before committing to the full program.
- [x] Measured instead of built (finding 14): skipping one layer's non-matmul barriers saves ≤0.1-0.2 ms per layer
      evaluation; all 48 ≤+26%, ~+15% after in-kernel grid syncs (2.2-4.3 µs per step, `gridsync/` microbenchmark).
      Deferred: the MoE mat-vec kernels are the bigger and simpler target. Revisit once they are near bandwidth.

## Upstream backlog
Fixes and reports that are ready, or nearly ready, to go upstream. Deferred by the maintainer's choice;
post only with their OK.
- **Vulkan: scalar f32 matmul on Alchemist with coopmat** (finding 10). Inkling tg128 +9.9%, pp -1.0%,
  26350/26350 tests. Patch `results/2026-12-12-a770-phase2/fix.patch`, PR text `upstream-pr-draft.md` in the
  same folder. Before posting: rebase on current upstream master, rebuild, rerun test-backend-ops and the
  A-B-B-A. Optional first: choose coopmat vs scalar by shape to win back the 1% prompt cost.
- **Mesa issue: neighbouring dispatches slow down around the coopmat f32 shader** (finding 10). Needs a
  standalone reproducer (small coopmat dispatches interleaved with small elementwise ones).
- **Loop-aware `--fit` / `--n-cpu-moe`** (finding 03), once written.
- **Vulkan: add+RMS-norm partials fusion on Intel** (finding 12): full fixed-size subgroups for the partials
  pipelines; correct on Alchemist, +3.2% Inkling decode. Patch in `results/2026-12-12-a770-phase4/`. Upstream
  would want it tested on Xe2/integrated GPUs too.
- **Vulkan: xe flash attention prefill on discrete Xe1 with quantized K/V** (finding 11). Patch in
  `results/2026-12-12-a770-phase3/fork-patches/`, plus the scratch reservation (finding 13,
  `results/2026-12-12-a770-phase4-fusions/fork-patches/0009-*`).
- **Vulkan: Inkling 2 fusions** (finding 13): row clip, SITU, depth mix, short conv, ports of CUDA #33060 with its
  tests. Patches 0005-0008 in `results/2026-12-12-a770-phase4-fusions/fork-patches/`. Upstream will want them on
  more vendors; the depth mix needs full fixed-size subgroups (ANV).
- **Vulkan: Inkling 2 loop controller and relative-position bias fusions** (finding 14), ports of CUDA #33060 with its
  tests; and **MUL_MAT_ID → MUL with a folded weight scale (NVFP4, F8_E4M3)** with new test cases. Patches 0001-0003
  in `results/2026-12-13-a770-phase4-fusions2/fork-patches/`.
- **Vulkan: SIMD16 for rms_norm, depth mix and topk_moe on Intel Alchemist** (finding 14): patches 0004-0005 there.
  The best upstream candidate of the session (+14.7% Inkling decode, +7% Qwen4, small change); upstream will ask
  about Battlemage/Lunar Lake (Xe2), which weren't tested. A Mesa report may be worth it too: ANV's default SIMD32
  choice for these shaders is 3x slower than SIMD16.

- **Vulkan: Intel Alchemist mat-vec fixes** (finding 15): IQ grid tables of >= 2 KB read from their buffer (occupancy),
  NVFP4 32-bit loads without OCP FP4, q6_K MUL_MAT_ID workgroups for k < 1024, no MMVQ for small one-token q8_0. Patches
  0001-0004 in `results/2026-12-13-a770-moe-matvec/fork-patches/`. The NVFP4 one is vendor-neutral and the easiest to
  send; the others are gated on Alchemist and upstream will ask about Xe2 (the IQ grid one may help any GPU with small
  shared memory per core). A Mesa note may be worth it: a shared array that a specialization constant leaves unused is
  still allocated.
- **Vulkan: flash-attention decode tile and splits on Intel Alchemist** (finding 16): two rows per thread for grouped
  decode (the GQA-3 tile spilled 251 registers) and twice the KV splits. Patch in
  `results/2026-12-13-a770-fa-decode/fork-patches/`. Small and gated on Alchemist; the row-split part may help other
  Intel GPUs with GQA 3 (Xe2 untested).

## Ending a session
Every session should leave the next one (human or agent) able to start without re-deriving anything:
1. Raw output in `results/<session>/` with `sysinfo.txt` and a short `NOTES.md`; update `results/README.md`.
2. Conclusions in `docs/findings/NN-*.md` (update the index and, if it changes the summary, `README.md`).
3. Tick boxes here and rewrite the **Now** section: phase, what the last session did, what the next one
   should do, and anything waiting on the maintainer.
4. Work goes on a branch with a PR; never push to master. Ask before committing or pushing.
5. Restart any model service that was stopped, and check `journalctl -k -b 0 | grep -c 'Machine Check'`.
6. Tell the maintainer in plain words: what was done, what was learned (with numbers), what the next
   session should be, and which decisions are theirs.

## Hardware for comparison
A cheap Battlemage card (B580) would show which fixes are Alchemist-specific; upstream maintainers
will want that distinction.
