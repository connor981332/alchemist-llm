# 16. Flash-attention decode on Alchemist: a register-spilling tile (Inkling decode +6.8%, +11.7% at 16K)

Session 2026-12-13 (second part), raw output in `results/2026-12-13-a770-fa-decode/`. Fork `alchemist` on b13235,
commit `2682115d0`, deployed as `fork-2682115d0`.

## Short answer
- One-token flash attention for Inkling (24 query heads, 8 KV heads, head size 128, q8_0 cache) took **92 µs at 256
  cells**, almost all of it fixed cost. The scalar shader put all four rows of its 4-row GQA tile (GQA 3) in one
  thread (`row_split` 1); ANV compiled it SIMD8 with **251 spills / 451 fills** (9,660 instructions). With
  two rows per thread it has 1 spill and the call takes **20 µs**.
- Twice as many KV splits for grouped decode on Alchemist (256 instead of 128 workgroups for Inkling) take another
  ~25% off at 4K-64K cells. Qwen4 (head size 256, GQA 8) gains from the splits only (64K: 1611 -> 1110 µs).
- In the model (A-B-B-A, one binary, env switch): **Inkling tg128 30.92 -> 33.02 (+6.8%), at 16K depth 27.01 ->
  30.16 (+11.7%)**; Qwen4 tg128 27.45 -> 28.23 (+2.8%, noisy), at 16K 24.50 -> 25.86 (+5.6%). Prompts unchanged
  (pp512 431.8 vs 431.8 Inkling; 307 vs 305 Qwen4; at 16K 356 vs 355 and 257 vs 262).
- Long context is still slow: Inkling's global-attention call at 64K cells takes 1.28 ms (~110 GB/s of q8_0 K/V);
  at 32K depth attention is 18% of an Inkling token. It is compute-bound in the shader, not memory-bound.
- Tried and dropped: MoE mat-vec load widths (NVFP4 table-free E2M1 decode, IQ3_XXS 16-bit index loads: 0.0% in the
  model), the xe (XMX) decode kernel on Alchemist (correct, but slower at long context), and Qwen4's q6_K output
  projection settings (the current MMVQ choice is already the best of four).

## 1. Reproduction
`kernel_bench.sh -o FLASH_ATTN_EXT` at 512/4K/16K/64K context exports f16 K/V; the services use q8_0, so the decode
shapes were also written by hand (`fa-decode-q8.ops.txt`). q8_0, before (µs per call):

| KV cells | 256 | 1,536 | 4,096 | 16,384 | 65,536 |
|---|---|---|---|---|---|
| Inkling (hs 128, 8 KV heads, GQA 3) | 92 | 120 | 174 | 540 | 2006 |
| Qwen4 (hs 256, 2 KV heads, GQA 8) | 107 | – | 143 | 438 | 1611 |

~80 µs fixed plus ~29 µs per 1K cells for Inkling, the same with f16 K/V as with q8_0 (half the bytes): not a
bandwidth limit. Inkling has 40 sliding-window calls (window 1,536) and 8 global calls per token.

## 2. Cause
Forcing one KV split (temporary knob) gave 145 µs at 256 cells: one workgroup per KV head needs ~18 µs per 32-cell
block. `INTEL_DEBUG=cs` showed why: SIMD8, 128 GRFs, 251:451 spills:fills. With few workgroups nothing hides the
scratch-memory latency of the fills.

Scalar FA tuning on Intel: subgroups disabled, workgroup 128, `block_rows` 4 for GQA 3, `row_split` 1 because
`n_rows < 4`; the existing Intel code only lowers `row_split` from 8 to 4. Sweep (Inkling, q8_0, ISA from the same
build; `sweep-*.txt`):

| row_split (rows/thread) | 256 | 4K | 64K | ISA |
|---|---|---|---|---|
| 1 (4) | 92 | 174 | 1989 | SIMD8, 251:451 spills |
| 2 (2) | 20 | 68 | 1649 | SIMD8, 1:2 |
| 4 (1) | 18 | 83 | 2285 | SIMD8, 0:0 |

With one row per thread every row group dequantizes all of K again, so long contexts get slower; two rows per thread
is the best overall. Qwen4's tile is 8 rows and already ran 2 rows per thread.

KV splits (row_split 2): Inkling 16 (default) / 24 / 32 / 48 / 64 splits: 64K cells 1643 / 1274 / 1277 / 1288 /
1603 µs. Qwen4 64 (default) / 96 / 128 / 192: 1616 / 1278 / 1129 / 1357. Both are best at twice the default target
(`shader_core_count * 4` workgroups).

**Correctness traps:** larger `D_split` (16/32), a 256-thread workgroup and `row_split` above `block_rows` all looked
2-60x faster and were wrong (inf or 0.9-1.0 errors in `test-backend-ops test --test-file`); the shader assumes
`D_split <= 8` and the sizes it was tuned with. Only `row_split` <= `block_rows` and the split count are safe knobs.
Forcing SIMD16 (required subgroup size without subgroup ops) spills more and is 20-40% slower.

## 3. The change (fork commit `2682115d0`)
In `ggml_vk_flash_attn`, for Alchemist grouped decode on the scalar path (`gqa_ratio > 1`, `N <= 8`,
`block_rows >= 4`): `row_split = max(row_split, block_rows / 2)`, and the grouped split target is
`shader_core_count * 4` instead of `* 2`. Kernel times after (q8_0, µs):

| KV cells | 256 | 1,536 | 4,096 | 16,384 | 65,536 |
|---|---|---|---|---|---|
| Inkling | 92 -> 20 | 120 -> 32 | 174 -> 52 | 540 -> 333 | 2006 -> 1279 |
| Qwen4 | 107 -> 103 | – | 143 -> 125 | 438 -> 310 | 1611 -> 1110 |

`FLASH_ATTN_EXT` 6100/6100, full suite 26389/26389. A-B-B-A in the short answer (`abba-fadec-summary.txt`).

## 4. What is left in attention
Profile at 32K depth (`perf-inkling-d32k-summary.txt`, logger-inflated): 8 global calls x 602 µs = 4.8 ms and
40 sliding-window calls x 53 µs = 2.1 ms of a 38.6 ms token. The global call reads 72 MB of q8_0 K/V, ~120 GB/s;
at ~400 GB/s it would be ~180 µs, so a better long-context kernel is worth ~9% of Inkling decode at 32K and more at
60K. The scalar shader is compute-bound (3,352 SIMD8 instructions per 32-cell block with 2 rows per thread), so it
needs a different design: dequantize K once per workgroup for all 3 query rows (the 4-row tile wastes one), fewer
instructions per cell, or the xe kernel tuned for decode.

The **xe (XMX) decode kernel** works on discrete Alchemist with a q8_0 cache when its gates are lifted (9/9 tests on
these shapes), but: Inkling 22/39/84/357/1391 µs (slower than scalar at every length), Qwen4 34/91/417/2042
(3x faster at 256 cells, slower from 16K). Qwen4's attention is ~1 ms of a ~35 ms token at short context, so the
short-context gain is ~2%; not kept.

## 5. Negative results
- **MoE mat-vec loads.** NVFP4: scale bytes as one 32-bit word and E2M1 decoded arithmetically (fp16 bit trick, no
  shared-memory table); IQ3_XXS: the two grid indices per step as one 16-bit load. All matmul tests passed. Kernel:
  NVFP4 52 -> 51 µs, IQ3_XXS 80 -> 80. Inkling tg128 A-B-B-A 34.30 / 34.29 / 34.28 / 34.30: nothing. Load
  instruction count is not what limits these kernels in the model; dropped.
- **Qwen4 q6_K output projection** (248,320 x 2,048, 417 MB): MMVQ with one-subgroup workgroups (current) 1425-1441 µs,
  MMVQ with 64-thread workgroups 2051-2129, dequant path 1404-1460 (large) / 3794-3863 (one subgroup). Identical
  runs vary ±5% here. The current choice stays; q6_K blocks (210 bytes) are only 2-byte aligned, so a faster kernel
  likely needs a repacked layout.
- Item 4 of the plan (the 16 dynamic-tap short convs, ~2-3%) was not attempted: it needs the Vulkan short-conv
  matcher extended to the per-lag CONT/MUL/ADD chain plus a shader change.
