# 15 — Mat-vec kernels on Alchemist: shared-memory tables cap occupancy, MMVQ starves small products; Inkling's placement applied

Phase 4 of the roadmap. Fork branch `alchemist` (connor981332/llama.cpp) on b13235 (no newer upstream release), Mesa
26.3.1 ANV, i915, A770 16 GB. Raw output: [`results/2026-12-13-a770-moe-matvec/`](../../results/2026-12-13-a770-moe-matvec/).

## Short answer
- **Inkling tg128 27.49 → 30.93 (+12.5%), Qwen4 tg128 26.05 → 28.45 (+9.2%)** (deployed fork vs this session's, A-B-B-A),
  prompts unchanged (Inkling pp512 431.8 both; Qwen4 306.3 vs 302.9, inside the ±3% its prompt runs spread all
  session), from four fork commits, each measured on its own (A-B-B-A on one binary with a temporary switch):

  | change | kernel (µs) | Inkling tg128 | Qwen4 tg128 |
  |---|---|---|---|
  | IQ grid tables of ≥ 2 KB read from their buffer, not copied to shared memory | IQ2_S 203 → 78, IQ2_XS 107 → 73 | 27.49 → 29.80 (+8.4%) | = |
  | NVFP4 nibbles loaded as 32-bit words (ANV has no OCP FP4) | 89 → 74 | 29.82 → 30.59 (+2.6%) | = |
  | q6_K expert mat-vec with k < 1024: four-subgroup workgroups | 64 → 28 | = | 26.22 → 26.86 (+2.4%) |
  | one-token q8_0 with ≤ 1024 rows: dequant shader instead of MMVQ | 26.4 → 10.9 (m=260, k=8192) | 30.59 → 30.93 (+1.1%) | 26.80 → 28.46 (+6.2%) |

- **The IQ2_S problem was occupancy, not dequant cost.** Each workgroup copies the format's grid table to shared
  memory; at 8 KB per 64-thread workgroup that limits how many workgroups an Xe core holds. Padding IQ2_XS's 4 KB table
  to 8 KB, with no other change, slows it from 107 to ~182 µs, about IQ2_S's 203. Reading the grid from the (cached)
  storage buffer instead fixes it, as long as the shared array is really gone: ANV allocates a declared array even if
  a specialization constant makes it unused, so its size has to come from the constant too.
- **Inkling's placement is applied** (the maintainer's decision): the experts of layers 6 and 17 also go to the CPU. With
  the service's arguments the peak is 14,441 MiB for a 194,763-token prompt, under the ~14,659 MiB budget. The service
  found the needle at 74K tokens (316.6 tok/s prompt, 14.7 tok/s generation).
- **Inkling does find needles.** Finding 11's "Inkling missed the deep needle in all four runs" came from the 500-token
  answer limit: the model still reasons for several hundred tokens at effort `none` and ran out before answering. With
  `--max-tokens 4000` it answered correctly (625 tokens).
- The MoE kernels are still below bandwidth (in the model NVFP4 reads ~125 GB/s, IQ3_XXS ~155); what's left needs a
  different kernel design (more loads in flight), not a tuning knob: rows per workgroup and workgroup size are already
  at their best values in the model.

## 1. Placement (task from finding 13)
`scripts/vram_probe.sh` on the deployed fork (`fork-37e2353c0`), the service's arguments (IQ4_XS, 192K context, q8_0
cache, `-b`/`-ub 2048`, `--fit off`) and `OFFLOAD=blk.(0|1|2|3|4|5|6|17|18|19|20|21|22|23).ffn_.*_exps.=CPU`:

| | VRAM | prompt |
|---|---|---|
| after load | 14,433 MiB | |
| peak during one 194,763-token prompt | 14,441 MiB | 199.6 tok/s, no errors |
| finding 13, old placement | 15,597 MiB | 206.5 tok/s (186,701 tokens) |

So it fits with ~218 MiB to spare at almost the full 192K. `~/.config/llama-server/inkling.env` was backed up and
changed, the service restarted on it, and `configs/llama-server/inkling.env.example` matches. Decode cost measured in
finding 13: ~4% (IQ4_XS tg128 17.79 → 17.05 then).

## 2. Reproducing the MoE numbers
`test-backend-ops perf` on the one-token MUL_MAT_ID ops exported from both models (8 experts):

| type | shape (k × m per expert) | µs | expert data read |
|---|---|---|---|
| Inkling IQ2_S gate+up | 2304 × 2304 | 204 | 13.6 MB → 67 GB/s |
| IQ2_XS | | 107 | 12.3 MB → 115 |
| IQ2_XXS | | 85 | 11.0 MB → 129 |
| IQ3_XXS | | 80 | 16.3 MB → 203 |
| NVFP4 down | 1152 × 2304 | 91 | 11.9 MB → 131 |
| IQ4_NL down | | 58 | 11.9 MB → 206 |
| Qwen4 q6_K down | 512 × 2048 | 64 | 6.9 MB → 108 |

The order matches the in-model profile (finding 14 section 5), IQ2_S worst. In-model times are 25-30% higher.

## 3. Finding the cause
- **Workgroups and rows per workgroup** (temporary knobs, `sweep-rows-wg.txt`): on Intel the IQ mat-vecs use 64-thread
  workgroups (four SIMD16 subgroups) with 4 rows each, ~576 workgroups per expert. Rows 1-16 and one- or four-subgroup
  workgroups: the default is best for the IQ types, and IQ2_S stays at 204-217 µs at every setting. So "too little
  work per expert" isn't it, and amortizing the table copy over more rows doesn't help. In the model too (tg128):
  1 row 28.9, 2 rows 30.8, **4 rows 31.0**, 8 rows 29.7.
- **Subgroup size:** already pinned to 16 for these pipelines.
- **Dequant cost:** ANV compiles IQ2_S, IQ2_XS and IQ3_XXS alike (SIMD16, ~2,100 instructions, no spills, 128
  registers, 161-191 sends; `isa-stats.txt`). The difference is shared memory: 9,216 / 5,120 / 2,048 bytes.
- **Occupancy:** IQ2_XS with its table padded to 8 KB: 107 → ~182 µs. That's the cause.

The tables live in a storage buffer (binding 12) already and are copied to shared memory at the start of every
workgroup. Reading them from the buffer directly (it stays in L1/L3), with the shared array sized 1 by a
specialization constant:

| | IQ2_S (8 KB) | IQ2_XS (4 KB) | IQ2_XXS (2 KB) | IQ3_S (2 KB) | IQ3_XXS (1 KB) |
|---|---|---|---|---|---|
| shared copy | 203 | 107 | 84 | 126 | 79 |
| from the buffer | 78 | 73 | 75 | 116 | 90 |

The fork now reads tables of 2 KB or more from the buffer on Alchemist (dense and MUL_MAT_ID mat-vecs), and keeps
IQ3_XXS's copy. IQ3_S isn't in either model; its shape was a synthetic copy of IQ3_XXS's op. Results are identical
(same table values).

**NVFP4** has no table problem: without `VK_EXT_shader_float8`/OCP FP4 support (ANV on Alchemist has neither) the
shader read the 4-bit values one byte at a time, four single-byte loads per four values. NVFP4 blocks are 36 bytes,
so the four bytes are one aligned 32-bit word; loading it once: 89 → 74 µs.

**Qwen4's q6_K down projections** (k = 512) used one-subgroup workgroups, which the heuristic picks for k < 1024:
64 µs, vs 28 with four subgroups. q5_K at the same shape is faster with one subgroup (16.5 vs 46), so only q6_K changed.

## 4. Small q8_0 products: MMVQ with one subgroup per workgroup
After the MoE changes Qwen4's decode profile showed `MUL_MAT_VEC q8_0 m=260 k=8192` at 40 × 47 µs (1.9 ms per token,
~48 GB/s). With k ≥ 2048 the one-token q8_0 product goes to MMVQ (activations quantized to q8_1, integer dot), and on
Intel MMVQ runs one 16-lane subgroup per workgroup: 130 workgroups, each streaming two 8,192-column rows. The dequant
shader with four-subgroup workgroups:

| q8_0 shape (m rows, k) | MMVQ | dequant |
|---|---|---|
| 64, 2048 | 8.4 | 4.8 |
| 260, 8192 | 26.4 | 10.9 |
| 512, 2048 | 8.5 | 5.6 |
| 1024, 2304 (Inkling) | 9.8 | 7.7 |
| 2048, 4096 | 16.9 | 22.4 |
| 12288, 2048 | 75.6 | 108.4 |

K-quants at these sizes stay faster with MMVQ (Inkling q5_K m = 1024: 5.7 vs 9.8), and so does MUL_MAT_ID (8 experts
of 512 rows are 4,096 rows of work: q4_K 10 vs 22). So the fork skips MMVQ only for one-token q8_0 with m ≤ 1024.

Activations are no longer rounded to q8_1 for these products, so results change: Qwen4's greedy text differs from the
first list item on (both coherent). Perplexity on prompts doesn't use this path, so it was measured with `-ub 1`
(every token through the one-token kernels), 8 × 512 tokens: 4.8028 → 4.8674, higher in each chunk. Against the CPU
backend's logits (KL divergence, 4 × 512 tokens, `-ub 1`) both arms are equally far: 0.0271 ± 0.0035 vs 0.0274 ±
0.0034, same top token 93.2% vs 92.8%, and the CPU's own perplexity on the first two chunks (7.91, 7.89) is as far from
either arm as they are from each other. Read: a shift within the GPU-vs-CPU spread, not a defect. The other three
changes produce identical greedy output.

## 5. Kernel benchmarks vs the model
In isolation the dense q8_0 mat-vecs run at 520-590 GB/s (`kb-base-*.kernel.txt`), in the model the same products take
2-3x as long. `test-backend-ops perf` repeats one op on the same weights, which stay in the A770's 16 MB L2; 8 experts
of 12-16 MB fit there too. In the model each weight is read once per token from DRAM. So `kernel_bench.sh` is good for
finding kernel defects like the ones above, but bandwidth claims need the model profile or llama-bench.

## 6. Where Inkling's decode time goes now
Per-op profile after the first three changes (`perf-inkling-tg4-after.txt`, 37.1 ms per token under the logger):
the MoE mat-vecs take ~9.3 ms (was ~12.9 ms of 41.7, finding 14): NVFP4 44 × 95 µs, IQ3_XXS 29 × 104, IQ2_S 17 × 105
(was 257). Next: flash-attention decode 48 × 77 µs = 3.7 ms at a 256-token context, the dense q8_0 mat-vecs (~4.9
ms, DRAM-bound at 125-280 GB/s), the RMS-norm, depth-mix and loop-controller ops (~5.4 ms).

## 7. Subgroup shaders (partial)
The roadmap named soft_max, argsort and l2_norm; they don't use subgroup operations. The shaders that do (add/
multi_add, rms_norm, depth mix, topk_moe, cumsum, count_experts, ssm_scan, gated_delta_net, flash attention, fwht, …)
mostly already pin a size or are small in these profiles (MULTI_ADD 7-8 µs, GATED_DELTA_NET 17 µs per call). The one
large one is flash-attention decode. Scalar FA on Intel runs without subgroup operations by upstream's choice; tg128
(Inkling): default 30.91, SIMD16 without subgroup ops 30.96, SIMD16 with them 30.32, SIMD32 with them 26.92. Upstream's
choice holds; FA decode's 77 µs is a different problem (not investigated).

## 8. Not done
- MoE kernels nearer bandwidth: more loads in flight per thread (ANV reports "scheduled with mode none" for these
  shaders, i.e. the scheduler fell back under register pressure), or a layout that reads whole cache lines per subgroup.
- Flash-attention decode at short context (3.7 ms per Inkling token).
- Qwen4's q6_K output projection: 1.33 ms per token at ~300 GB/s (MMVQ).
- The 16 dynamic-tap short convs (task 4, ~2%).
