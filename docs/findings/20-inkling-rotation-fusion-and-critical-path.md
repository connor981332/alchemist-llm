# 20. Inkling's critical path: the KV rotation chains fused (+4.7%); the depth mix stays in one workgroup

Session 2026-12-14, raw output in [`results/2026-12-14-a770-power-depthmix/`](../../results/2026-12-14-a770-power-depthmix/).
Fork `alchemist` rebased onto b13269 (upstream's runtime shader compilation with shaderc; no conflicts, no other
ggml-vulkan change relevant here), Mesa ANV, i915, A770 16 GB. Full test suite 26538/26538.

## Short answer
- **Kept, rotation fusion (fork `239cab510`): Inkling decode +4.7%** (tg128 33.83 -> 35.40), +4.1% at 16K (31.31 ->
  32.61), prompts level. The quantized KV cache rotates K, V and Q with small f32 Hadamard matrices. Each attention
  layer used to run them as chains of separate dispatches, one barrier level each:
  - K: L2_NORM -> SCALE -> MUL_MAT 128x128 -> SET_ROWS
  - V: RMS_NORM -> MUL_MAT 64x64 -> SET_ROWS
  - Q: MUL -> L2_NORM -> SCALE -> MUL_MAT
  - after attention: MUL_MAT 64x64 -> MUL(gate)

  One kernel (`rot_fused.comp`) now runs a whole chain in one dispatch: a row norm, the rotation of each block, then a
  store, MUL or SET_ROWS (q8_0, f16 or f32). Barrier groups per decode token: 1,500 -> 1,312; true dependency depth
  1,106 -> 962.
- **Negative, depth mix over several workgroups.** Two dispatches with a barrier: -4.3% tg. One dispatch with a grid
  barrier: -2.7%. Per call 23.5 µs became 34-60 µs. A one-workgroup reduction of this size is latency-bound: a trivial
  dispatch already costs 3-5 µs, and the grid barrier's atomics cost more than they save. Kept instead: the tail values
  stay in registers for the normalizing pass (fork `c54509704`), 23.6 -> 22.0 µs per call, +0.25% tg.
- **Negative, a wider reorder window in graph_optimize.**

  | window | barrier groups per token | tg128 |
  |---|---|---|
  | 20 (default, kept) | 1,500 | 33.86 |
  | 160 | 1,425 | 32.44 |
  | 5 or 10 | not measured | -2% |
  | 30 | not measured | noise |

  Fewer barriers by putting more work into each group delays the ops on the critical path.
- **Negative, MoE mat-vec rows per workgroup (task 3).** 4 rows (the default) is best for IQ3_XXS and IQ2_S. NVFP4 is
  3.5% faster per call at 8 rows but loses 0.2% end to end. 16 rows halves the speed of all three. The MoE mat-vecs
  stay at 144-175 GB/s; the lead stays a repacked layout.
- **Not done:** the Qwen4 power-management knobs (task 1). The measurement helper (`scripts/gpu-pm-knobs.sh`, runs as
  root) and the A-B-B-A script are ready. The root helper wasn't started this session, so nothing was measured; a
  draft of the permanent helper (`scripts/llama-gpu-awake.sh` + `configs/systemd/llama-gpu-awake.service`) is in the
  repo, **not installed**.

## Method
- One binary per comparison with an env switch, A-B-B-A llama-bench (pp512, tg128, at depth 0 and 16384, `-r 2`).
  Switch removed after the decision.
- Critical path:
  - `GGML_VK_SYNC_LOGGER=1 GGML_VK_SYNC_LOGGER_SRCS=1` (new fork debug output, commit `26b13f2d0`) prints every
    barrier group with each node's sources;
  - `scripts/vk_sync_levels.py` compares the number of barrier groups with the true dependency depth (ASAP levels);
  - `GGML_VK_PERF_LOGGER_CONCURRENT=1` times each barrier group as it really runs: 31.7 ms per token vs 29.6 real, a
    better view of the critical path than the serialized logger.
- ISA checked with `MESA_SHADER_CACHE_DISABLE=true INTEL_DEBUG=cs`: the rotation kernels are SIMD16 with no spills.

## The rotation fusion in detail
- **Kernel:**
  - one workgroup (128 threads, full subgroups of 16) per row of up to 128 elements and token;
  - prologue: RMS_NORM, or [MUL(weight) ->] L2_NORM -> SCALE, as subgroup sums plus a short loop over the subgroups;
  - each thread computes one output of its D-block (D = 32, 64, 128);
  - epilogue:
    - a store, optionally multiplied by a gate;
    - or SET_ROWS into the cache at the token's index (i32/i64). For q8_0 each thread quantizes its own element,
      with the block's maximum taken over the subgroups that cover it.
- **Graph:** the graph builds K, V and Q's chains far apart. graph_optimize now emits a chain's nodes together once its
  outside inputs are ready (with allocation dependencies on them), and the window loop doesn't pull a chain's head
  early.
- **Kernel versions, per call (logger), measured in the model:**

  | version | K | V | Q | after attention | tg128 |
  |---|---|---|---|---|---|
  | first, shared-memory tree, one thread per q8_0 block | 17.2 µs | 13.3 | 17.1 | 7.0 | 35.28 |
  | final, subgroup sums, per-element q8_0 | 13.7 | 10.1 | 15.6 | 6.9 | 35.40 |

  Q's time is mostly loading the 128x128 matrix. vec4 loads of the matrix were slower (8.4 vs 6.9 µs after attention)
  and were dropped.
- **Prompts:** the fused kernel is for a few tokens. For pp512 the first version lost 2.7% (prompts reached it as
  chains of 512 tokens). The fusion is used only for up to 8 tokens and 256 rows (decode, MTP verification); prompts
  keep the separate ops and are level (435.3 -> 435.4).
- **Qwen4:** has no KV rotations; tg level within its usual spread.

## Where Inkling's token goes now (finding 17's method)
At 35.14 tok/s (tg64; logger times scaled to the real token, 28.5 ms):

| part | time | rate |
|---|---|---|
| weight mat-vecs | 15.8 ms | 189 GB/s |
| other dispatches (944, was 1,085) | 9.15 ms (was 9.6) | |
| attention | 1.7 ms | |
| loop controllers | 1.4 ms | |

The weight mat-vecs split into: dense q8_0 4.4 ms at 252 GB/s; NVFP4 experts 3.6 at 144; IQ3_XXS 2.7 at 175; IQ2_S
1.5 at 150.

Largest other ops:

| op | time |
|---|---|
| depth mix | 1.86 + 0.52 ms |
| short conv | 1.46 |
| RMS_NORM+MUL | 1.02 |
| MoE routing | 0.65 |
| the four rotation kernels | 0.59 + 0.55 + 0.43 + ~0.3 |

## What it means
- **Shortening the critical path pays.** Each removed barrier level saves about 5-10 µs. Removing chains of
  dependent small ops is worth ~1% per 2-3 levels per layer, but only when the fused kernel is not slower than the
  longest op it replaces.
- **What remains of Inkling's critical path:**
  - depth mix and its norm, one workgroup by nature;
  - short conv;
  - Q's rotation (the 128x128 matrix load);
  - the MoE routing chain: SIGMOID, ADD, ARGSORT, GET_ROWS, SUM_ROWS, SCALE, DIV, SCALE, already partly fused.
- **The mat-vecs are now the larger lever again:** 15.8 of 28.5 ms, 7.3 at 408 GB/s. More rows per workgroup doesn't
  help. The open ideas are a repacked expert layout for NVFP4 and IQ formats (aligned 16-byte loads per thread), and
  more experts in flight per dispatch.
