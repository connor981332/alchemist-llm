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
- **Phase:** 3 starting (phase 2 done: fix in the fork, upstream PR deferred to the backlog).
- **Last session (2026-12-12, finding 10):** `-ub 2048` at the services' real settings (Qwen4: prompts +20-36%,
  generation -16% because `--fit` moves ~6 more expert layers to the CPU; Inkling: prompts +8-14%, generation
  unchanged). Phase 2 cause found by in-model bisection: the coopmat **f32** matmul pipelines (and a side effect
  on neighbouring dispatches). Fix: scalar f32 matmul on Alchemist, Inkling tg128 +9.9%, pp -1.0%, 26350/26350
  tests, committed on the fork's `alchemist` branch. Probe: the Intel "xe" flash attention path forced on for the
  A770 gives pp512 at 32K +140% (Inkling) / +41% (Qwen4) with f16 KV. `bench.sh` now keeps llama-server's log.
- **Decisions (2026-12-12):** fork first, upstream later (see Principles and the Upstream backlog). `-ub`: Inkling
  moves to 2048 (prompt gain, no generation cost); Qwen4 stays at 1024, because agent turns on a cached prefix
  add few prompt tokens and the 16% generation loss outweighs the prompt gain there.
- **Next session:** phase 3, first item: make the xe FA path usable on discrete Xe1 for the services (q8_0 K/V
  in prefill, prompts only, fix the 4 FLASH_ATTN_EXT tolerance misses, tune for the A770), measured with
  `kernel_bench.sh -c 32768` and llama-bench `-d 32768 -ctk q8_0 -ctv q8_0`, then server level.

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
- [ ] XMX flash attention on discrete DG2. The Intel "xe" FA path already has 8x8x16 settings for Xe1 but
      requires UMA there; coopmat1 FA requires a 16x16x16 shape that DG2 lacks. Forced on (finding 10): pp512 at
      32K +140% Inkling / +41% Qwen4 with f16 KV; needs q8_0 KV support, prefill-only use, precision fixes. Measure with pp512 at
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
