# Project Moonshot roadmap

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
- **Stay current with upstream** (maintainer's decision, 2026-12-15): rebase the fork onto each newer llama.cpp
  release when we notice it (backup branch, full tests, tg check), and ask the maintainer to update Mesa/Vulkan/kernel
  packages when newer ones exist; details in `AGENTS.md`.
- **Target layer: ggml-vulkan.** Not SYCL (finding 05). Driver/compiler problems (Mesa ANV, its Intel
  compiler) get a precise upstream bug report with a reproducer; we fix them ourselves only if small.
- **Measure, don't guess** (`AGENTS.md`, `docs/methodology.md`). Kernel work: `test-backend-ops`
  correctness first, then kernel-level timing, then llama-bench, then server-level runs.
- **Real workloads decide priority:** agent turns are long prompts (10-60K tokens of context) plus
  a few hundred to a few thousand generated tokens, on Qwen4 and Inkling.

## Now (update this section at the end of every session)
- **Session 16, [finding 43](findings/43-inkling-split-fresh-tasks.md).** Phase 4. 51 fresh tasks from 50 repositories, hidden checks, plan committed first. Inkling's automatic split solved 27, pinned layers 26
  (+2.0 points, 95% interval -9.6 to +13.9), 1.20× as fast on tasks both solved. Neighbour placements 32 and 28. No sign of a quality loss. **But two of 16 split servers hung the GPU**, and one returned an answer from broken state.
  Local `moonshot-s16` (5b08dca69) on b13880, patch in the [archive](../results/2026-12-31-s16/NOTES.md). `moonshot-s15` is unchanged.
- **Next session: the hang of the split.** With the maintainer at home: reproduce it under agent load (b13874 against b13880, arenas on and off), find the cause, give every wait a time limit that ends the server without an answer.
  Then hours of agent load without a hang, and count graph arenas in the automatic budget. No new quality runs before that.
- **Recommendation to the maintainer: no Inkling split trial yet**, not even a limited one. This replaces Session 15's recommendation.
- **b13880 and later:** graph arenas (#31156) put both Inkling setups over 12,192 MiB. Any upgrade of the services needs `LLAMA_GRAPH_ARENAS_DISABLE=1` or a smaller placement.
- **[Pre-Session 16 refresh](findings/42-session16-plan.md).** Local `alchemist` is b13880 (813894daa), backup `alchemist-b13874-backup`. All 29,485 Vulkan tests passed. Recheck split memory after porting across #31156.
- **Session 15, [finding 41](findings/41-inkling-split-agent.md).** Phase 4. Inkling IQ4_XS with split experts against pinned whole layers on Session 6's 21 coding steps, twice: 35.2 → 45.1 correct steps per hour
  (1.28×; 1.30× and 1.26×), about 1.2× for equal work. Solved 12 against 15 of 21. Neighbour placements solved 15 (split) and 14 (layers), so placement matters and the default quality gap remains open.
  The automatic budget holds (≤ 11,910 of 12,192 MiB up to 194K tokens), 66 minutes of mixed load without a fault, 29,460 Vulkan tests. Local `moonshot-s15` (1a6ba3197) on b13874, patch in the
  [archive](../results/2026-12-31-s15/NOTES.md). Session 15 ended on b13874 (7a5ab575f), backup `alchemist-b13871-backup`.
- **Session 14, [finding 39](findings/39-inkling-split-experts.md).** Phase 4. Inkling IQ4_XS with single experts split between CPU and GPU, at equal peak VRAM and 196,608 context: 12 held-out coding turns
  103.9 → 77.1 s (1.35×, ≤ 11,961 MiB) and 90.3 → 74.6 s (1.21×, ≤ 14,144 MiB). Cached follow-ups 1.24 to 1.45×. A 63K cold prompt is a tie (1.03× and 0.996×). 186K tokens fit and work at the lower ceiling.
  29,460 Vulkan tests, KL within ordinary GPU and batch variation. Local branch `moonshot-s14` (aee20f962 on b13852), patch in the [archive](../results/2026-12-31-s14/NOTES.md). `moonshot-s12` is unchanged.
- **Remote operation until the maintainer is home.** Stay on the running kernel. Kernel update (linux-omarchy 7.3.11-2), reboot, suspend, resets and device-loss tests wait. Afterwards repeat the baselines listed in the Session 14, 15 and 16 archives.
- **Waiting on the maintainer:** pinned weights (`-lm none`) for the Inkling service, which improved turn throughput 7 to 8% on the research build for 8,023 MiB more resident system memory.
- **Release state, [finding 38](findings/38-session14-plan.md).** The pre-Session 14 fork was b13852 (efdb27839), backup `alchemist-b13850-backup`. Not deployed or published.
- **Session 13, [finding 37](findings/37-iq-shader-choice.md).** Phase 4. Inkling's decode is restored on current upstream: IQ3_XXS tg128 34.1 → 42.0 tok/s (b13728 41.5, installed 37.5), pp512 485,
  Qwen4 equal. Cause: upstream's new integer shaders for the IQ types were chosen where they are slower on Alchemist. 29,457/29,457 Vulkan tests. On the fixed b13849 build with IQ4_XS service settings generation was
  +6 to +10% and longer prompts +3 to +5% against the installed build. Session 13 ended on b13850 (`e511f7318`). Backups: `alchemist-b13728-backup`, `alchemist-b13849-candidate`, `alchemist-b13849-fixed`.
  [Archive](../results/2026-12-30-s13/NOTES.md).
- **Session 12, [finding 35](findings/35-split-daily-use.md).** Phase 4. The split experts are now usable: the long-prompt loss is gone (8K -5%, 52K equal, 135K -3%), the expert budget
  chooses itself and a full 262K context stays under the desktop reserve (12,113 of 12,192 MiB), and 65 minutes of mixed load found no fault. Decode at 262K 24.7 → 17.4 ms/token (1.42×).
  Agent on Session 6's 21 steps, twice: 58.3 → 71.5 correct steps per hour (1.23×); each arm solved 16 of 21, partly different ones. Known limit: a host stall of ~20 s or more ends the server.
  Fork rebased onto b13728 (28,919 Vulkan tests; Inkling tg128 41.5 vs 37.5 installed, Qwen4 noisy, no loss). [Archive](../results/2026-12-26-s12/NOTES.md).
- **Pending maintainer decisions.** Installing a refreshed fork, publishing local fork branches and trying the Qwen4 split as a service remain separate decisions.
  If approved later, compare the actual services with rollback available, use `profile/mixed.counts` and watch false completions (4 vs 2 of 21).
  Leave suspend/resume testing until the maintainer is home.
- **Session 11, [finding 34](findings/34-split-experts.md).** Qwen4's experts are now split one by one: the GPU runs the resident ones while the
  CPU computes the misses, inside one Vulkan graph. Research branch `moonshot-s11` (`bc1a55382`, on b13719, published in the fork; patch in the archive). At the
  Session 10 control's peak VRAM and 262K context: MTP3 25.8 → 19.5 ms/token, serial 36.9 → 26.1, coding-turn replay 96.1 → 80.7 s (1.19×),
  300-600 token cold prompts -26 to -32%. The overlap alone is 7.6-8.8% of decode. A 52K prompt is 5% **slower**. Run-time expert swaps are
  rejected in simulation. No agent evaluation. [Archive](../results/2026-12-25-s11/NOTES.md).
- **Pre-Session 11 refresh, [finding 33](findings/33-refresh.md).** `alchemist` is b13719
  (`71fe491ed`, 28,911/28,911 Vulkan tests). The previous tip `3ab5a2feb` is kept locally as `alchemist-b13681-backup`.
  Session 11 ran from [this prompt](session-11.md).
- **Session 10, [finding 32](findings/32-pinned-offload.md).** The Inkling regression was fixed on b13681.
  Research branch `moonshot-s10` (`365dffd91`; patch in
  the archive). Qwen4 with pinned host weights, offload threshold 288 and batched CPU expert transfers: coding-turn shapes 171.1 → 156.5 s
  (-8.6%), cold 262,000 tokens 934 → 659 s. Preplanning alone, the 256x2 shader and upstream's MoE cache are rejected.
  [Archive](../results/2026-12-23-s10/NOTES.md).
- **New research control (Qwen4):** `-lm none`, `GGML_OP_OFFLOAD_MIN_BATCH=288`, `GGML_MOONSHOT_PLAN=4`, `LLAMA_ADMIT=2`, with the same
  5376 MiB fit target, `LLAMA_UBATCH_MAX=4096`, `-b 8192 -ub 1024`, q8_0 KV and MTP3. 288 only makes sense with `-lm none`.
- **Phase:** 4 (decode) in progress, 3 partly done; phase 5 (megakernel) measured and deferred. **The services use our
  fork** (production b13312, `fork-e22e09ea4` installed with `scripts/install-fork.sh`; rollback
  in finding 11; pre-rebase branches kept locally: `alchemist-b13235-backup`, `alchemist-b13253-backup`,
  `alchemist-b13259-backup`, `alchemist-b13269-backup`, `alchemist-b13298-backup`, `alchemist-b13312-backup`,
  `alchemist-b13326-backup`, `alchemist-b13338-backup`, `alchemist-b13345-backup`, `alchemist-b13359-backup`). The `alchemist`
  branch was on b13465 until session 10 (fork d6d660faf, backups alchemist-b13397-backup, alchemist-b13411-backup, alchemist-b13442-backup and alchemist-b13450-backup) with generated epilogues off on Alchemist by default (Inkling tg128 40.31 vs 38.17 installed). Shaders compile at first use
  (shaderc): GLSL errors show up as an abort the first time a pipeline is used, not at build time.
- **GPU helper installed** (2026-12-15, maintainer): `llama-gpu-awake`, forcewake + 2400 MHz floor while llama-server
  works (`FORCEWAKE=1`). Service numbers from now on are with it; llama-bench doesn't trigger it. Off:
  `sudo systemctl disable --now llama-gpu-awake`.
- **Inkling placement** (maintainer's decision 2026-12-13, applied): experts of layers 0-6 and 17-23 on the CPU, peak
  14,441 MiB at 195K tokens (budget ~14,659); backup `inkling.env.bak-2026-12-13`; `configs/` matches.
- **Serial ceiling, finding 29** (b13411, mean tg64, 2K / 16K / 32K). Inkling uses 3329.9 MB of active GGUF weights plus measured KV bytes, including weights omitted by the logger. Qwen4 uses 20 CPU layers and the prior 3.70 ms CPU allowance.

  | model | GPU MB/token | ceiling @408 GB/s | tg64 | % @408 | % @560 |
  |---|---|---|---|---|---|
  | Inkling | 3504 / 3753 / 4039 | 116 / 109 / 101 | 38.92 / 35.75 / 32.94 | 33 / 33 / 33 | 24 / 24 / 24 |
  | Qwen4 | 2821 / 2977 / 3155 | 94 / 91 / 88 | 28.22 / 25.58 / 26.18 | 30 / 28 / 30 | 25 / 23 / 24 |

- **Planning update (2026-12-15):** [Project Moonshot research proposal](moonshot.md) added. Finding 17 now cites
  Inkling Q5_K for the 408 GB/s reference. The decision to build a full engine remains open.
- **Previous benchmark session (2026-12-15, finding 22):** rebased onto b13312 (26717 tests). **Repacked q8_0 / IQ3_XXS weights
  measured with a standalone kernel from VRAM: ~0.7 ms per token, under the 1 ms bar; not implemented** (design in
  `results/2026-12-15-a770-repack/repack/DESIGN.md`). IQ3_XXS isn't LUT-bound. **Lean one-token q8_0 mat-vec: Inkling
  +4.2%, Qwen4 +3.0% (+4.8% at 16K).** **KV Hadamard rotations as a fast transform: Inkling +1.8%.** Depth mix
  (3 µs alone, 21.5 in the model) and MoE routing are waiting/serialization costs, not kernels to tune.
- **Moonshot Session 2, [finding 24](findings/24-perfect-draft.md).** On the deployed b13312 revision,
  perfect width-seven replay reached 76–78 tok/s over the first 24 timed commits at short/16K/32K,
  versus 24–26 serial and 30–31 MTP. Free proposals at MTP's actual acceptance lengths reached 35–37.
  Dense mat-vec through nine rows raised width eight from 32.12 to 63.36 tok/s in an isolated build
  (26717/26717 tests). Seven still wins. No production patch. At 16K a longer greedy replay diverged at token index 28. See the matched controls and logits in
  [the session archive](../results/2026-12-15-perfect/NOTES.md). The helper was active for server runs.
  The current ceiling table uses separate b13345 llama-bench controls with Qwen4 -ncmoe 20.
- **Moonshot Session 3, [finding 25](findings/25-coding-turns.md).** Phase 4 continues alongside phase 3.
  Preserved the prior research. Fork rebased onto b13338 (901d3e0c7, 26744 Vulkan tests).
  No clear tg128 loss. No relevant upgrade listed locally. Installed b13312 remains unchanged.
  Hybrid copying after six matches lost on twelve short tasks. A stricter selector helped a held-out
  32K cached file edit (4.47 to 3.33 s), barely changing cold time (118.99 to 117.90).
  Returning a unique replacement instead of a file cut one short cold request from 6.39 to 2.95 s.
  See [traces and scripts](../results/2026-12-15-turns/NOTES.md). Both user units inactive as found,
  helper active. No deployment pending.
- **Moonshot Session 4, [finding 26](findings/26-agent.md).** Phase 4 and phase 3 continue.
  Rebased onto b13345 (a8f8e2723), 26749 Vulkan tests passed. No package update listed locally.
  Inkling tg128 37.95 versus 38.13 installed warrants a backup comparison. No deployment.
  Four small supplied edits 44 to 15 s. Guided protocol fixed, eight tasks 48 to 29 s by keeping
  host experts on CPU. Cold 60K 225 to 203 s. Shorter checkpoints help branches, cost cold time.
  [Raw data and reproduction](../results/2026-12-15-agent/NOTES.md). Model services inactive as found,
  helper active. Deployment remains a maintainer decision.
- **Moonshot Session 5, [finding 27](findings/27-general.md).** Phases 3 and 4 continue.
  Fork b13359 (568655766), 26760 Vulkan passes, research build 26717. Inkling tg128
  37.95 versus 38.16–38.17 on b13338. Keep production unchanged. No relevant upgrade
  listed locally. Strong patch comparison 1.32×, sequences 1.58×, import index 1.48×
  over exploration. Restored and fresh continuations diverged. [Archive](../results/2026-12-15-general/NOTES.md).
- **Moonshot Session 6, [finding 28](findings/28-realistic.md).** Phases 3 and 4 continue. Fork on b13397; backend suite passed on the final
  code (see the archive). 21 held-out steps from real repositories: identical-work replay 1.24× (prefill 1.55×, decode unchanged),
  best agent/inference pairing 1.59× correct per hour, predeclared index combination 0.88× (one harness step lost 666 s).
  Checkpoint restore is bitwise exact; finding 27's divergence was batch cuts. Two-lane CPU/GPU prefill 1.33× loses to large
  ubatches. Attention dequantize-once +2.4% prefill. Inkling loss bisected to upstream #33830 (−0.55%).
  Research branches `moonshot-lanes`, `moonshot-ubatch`, `moonshot-fa` (patches in the archive). [Archive](../results/2026-12-16-real/NOTES.md).
- **Session 7, [finding 29](findings/29-decode.md).** Adaptive guided led at 1.55× correct steps/hour. Installed guided solved most. Four drafts saved only 2.2 s per 1336 s replay. Keep three.
- **Maintainer decision pending.** [Memory follow-up](findings/29-decode.md#adaptive-memory-follow-up) confirmed ENOMEM. Fit target 5376 MiB and adaptive cap 4096 completed 262080 tokens in both orders at 10636 MiB peak across depths. Revised replay 1.11×, all outputs matched. Production unchanged.
- **Session 8, [finding 30](findings/30-planner.md).** Phases 3 and 4 continue. Bounded guidance achieved 1.42× versus installed exploration on prior steps but lost one correct step versus installed guidance. Both agents stalled on sustained maintenance. The 256×2 workgroup cut 260×8192 from 19.74 to 13.67 µs in-model with no consistent whole-turn gain. Keep production b13312 and MTP3. No deployment recommended. [Archive](../results/2026-12-17-s8/NOTES.md).
- **Session 9 follow-up:** the b13442/b13465 Qwen4 serial comparison remained noisy (26.05/26.56 tok/s). Planner and full-context validation remain research work; see finding 31. No relevant package update was listed in the local database.
- **Fork queue:** (1) resolve the b13679 Inkling regression and validate the planner
  against the resulting upstream baseline. (2) The
  dispatch count: Inkling's 944 non-mat-vec dispatches cost 8.3 ms, several of which mostly wait (depth mix, routing);
  measure what the barriers cost (sync logger) and what further fusion or reordering would save. (3) The fork's
  RMS_NORM+MUL slower than stock's for 4 rows (MTP verification). (4) Long-context attention (finding 18). Revisit the
  repack only once ~0.7 ms is a bigger share of the token.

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
- [x] Compare the quality of the Inkling split on new tasks, several placements per arm ([Session 16](session-16.md), findings 41–43): 27 against 26 of 51.
- [ ] Find and fix the GPU hang of the split server (finding 43). Blocks any trial.
- [x] Validate Inkling split memory, stability and correct agent steps per hour (Session 15, finding 41): 1.28×, 12 against 15 of 21 solved.
- [x] Test Inkling split experts at equal peak memory and full context (Session 14, finding 39): coding turns 1.21-1.35×.
- [x] Inkling split: automatic budget, agent comparison and soak (finding 41).
- [x] Restore Inkling decode on b13849 or newer (findings 36, 37) before extending the split to Inkling.
- [~] Op fusion for decode (findings 04, 12, 13, 14). Done: add+RMS-norm partials on Alchemist (+3.2% Inkling);
      Inkling row clip, SITU, depth mix, short conv (+15.8%); barrier placement checked (true dependencies, nothing
      to gain from reordering); loop controller, rel bias, MUL_MAT_ID → MUL for NVFP4 (+9.5%); dynamic-tap short conv
      (+1.6%, finding 18); depth mix + next norm (+0.5%, finding 19); KV rotation chains (norm -> rotation ->
      SET_ROWS/MUL, +4.7%, finding 20). Left: 944 small dispatches per Inkling token (~9.2 ms), 1,312 barrier levels
      vs a true depth of 962; the depth mix stays in one workgroup (split versions lost 3-4%, finding 20).
- [x] GPU power management with CPU experts (findings 19, 21): i915/GuC clock-down and wake-ups cost the Qwen4 service
      ~25% (Inkling ~11%). All knobs measured; recommended: forcewake + 2400 MHz floor only while llama-server works
      (`scripts/llama-gpu-awake.sh`, `configs/systemd/llama-gpu-awake.service`); installing it is the maintainer's call.
- [x] SIMD16 for small reduction shaders on Alchemist (finding 14): rms_norm (+14.7% Inkling decode, +13.6% prompts,
      +7% Qwen4 decode), depth mix, topk_moe. Rest checked in finding 15: nothing large left (scalar FA already avoids
      subgroup ops on Intel).
- [x] Inkling placement for the VRAM budget (findings 13, 15): experts of layers 6 and 17 also on the CPU, applied.
- [~] MoE mat-vec bandwidth (findings 14, 15): IQ grid tables out of shared memory (IQ2_S 2.6x), NVFP4 word loads,
      q6_K workgroups, no MMVQ for small one-token q8_0 (+12.5% Inkling, +9.2% Qwen4). Left: NVFP4/IQ3_XXS still
      ~125-155 GB/s in the model (needs more loads in flight). Wider loads alone gave nothing (finding 16), nor more
      rows per workgroup (finding 20: 4 is best; NVFP4 at 8 -0.2%). NVFP4 decoded with ALU ops instead of
      shared-memory tables (+1.7%, finding 21). Next: a repacked layout for q8_0 / IQ3_XXS (16-bit loads only today).
- [~] Flash-attention decode (findings 16, 18): the 4-row GQA tile spilled registers (92 -> 20 µs at 256 cells), more
      KV splits (+6.8% Inkling decode, +11.7% at 16K); a 3-row tile above 8K cells (32K call 695 -> 580 µs, +1.8% at
      32K). Left: still instruction-bound (~160 GB/s at 32K); the interleaved KV-cache layout costs ~30%.
- [x] Decode ceiling table (finding 17, `scripts/decode_ceiling.py`): both models at 27-30% of 408 GB/s.
- [x] Count the xe FA scratch in memory planning (finding 13): reserved in the compute buffer.
- [ ] Loop-aware `--fit` / `--n-cpu-moe` (finding 03): small upstream patch.
- [~] Qwen4 prompt processing is bound by copying CPU-resident experts over PCIe (finding 08/09):
      expert placement, hotness, prefetch. Session 11's prototype places by expert and leaves rarely used ones to the CPU (finding 34).
- [~] Split a layer's experts between GPU and CPU with overlap (finding 34): works for Qwen4 decode and prompts in the research branch.
      Long prompts, automatic memory, stability and an agent evaluation done (finding 35). Left: a trial as the service, Inkling.
- [ ] Smaller: repack NVFP4 to an integer format at load (~7% of Inkling decode); DSpark speculative
      decoding for Inkling (PR #32218); xe kernel driver vs i915; OpenVINO backend.

### Project Moonshot feasibility experiments

- [x] Measure sustained VRAM reads and Q5_K stages (finding 23).
- [x] Bound verification throughput on a matched Qwen4 prefix with perfect drafts (finding 24).
- [x] Measure proposal coverage and end-to-end gains on synthetic coding turns (finding 25).
- [x] Measure validated multi-step edits, prompt reuse, recovery and latency through passing tests.

- [x] Diagnose full-context device loss and retest with desktop headroom (finding 29 follow-up).
- [x] Re-measure four cells twice and replay MTP widths (finding 29).
- [ ] Validate guided edits and context selection on unseen repositories with a strong patch baseline.

### Phase 5: A decode megakernel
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

- **Vulkan: NVFP4 mat-vec decode with ALU ops on Intel Alchemist** (finding 21, +1.7% Inkling decode): E2M1 values and
  UE4M3 scales placed in fp16 bits instead of shared-memory tables. Patch in
  `results/2026-12-14-a770-power-moe/fork-patches/`. Exact only where fp16 denormals are kept; upstream would gate it
  on `shaderDenormPreserveFloat16` (or the absence of FTZ) rather than on Alchemist, and ask about other vendors.

- **Vulkan: lean one-token q8_0 mat-vec on Intel Alchemist; KV-cache Walsh-Hadamard rotations as a fast transform**
  (finding 22, +4.2% / +1.8% Inkling decode, +3% Qwen4). Patches in `results/2026-12-15-a770-repack/fork-patches/`.
  The fast transform is vendor-neutral (needs subgroup shuffle) and also applies to upstream's unfused rotation path in
  principle; upstream may prefer an explicit "this is a Hadamard matrix" marker from llama-kv-cache over content
  detection in `set_tensor`. The lean q8_0 shader is gated on Alchemist; other GPUs untested.

- **Vulkan: `TOP_K` scratch bounded by processing rows in batches** (finding 35): it grew with rows × columns, ~930 MiB per context for Qwen4's attention index at 237K cells. Vendor-neutral, with test
  cases, 0.5% (noise) at 32K. Commit `844241860` in `results/2026-12-26-s12/patches/`. The easiest to send from Session 12.
- **llama: measure a grown ubatch's graph with its assigned backends** (finding 35), on top of our own admission patch (finding 29). Commit `e6f0edbe1` there.
- **Mesa/ANV: an event set after a compute write needs a later dispatch before the flush happens** (finding 35). Needs a small reproducer (`ev.cpp` of Session 11 is a start).

- **Vulkan: choose the dequant mat-vec for IQ types where MMVQ is slower on Alchemist** (finding 37, +21% Inkling decode over b13849): patch 0001 in `results/2026-12-30-s13/patches/`. Small, gated on Alchemist, fixes a
  regression from #34121. Skipping spirv-opt (0003, +1.6%) is separate and depends on the Mesa version.

## Ending a session
Every session should leave the next one (human or agent) able to start without re-deriving anything:
1. Raw output in `results/<session>/` with `sysinfo.txt` and a short `NOTES.md`; update `results/README.md`.
2. Conclusions in `docs/findings/NN-*.md` (update the index and, if it changes the summary, `README.md`).
3. Tick boxes here and rewrite the **Now** section: phase, what the last session did, what the next one
   should do, and anything waiting on the maintainer.
4. Follow AGENTS.md to commit, push, merge through a PR and delete the merged feature branch automatically.
5. Restart any model service that was stopped, and check `journalctl -k -b 0 | grep -c 'Machine Check'`.
6. Tell the maintainer in plain words: what was done, what was learned (with numbers), what the next
   session should be, and which decisions are theirs.

## Hardware for comparison
A cheap Battlemage card (B580) would show which fixes are Alchemist-specific; upstream maintainers
will want that distinction.
