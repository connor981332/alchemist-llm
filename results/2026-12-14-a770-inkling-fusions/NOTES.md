# Inkling small-op fusions (2026-12-14)

Fork `alchemist` on b13259; each change A/B'd with an env switch on one binary, llama-bench `-p 512 -n 128 -d 0,16384
-r 2`, A-B-B-A (base / new / new / base). Inkling IQ3_XXS `-ngl 99 -fa 1`, Qwen4 UD-Q4_K_XL `-ngl 99 -ncmoe 20 -fa 1`,
q8_0 KV. Environment: `sysinfo.txt`.

## 1. Depth mix + the next sublayer's norm (kept: fork commit `07448a482`, `fork-patches/`)

The depth mix (one query) is followed by `[VIEW -> CONT ->] RESHAPE -> RMS_NORM -> MUL(attn_norm / ffn_norm weight)`.
The depth-mix shader now computes the mixed vector's sum of squares and writes `rms_norm(mix) * w` directly.
Fires on 43 of 119 depth mixes per token (the others feed a CONCAT or a loop controller, or have Q > 1):
1,982 -> 1,920 dispatches per token.

| Inkling (`dmn-inkling-*`) | pp512 | tg128 | pp512 @16K | tg128 @16K |
|---|---|---|---|---|
| base | 433.03 / 433.17 | 33.65 / 33.69 | 355.89 / 355.05 | 31.13 / 31.16 |
| new | 435.13 / 435.22 | 33.83 / 33.83 | 355.76 / 356.45 | 31.31 / 31.32 |

tg +0.5% at both depths (spread ±0.05), pp512 +0.5%. Qwen4 (no depth mix, control, `dmn-qwen4-*`): tg 27.6-28.7
both arms, pp512 278-325 (the usual Qwen4 pp noise). Tests: 14 new DEPTH_MIX cases with the tail (B 2-15, T 1-3, n 100
and 3000), 58/58 both arms; full suite 26467/26467.

## 2. SIGMOID sunk next to its MUL (rejected)

Inkling's attention gate `SIGMOID(gate)` is computed three nodes before the MUL that applies it, so the existing
SIGMOID_MUL fusion never fired. A graph_optimize pass that moves a unary down to its only MUL consumer made it fire 48
times per token (perplexity unchanged, 7.0988), but:

| Inkling (`sink-inkling-*`) | pp512 | tg128 | pp512 @16K | tg128 @16K |
|---|---|---|---|---|
| base | 435.24 / 435.29 | 33.84 / 33.85 | 356.17 / 356.31 | 31.32 / 31.31 |
| new | 435.29 / 435.30 | 33.35 / 33.33 | 358.58 / 358.41 | 30.92 / 30.91 |

tg -1.5% (-1.3% at 16K). The sigmoid ran concurrently with independent work (no barrier); moved next to the MUL it
sits on the critical path. Lesson: count barriers on the critical path, not dispatches. Reverted.

## 3. Depth-mix workgroup size (measured, no change)

The depth mix is the largest non-mat-vec op left (90 x 23 µs + 29 x 21 µs per token in the perf logger, ~2.7 ms of
the logger's 33 ms) for ~150 KB read per call: one workgroup per token, latency-bound. Workgroup size as a spec
constant (perf logger, per call): 1024 threads 23.1 µs, 768 26.1, 512 27.4, 384 32.8 (256 is invalid: the final
reduction needs 18 subgroups). Bigger is better, so it wants more of the GPU: a multi-workgroup depth mix (the
dot products split over workgroups with a second-stage reduction) is the lead. Not done this session.

## Other small ops after the fusion (perf logger, per token, short context)

DEPTH_MIX 2.1 + 0.6 ms, SHORT_CONV 1.6, LOOP_CTRL 1.5, RMS_NORM+MUL 1.2 (109), SET_ROWS 0.78 (96), TOPK_MOE 0.77,
MUL_L2_NORM_SCALE 0.54, MUL 0.47, RMS_NORM(V) 0.47, REL_BIAS 0.42, MULTI_ADD 0.42; the Q/K/V/output rotations (f32
64x64 and 128x128 mat-muls) 4-7 µs each, ~1.1 ms together.
