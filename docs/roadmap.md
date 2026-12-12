# Roadmap

## Goal
Make a 16 GB Arc Alchemist card (A770; the work should carry over to A750/A580/A380) a good machine for
local agentic coding, by fixing the open software stack where it falls short and getting those fixes
**upstream**, so every Alchemist owner gets them through normal llama.cpp releases.

The research phase (2026-12) showed the hardware is held back by software: prompt-processing matmuls
run at ~3% of the XMX peak, flash attention never uses XMX, and Inkling decode spends 71% of GPU time on
tiny dispatches. Parameter tuning has mostly been done (findings 01-03). **The remaining big gains need
code changes**, mainly in llama.cpp's Vulkan backend (`ggml/src/ggml-vulkan/`).

## Principles
- **Upstream first.** Patches go to ggml-org/llama.cpp as small PRs with numbers, not into a long-lived
  fork. The maintainer runs the official prebuilt (`llama-update`); a fix helps only once it is released.
- **Target layer: ggml-vulkan.** Not SYCL (finding 05). Driver/compiler problems (Mesa ANV, its Intel
  compiler) get a precise upstream bug report with a reproducer; we fix them ourselves only if small.
- **Measure, don't guess** (`AGENTS.md`, `docs/methodology.md`). Kernel work: `test-backend-ops`
  correctness first, then kernel-level timing, then llama-bench, then server-level runs.
- **Real workloads decide priority:** agent turns are long prompts (10-60K tokens of context) plus
  a few hundred to a few thousand generated tokens, on Qwen4 and Inkling.

## Now (update this section at the end of every session)
- **Phase:** 1 done (2026-12-12). Next: phase 2, plus one tuning check.
- **Last session (2026-12-12):** XMX investigation (finding 08); depth, batch-size and kernel-level
  measurements (finding 09). New tools: `scripts/kernel_bench.sh`, `kernel_bench_summary.py`,
  `vk_profile_classes.py`; `bench.sh` records `GGML_*` env vars. Fork branch `xmx-investigation` (no code changes yet).
- **Next session:**
  1. Tuning check (short): Qwen4 service with `-ub 2048` vs 1024 at its real settings (`bench.sh --server`,
     256K ctx, `--fit`, MTP, short + deep runs), since a bigger compute buffer may move experts to the CPU
     and cost decode speed. Same for Inkling's service. If it wins, propose the config change to the maintainer.
  2. Phase 2: find the cause of the coopmat decode regression. It does not reproduce in isolated kernels
     (finding 09), so bisect in-model: disable coopmat per op type (FA vs small f32 matmuls), check pipeline
     and barrier differences, then patch, test, and measure with llama-bench tg128 A-B-B-A.
  3. Read the Intel "xe" flash attention path (`get_xe_fa_tuning_params`, `ggml_vk_flash_attn` in
     ggml-vulkan.cpp) to scope phase 3's first item.
- **Waiting on the maintainer:** review and merge the branch with findings 08-09; decide whether to try
  `-ub 2048` in the services after step 1.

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

### Phase 2: First upstream patch (small, on purpose)
Learn the upstream review loop on something low-risk.
- [ ] Fix the Inkling decode regression with coopmat on (tg128 16.4 vs 18.5 tok/s with
      `GGML_VK_DISABLE_COOPMAT=1`, finding 08): tiny-n f32 matmuls and flash attention got slower, plus an
      unexplained uniform slowdown of small ops. Alchemist coopmat was enabled upstream in #32706 (2026-12-10).

### Phase 3: XMX kernels for DG2 — the main project
Prompt matmuls run at 3-5 TFLOPS through coopmat vs ~138 TFLOPS FP16 XMX peak (finding 08). At 32K of
context, flash attention is 57-71% of prompt GPU time at 1.0-1.6 TFLOPS (finding 09), so it comes first.
- [ ] XMX flash attention on discrete DG2. The Intel "xe" FA path already has 8x8x16 settings for Xe1 but
      requires UMA there; coopmat1 FA requires a 16x16x16 shape that DG2 lacks. Measure with pp512 at
      `-d 32768` and the kernel benchmark (`kernel_bench.sh -c 32768`).
- [ ] Coopmat matmul tiling for DG2's 8x8x16 shape: no register spills (47-56 per shader on Mesa 26.3.1),
      load B fragments once, larger per-subgroup tiles. Check Mesa 26.2 vs 26.3 for a compiler regression.
      Also explain why MUL_MAT_ID runs ~2x slower in the model than in isolation (routing skew?).
- [ ] int8 XMX (8x8x32 s8 shape, exposed by ANV) for K-quants and Q8_0; today these use DP4A on the
      vector units. Starting point: the RDNA int8 coopmat shader (`mul_mmq_cm1.comp`).

### Phase 4: Decode and placement
- [ ] Op fusion for decode: ~5,200 dispatches/token, 71% of GPU time in tiny ops (finding 04). Rank fusable
      patterns from the perf log; implement one at a time; measure barrier cost on Arc.
- [ ] Loop-aware `--fit` / `--n-cpu-moe` (finding 03): small upstream patch.
- [ ] Qwen4 prompt processing is bound by copying CPU-resident experts over PCIe (finding 08/09):
      expert placement, hotness, prefetch.
- [ ] Smaller: repack NVFP4 to an integer format at load (~7% of Inkling decode); DSpark speculative
      decoding for Inkling (PR #32218); xe kernel driver vs i915; OpenVINO backend.

### Phase 5: Moonshot — a decode megakernel
One persistent GPU program for one model on one card instead of thousands of dispatches. Shows the
hardware's real ceiling even if it never goes upstream.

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
