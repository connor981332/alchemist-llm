# Qwen4 service: why the fork gains nothing (2026-12-13/14)

Question (roadmap Now): in the same-day stock-vs-fork comparison the fork gives Qwen4 +17% decode in llama-bench
(-ncmoe 20) but nothing in the service (256K context, `--fit` puts blocks 13-40's experts on the CPU, MTP x3, -ub 1024).
Builds: stock = upstream b13259 built natively (same flags as the fork; matches the prebuilt b13171 within noise),
fork = `alchemist` rebased onto b13259 (`406405147`). Environment: `sysinfo.txt`. Model Qwen4 UD-Q4_K_XL, q8_0 KV, FA on.

**Answer: GPU power management.** With the experts of 28 blocks on the CPU every token makes 29 GPU->CPU->GPU round
trips. While the CPU computes its experts the GPU idles, and i915/GuC SLPC lowers the clock (and the GPU drops its
forcewake). The fork's GPU splits are ~15% shorter, so the GPU idles a larger share of the token and the governor picks
a lower clock: the kernel gain is spent on a slower clock. Held awake and at full clock, the fork's gain comes back.

## Service, as deployed (greedy `gen` runs: `bench.sh --server ... --bs-args "--temperature 0 --seed 1" --repeat 3`)

| tok/s generated | stock | fork |
|---|---|---|
| MTP x3 (A-B-B-A pairs) | 28.80 / 28.33 | 27.20 / 28.93 |
| no MTP | 20.13 / 20.17 | 19.50 / 19.60 |
| draft acceptance (MTP) | 0.617 | 0.618 |

(`srv-mtp-*`, `srv-nomtp-*`.) Acceptance is the same, so MTP isn't the difference.

## llama-bench at the service placement (`-ot` blocks 13-40 experts to CPU, q8_0 KV; `lb-svc-*`, `placement-*`)

stock 20.0-20.5, fork 19.1-19.9 tok/s tg64: the one-token gain is gone too, so it isn't MTP. Sweep of CPU blocks
(`sweep-ncmoe-*`, ms/token):

| CPU expert blocks | 16 | 20 | 24 | 28 | 32 | 36 |
|---|---|---|---|---|---|---|
| stock | 39.4 | 41.4 | 43.7 | 48.0 | 59.4 | 74.4 |
| fork | 32.9 | 35.4 | 42.4 | 49.0 | 58.1 | 72.3 |

The gain shrinks as more blocks go to the CPU. All installed fork builds are ~20.1-20.8 at 28 blocks (`bisect-*`); an
automatic bisect blamed the topk-MoE SIMD16 commit, but an env A/B on one binary showed no effect (bimodal noise).

## Where the time goes (28 blocks)

- Perf logger, GPU time per token (`perf-{stock,fork}-nc{20,28}.txt`): stock 33.9 ms, fork 29.4 ms. The fork's
  kernels are faster at 28 blocks just as at 20.
- Scheduler timing (temporary `GGML_SCHED_TIMING` patch in ggml-backend.cpp, `schedtiming-*`, `splits-*`): CPU expert
  compute ~8.5 ms/token; the CPU waits ~25.7 ms (stock) vs 26.8 ms (fork) for GPU splits. Per layer the fork's GPU split
  takes ~640 µs at 20 blocks but ~1,150 µs at 28; stock ~750 µs at both.
- Requested GPU frequency during decode (`freq-*`): stock 2400 MHz at 20 blocks, 1933 at 28; fork 2067 and 1483.

## Experiments with the power management (root; maintainer ran the commands; all reset afterwards)

| tg64 tok/s stock / fork, expert blocks on CPU | 20 | 24 | 28 |
|---|---|---|---|
| default (sweep, ms -> tok/s) | 24.2 / 28.2 | 22.9 / 23.6 | 20.8 / 20.4 |
| `rps_min_freq_mhz` 2400 (`minfreq2400-*`) | 24.3 / 28.5 | | 21.8 / 21.35 |
| forcewake held + 2400 floor (`forcewake-*`) | 24.33 / 28.94 | 23.36 / 27.51 | 22.29 / **25.86 (+16%)** |
| forcewake held, floor default 300 (`forcewake-only-*`) | 24.2-24.4 / 28.3-28.6 | | 20.8-21.5 / 23.2-23.7 |

Spread ±0.2 unless shown. Both knobs are needed for the full gain at the service placement.

Service with forcewake held + 2400 floor (`srv-fw-mtp-*`): **fork 35.2-35.6, stock 33.3-33.8 tok/s** (vs ~28 normally):
power management costs the Qwen4 service ~20% of its generation speed and all of the fork's gain.

Cost: holding forcewake keeps the GPU out of RC6: idle board power 75.6 W vs 38.1 W (hwmon energy counter), +37 W
for as long as it is held.

## Userspace attempt: keep the GPU busy while the CPU works (negative)

A "spinner" dispatch submitted after each GPU split, spinning until the CPU signals a counter in host memory, keeps the
EUs busy so the governor sees load (`keepawake-*`; patch kept in the session scratch, not in the fork). Pitfalls: the
compiler hoists volatile loads and removes side-effect-free loops; an atomic in device-local memory written through the
BAR stays stale in the GPU's L3 (the spinner exited after 1.4-1.8 ms). The working version gave nothing:
KEEPAWAKE 0: 20.27 / 20.08, 1: 19.67 / 20.00 tok/s. The idle that matters seems to be the wake/forcewake path, which
a busy shader doesn't hold.

## MTP verification shapes (task 1c)

- pp2-pp4 at 20 blocks (`smallbatch-*`): fork ≈ stock (pp4 61.3/60.1 vs 57.9/60.3).
- pp4 perf profile (`perf-pp4-*`): fork's RMS_NORM_MUL for 4 rows slower (1947 vs 1498 µs per batch; noted, not
  investigated).
- `hc_*_down_inject` q8_0 mat-mul (m=260, k=8192, 40 calls/token): 11 µs at n=1 in isolation but 29.8/36.1/40.9 µs at
  n=2/3/4; extending the dequant mat-vec rule to n<=3 (and n=4 for m<=512) gave 16.1/20.8/28.1 µs, tests 2970/2970, but
  only -0.6 ms per 4-token batch in the model and llama-bench within noise (`q8n-*`, `perf-pp4-q8n-*`): reverted.
  Open: in the model the op takes 48 µs at n=1, 3-4x its isolated time.

## Service settings (fork, greedy, `srv-draft*`)

- `--spec-draft-n-max`: 2 -> 26.9, **3 -> 29.3** (26.8-31.9), 4 -> 27.9 tok/s: keep 3.
- `--fit` target 512/256 MiB, `-ub 512` or 192K context each move one block back to the GPU (14-40 on the CPU); 128K
  context -> 16-40. Not worth the context for ~1 block.
- No change proposed except the power-management option (finding 19).
