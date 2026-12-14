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
- **Upstream only near capacity** (maintainer's decision, 2026-12-13): nothing goes upstream (PRs, issues, comments,
  Mesa reports) until our gains have tapered off and the card runs at or near its theoretical capacity (judged with
  the ceiling table in finding 17). Until then patches only collect in the Upstream backlog; don't propose posting them.
- **Target layer: ggml-vulkan.** Not SYCL (finding 05). Driver/compiler problems (Mesa ANV, its Intel
  compiler) get a precise upstream bug report with a reproducer; we fix them ourselves only if small.
- **Measure, don't guess** (`AGENTS.md`, `docs/methodology.md`). Kernel work: `test-backend-ops`
  correctness first, then kernel-level timing, then llama-bench, then server-level runs.
- **Real workloads decide priority:** agent turns are long prompts (10-60K tokens of context) plus
  a few hundred to a few thousand generated tokens, on Qwen4 and Inkling.

## Now (update this section at the end of every session)
- **Phase:** 4 (decode) in progress, 3 partly done; phase 5 (megakernel) measured and deferred. **The services run our
  fork** (branch `alchemist`, rebased onto b13269, `fork-26b13f2d0` installed with `scripts/install-fork.sh`; rollback
  in finding 11; pre-rebase branches kept locally: `alchemist-b13235-backup`, `alchemist-b13253-backup`,
  `alchemist-b13259-backup`). Since b13269 upstream compiles shaders at first use (shaderc): GLSL errors show up as an
  abort the first time a pipeline is used, not at build time.
- **Inkling placement** (maintainer's decision 2026-12-13, applied): experts of layers 0-6 and 17-23 on the CPU, peak
  14,441 MiB at 195K tokens (budget ~14,659); backup `inkling.env.bak-2026-12-13`; `configs/` matches.
- **Distance from capacity (finding 17's method; update every session with `scripts/decode_ceiling.py`;
  inputs in `results/2026-12-14-a770-power-depthmix/ceiling/`):**

  | model, depth | MB/token | ceiling @408 GB/s | measured tg64 | % of @408 | % of @560 GB/s |
  |---|---|---|---|---|---|
  | Inkling, short / 16K / 32K | 3,357 / 3,753 / 4,039 | 122 / 109 / 101 tok/s | 35.14 / 32.36 / 30.55 | 29 / 30 / 30% | 21 / 22 / 22% |
  | Qwen4, short / 16K / 32K (+309 MB on the CPU) | 2,800 / 2,978 / 3,156 | 94 / 91 / 88 | 24.59 / 25.24 / 25.27 | 26 / 28 / 29% | 21 / 23 / 24% |

  Inkling's token (28.5 ms): weight mat-vecs 15.8 ms at 189 GB/s (7.3 ms at 408), 944 other dispatches 9.15 ms
  (largest: depth mix 1.86 + 0.52, short conv 1.46, RMS_NORM+MUL 1.02, MoE routing 0.65, rotation kernels ~1.9 in
  all), attention 1.7, loop controllers 1.4. Qwen4 short is noisy this time (24.59 ± 5.65; 26.6-28.5 before; nothing
  changed for Qwen4). Not near capacity: the upstream gate stays closed.
- **Last session (2026-12-14, finding 20):** rebased onto b13269 (26510 tests; 26538 after this session's commits).
  **Inkling +4.7% decode** (tg128 33.83 -> 35.40; +4.1% at 16K): the K/V/Q/post-attention rotation chains of the
  quantized KV cache run as one kernel each (`rot_fused.comp`), 1,500 -> 1,312 barrier levels per token. Depth mix
  tail kept in registers (+0.25%). Rejected: the depth mix over several workgroups (-4.3% two dispatches, -2.7% grid
  barrier: latency-bound), a wider graph_optimize window (fewer barriers, slower), more rows per workgroup for the
  MoE mat-vecs. Inkling vs stock now +118% decode (16.2 -> 35.4).
  New tools: `scripts/vk_sync_levels.py` (barrier groups vs true dependency depth, with the fork's
  `GGML_VK_SYNC_LOGGER_SRCS=1`), `GGML_VK_PERF_LOGGER_CONCURRENT=1` profiles, `scripts/gpu_pm_sample.sh` (clock, RC6,
  power around a command), `scripts/gpu-pm-knobs.sh` (root; switches the power knobs from a control file).
- **Waiting on the maintainer:** the power-knob measurements (finding 19; decision "measure, then recommend"). In a
  separate terminal: `sudo $HOME/Work/alchemist-llm/scripts/gpu-pm-knobs.sh <control file>` (blocks; Ctrl-C restores
  everything), then `results/2026-12-14-a770-power-depthmix/pm_ab.sh` runs the Qwen4 service A-B-B-A over
  `ignore_eff powersave floor1800 floor2400 forcewake` (and `fw_floor2400` as reference). Then recommend, finish
  `scripts/llama-gpu-awake.sh` + `configs/systemd/llama-gpu-awake.service` (drafts, dry-run tested only) and let the
  maintainer install it. Noticed, not investigated: Inkling on the service still reasons with `reasoning_effort: none`.
- **Next session:** (1) the power knobs above (needs the maintainer at the start). (2) MoE mat-vecs: 7.9 ms of
  Inkling's token at 144-175 GB/s (NVFP4 3.6 ms, IQ3_XXS 2.7, IQ2_S 1.5); rows per workgroup and wider loads are
  exhausted; try a repacked expert layout (16-byte aligned loads, scales separate) or several experts per workgroup.
  Dense q8_0 at 252 GB/s (4.4 ms) is the next. (3) Remaining critical path: short conv (1.46 ms), Q's rotation
  (128x128 load; precompute the rotated Q weights?), the MoE routing chain. (4) Long-context attention (finding 18).
  Open small leads: Qwen4's `hc_*_down_inject` mat-vec takes 3-4x its isolated time in the model; the fork's
  RMS_NORM+MUL is slower than stock's for 4 rows (MTP verification).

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
      to gain from reordering); loop controller, rel bias, MUL_MAT_ID → MUL for NVFP4 (+9.5%); dynamic-tap short conv
      (+1.6%, finding 18); depth mix + next norm (+0.5%, finding 19); KV rotation chains (norm -> rotation ->
      SET_ROWS/MUL, +4.7%, finding 20). Left: 944 small dispatches per Inkling token (~9.2 ms), 1,312 barrier levels
      vs a true depth of 962; the depth mix stays in one workgroup (split versions lost 3-4%, finding 20).
- [~] GPU power management with CPU experts (finding 19): i915/GuC clock-down and wake-ups cost the Qwen4 service ~20%
      and all of the fork's gain; holding forcewake + a 2400 MHz floor recovers it (+37 W while held). Maintainer
      chose "measure, then recommend" (2026-12-14): the cheaper knobs are still unmeasured (needs the root helper);
      draft helper + unit in `scripts/llama-gpu-awake.sh`, `configs/systemd/llama-gpu-awake.service`, not installed.
- [x] SIMD16 for small reduction shaders on Alchemist (finding 14): rms_norm (+14.7% Inkling decode, +13.6% prompts,
      +7% Qwen4 decode), depth mix, topk_moe. Rest checked in finding 15: nothing large left (scalar FA already avoids
      subgroup ops on Intel).
- [x] Inkling placement for the VRAM budget (findings 13, 15): experts of layers 6 and 17 also on the CPU, applied.
- [~] MoE mat-vec bandwidth (findings 14, 15): IQ grid tables out of shared memory (IQ2_S 2.6x), NVFP4 word loads,
      q6_K workgroups, no MMVQ for small one-token q8_0 (+12.5% Inkling, +9.2% Qwen4). Left: NVFP4/IQ3_XXS still
      ~125-155 GB/s in the model (needs more loads in flight). Wider loads alone gave nothing (finding 16), nor more
      rows per workgroup (finding 20: 4 is best; NVFP4 at 8 -0.2%). Next: a repacked expert layout.
- [~] Flash-attention decode (findings 16, 18): the 4-row GQA tile spilled registers (92 -> 20 µs at 256 cells), more
      KV splits (+6.8% Inkling decode, +11.7% at 16K); a 3-row tile above 8K cells (32K call 695 -> 580 µs, +1.8% at
      32K). Left: still instruction-bound (~160 GB/s at 32K); the interleaved KV-cache layout costs ~30%.
- [x] Decode ceiling table (finding 17, `scripts/decode_ceiling.py`): both models at 27-30% of 408 GB/s.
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
- **Vulkan: fused KV rotation chains** (finding 20, +4.7% Inkling decode): `rot_fused.comp` and the graph_optimize
  pull, with ROT_FUSED tests; patch 0002 in `results/2026-12-14-a770-power-depthmix/fork-patches/` (0001: depth mix
  tail in registers). Generic to any model using `cache_k_rot`/`cache_v_rot` with quantized KV; upstream will ask
  for other vendors and the f16 cache path.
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
- **Vulkan: 3-row flash-attention decode tile for GQA 3 above 8K cells on Alchemist; Inkling 2 dynamic-tap short conv
  fusion** (finding 18), with perf/eval cases for Inkling's biased attention in the KV-cache layout. Patches in
  `results/2026-12-13-a770-fa-longctx/fork-patches/`. The short-conv one is a port of CUDA #33060 and vendor-neutral;
  the tile is gated on Alchemist.
- **Vulkan: Inkling 2 depth mix with the next sublayer's norm fused** (finding 19): one dispatch for depth mix +
  `RMS_NORM -> MUL(weight)`, with DEPTH_MIX test cases for the tail and q8_0 mat-mul cases for n = 1-4. Patch in
  `results/2026-12-14-a770-inkling-fusions/fork-patches/`. Vendor-neutral; CUDA doesn't have this tail yet.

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
