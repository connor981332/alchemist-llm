# 19. The Qwen4 service: GPU power management eats the fork's gain; Inkling's small-op fusions continue

Session 2026-12-13/14, raw output in [`results/2026-12-13-a770-qwen4-mtp/`](../../results/2026-12-13-a770-qwen4-mtp/)
(Qwen4) and [`results/2026-12-14-a770-inkling-fusions/`](../../results/2026-12-14-a770-inkling-fusions/) (Inkling).
Fork `alchemist` rebased onto b13259 (6 upstream commits since b13253, none in ggml-vulkan), Mesa ANV, i915, A770 16 GB.

## Short answer
- **Why the Qwen4 service didn't gain:** with the experts of 28 of its 41 blocks on the CPU (the service's `--fit`
  placement at 256K context), each token makes 29 GPU->CPU->GPU round trips. While the CPU computes experts the GPU
  idles; i915's GuC SLPC lowers the clock, and each restart pays a wake-up. The fork's GPU work per split is ~15% shorter,
  so its GPU idles a larger share of the token and the governor settles lower (requested clock 1483 MHz for the fork vs
  1933 for stock at 28 blocks; 2067 vs 2400 at 20 blocks). Kernel time per token still drops (perf logger: 33.9 -> 29.4
  ms), but the clock gives it back: llama-bench at the service placement stock ~20.3 vs fork ~20.0 tok/s.
- **Held awake at full clock the gain returns:** with the GPU's forcewake held (debugfs) and the minimum frequency at
  2400 MHz, llama-bench at 28 CPU blocks goes stock 22.29 -> fork 25.86 tok/s (+16%), and **the service generates
  35.2-35.6 tok/s on the fork vs 33.3-33.8 on stock, against ~28 normally**: power management costs the Qwen4 service
  ~20% of its generation speed. Either knob alone recovers only part (forcewake alone: fork 23.2-23.7; floor alone:
  nothing at 28 blocks). Cost: forcewake keeps the GPU out of RC6, idle board power 38 -> 76 W while held.
- **Not fixable from userspace so far:** a spinner dispatch that keeps the EUs busy while the CPU works (counter in host
  memory) worked mechanically but gained nothing (20.27/20.08 -> 19.67/20.00 tok/s): busy EUs don't hold whatever the
  wake path drops.
- **Not the cause:** MTP (draft acceptance 0.617 stock vs 0.618 fork; without MTP the fork is also level: 20.1 vs 19.6),
  the small verification batches (pp2-pp4 level), any one fork commit (all installed builds ~20.1-20.8 at 28 blocks),
  build flags (native stock b13259 = prebuilt).
- **Inkling small ops:** the next sublayer's norm fused into the depth mix (fork `07448a482`): 1,982 -> 1,920
  dispatches, tg +0.5% at short and 16K context, pp512 +0.5%. Moving the attention gate's SIGMOID next to its MUL so it
  fuses lost 1.5%: it had run concurrently, off the critical path. What costs time is barriers on the critical path,
  not dispatches. The depth mix (2.7 ms of the logger's token) is one workgroup per token and gets faster with every
  thread added: the lead is a multi-workgroup depth mix.
- **Service settings stay:** `--spec-draft-n-max 3` is best (2: 26.9, 3: 29.3, 4: 27.9 tok/s); a smaller fit target,
  `-ub 512` or 192K context each move only one block back to the GPU.

## Method
`bench.sh --server` with the service's exact arguments, greedy (`--temperature 0 --seed 1`, new `bench_server.py`
options; it now records draft acceptance), A-B-B-A stock/fork. llama-bench with `-ot` for the service's placement
(`;` separates overrides: `,` makes a sweep). A temporary scheduler-timing patch (`GGML_SCHED_TIMING`, not kept)
printed per-split wait and compute times. GPU state from `/sys/class/drm/card1/gt/gt0/` (`rps_cur_freq_mhz`,
`rc6_residency_ms`) and hwmon energy. The root experiments (`rps_min_freq_mhz`, `i915_forcewake_user`) were run by the
maintainer and reset afterwards. Numbers in the results' `NOTES.md`.

## What it means
- The fork's decode gains only show when the GPU never waits for the CPU. Every model placement with CPU experts
  (Qwen4's service, Inkling's service with 14 CPU layers) loses part of it to power management, and faster kernels
  make the GPU idle more. Measuring at the service placement is now part of judging a kernel change.
- Options, for the maintainer (none applied): (1) a root helper that holds forcewake and raises the floor only while
  a llama service is generating (poll the server's `/slots`), costing ~37 W only while it is busy; (2) the same tied to
  the service's lifetime (+37 W whenever Qwen4 is up); (3) untested knobs: `slpc_ignore_eff_freq=1`, i915 waitboost
  on fence waits.

## Inkling's small dispatches (task 2)
Numbers in [`results/2026-12-14-a770-inkling-fusions/NOTES.md`](../../results/2026-12-14-a770-inkling-fusions/NOTES.md).
- Kept: depth mix + `[VIEW -> CONT ->] RESHAPE -> RMS_NORM -> MUL(weight)` in one dispatch (43 of 119 depth mixes per
  token match; the others feed a concat or a loop controller). Inkling tg128 33.67 -> 33.83, 31.15 -> 31.32 at 16K.
- Rejected: sinking SIGMOID to its MUL (-1.5% tg). The graph_optimize pass groups independent small ops between
  barriers; an op that already overlaps costs almost nothing, and fusing it into a dependent op lengthens the chain.
  Candidates for fusion should be judged by critical-path depth (barrier levels), not dispatch counts.
- Measured: the depth mix's workgroup size (1024 threads 23.1 µs per call, 768 26.1, 512 27.4, 384 32.8): latency
  bound in one workgroup.

## Also measured
- `hc_*_down_inject` (q8_0, m=260, k=8192, 40 calls per token) in MTP's 4-token batches: the dequant mat-vec for n<=4
  is 2-3x faster in isolation, but saved only 0.6 ms per batch in the model: reverted. In the model the op takes 48 µs
  at n=1, 3-4x its isolated time (open).
- The fork's RMS_NORM+MUL is slower than stock's for 4 rows (1947 vs 1498 µs per batch in the pp4 profile; open).
