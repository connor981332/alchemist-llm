# 17. Decode ceiling: Inkling runs at ~27% and Qwen4 at ~30% of the bandwidth limit

Session 2026-12-13 (third part), raw output in [`results/2026-12-13-a770-ceiling/`](../../results/2026-12-13-a770-ceiling/).
Fork `alchemist` rebased onto b13253 (upstream's only ggml-vulkan change since b13235 was bf16 `conv_2d_dw`), with the
two commits of finding 18 (`8ba597086`). Mesa 26.3.1 ANV, i915, A770 16 GB; i9-13900K, DDR5.

**This is the table to update each session.** It answers "how far from the card's capacity is decode?", which decides
when upstreaming starts (roadmap Principles).

## Method
- **Bytes per token** (`scripts/decode_ceiling.py gguf`): every weight a decode token reads once: dense tensors, the
  routed experts' share (`n_used / n_expert` of each expert tensor: on average a token reads that fraction; at batch 1
  it reads exactly `n_used` experts), loop layers counted per loop (Inkling layers 6-17 x3), no `token_embd` (one row is
  read), Qwen4's MTP layer (blk.40) skipped. K/V bytes per token come from the profile (cells x heads x head size x
  34/32 bytes for q8_0, K and V).
- **Ceiling** = bytes / bandwidth. 408 GB/s is an effective weight-read reference (Inkling's 318 MB Q5_K
  output mat-vec in [finding 14](14-inkling-fusions-simd16-and-megakernel-measure.md), about 781 µs); 560 GB/s is the A770's specification. CPU part (Qwen4 `-ncmoe 20`): 78-83 GB/s DRAM
  read measured with an 8/16-thread AVX2 read loop, so its 308.5 MB need >= 3.7 ms; GPU and CPU run one after the other
  in a decode token, so their times add.
- **Measured**: llama-bench `-p 0 -n 64 -d 0,16384,32768 -r 2` (`tg-*.llama-bench.txt`), service settings.
- **Where the time goes** (`scripts/decode_ceiling.py profile --tg`): a perf-logger profile of a few tokens
  (`perf-*-d*.txt`); per op class time, bytes and GB/s. The logger serializes ops (+10-25%), so times are scaled to the
  measured token time when the whole token is on the GPU (Inkling); for Qwen4 shares are given (the CPU part is not in
  the profile).

## The table (update each session)

| model, depth | MB/token (GPU + CPU) | ceiling @408 GB/s | ceiling @560 GB/s | measured tg64 | % of @408 | % of @560 |
|---|---|---|---|---|---|---|
| Inkling, short | 3,357 | 8.2 ms, 122 tok/s | 6.0 ms, 167 | 33.24 | **27%** | 20% |
| Inkling, 16K | 3,753 | 9.2 ms, 109 | 6.7 ms, 149 | 30.59 | 28% | 21% |
| Inkling, 32K | 4,039 | 9.9 ms, 101 | 7.2 ms, 139 | 28.96 | 29% | 21% |
| Qwen4, short | 2,800 + 309 CPU | 10.6 ms, 94 | 8.7 ms, 115 | 28.46 | **30%** | 25% |
| Qwen4, 16K | 2,978 + 309 | 11.0 ms, 91 | 9.0 ms, 111 | 24.65 | 27% | 22% |
| Qwen4, 32K | 3,156 + 309 | 11.4 ms, 88 | 9.3 ms, 107 | 25.47 | 29% | 24% |

Session 10 update (b13681, [finding 32](32-pinned-offload.md)), against the short-context ceilings of finding 29. The methods differ from
the table above (Inkling llama-bench tg128; Qwen4 llama-server at depth 512 with the helper, batched transfers, `-ncmoe 20`, one order):

| model | ceiling @408 GB/s | measured | % of @408 |
|---|---|---|---|
| Inkling | 116 | 41.49 | **36%** |
| Qwen4 | 94 | 33.7 | **36%** |

Qwen4's attention bytes assume every cell is read; its lightning indexer picks 512 cells per token for the attention
layers, so the true K/V bytes at depth are probably lower (and the 32K row being faster than 16K is measured, not
explained; the 32K profile's attention is 1.7 ms vs 3.6 ms at 16K).

Inkling's weight bytes by type (all on the GPU): dense q8_0 1,111 MB, NVFP4 experts 526, IQ3_XXS experts 472, f32 409
(routers and loop controllers), q5_K output 318, IQ2_S experts 231, q6_K 128, other 163. Qwen4 GPU: dense q8_0 1,861,
q6_K output 417, q5_K experts 185, q6_K experts 138, f32 91, bf16 68, q4_K experts 38; CPU (experts of blocks 0-19):
q4_K 189, q5_K 92, q6_K 28.

## Where the gap is

Inkling, short context (`perf-inkling-d0.txt`, scaled to the measured 30.0 ms token; 1,982 dispatches):

| class | dispatches | ms | share | GB/s | ms at 408 GB/s |
|---|---|---|---|---|---|
| weight mat-vecs (all) | 498 | 16.0 | 53% | 186 | 7.3 |
| - dense q8_0 | 234 | 4.46 | 15% | 249 | 2.72 |
| - experts NVFP4 | 44 | 3.83 | 13% | 137 | 1.29 |
| - experts IQ3_XXS | 29 | 2.67 | 9% | 177 | 1.16 |
| - experts IQ2_S | 17 | 1.57 | 5% | 147 | 0.57 |
| - dense q6_K | 38 | 0.86 | 3% | 149 | 0.31 |
| - output q5_K | 1 | 0.70 | 2% | 455 | 0.78 |
| loop controllers (fused, f32 weights) | 96 | 1.38 | 5% | – | not sized |
| attention, 256 cells | 48 | 1.74 | 6% | – | 0.07 |
| small f32 products | 193 | 1.04 | 3% | – | 0.02 |
| other ops (norms, depth mix, conv, routing, set_rows ...) | 1,147 | 9.81 | 33% | – | ~0 |

At 32K depth attention grows to 5.5 ms (16%; the 8 global calls 3.6 ms at 160 GB/s, the 40 sliding-window calls 1.9 ms
at 72 GB/s); the rest is unchanged.

Qwen4, short context (`perf-qwen4-d0.txt`, 21 GPU graphs per token, 1,996 dispatches; shares of GPU time): weight
mat-vecs 50% at ~199 GB/s (dense q8_0 34% at 192, q6_K output 5% at 311, experts 6%), other ops 45% (1,371 dispatches:
RMS_NORM+MUL, MoE routing softmax, SCALE, gated delta net), attention 4%. At 16K: attention 10%, and the indexer's
TOP_K 5%.

## What it says
- **Neither model is near capacity: both run at 27-30% of the 408 GB/s ceiling.** Gains have not tapered off.
- **About half of the gap is "everything else"**: on Inkling 1,484 dispatches that are not weight mat-vecs cost ~14 ms
  (~9 µs each, finding 12's dispatch/barrier cost) for almost no bytes. Fewer dispatches (fusion, a megakernel for the
  per-layer small ops) is the larger lever; the dynamic-tap conv fusion (finding 18) removed 240 of them for +1.6%.
- **The other half is mat-vecs below bandwidth**: 186 GB/s on average; if all reached 408 GB/s Inkling would save
  ~8.7 ms (30.0 -> ~21.3 ms, ~47 tok/s). The MoE kernels are lowest (NVFP4 137, IQ2_S 147, IQ3_XXS 177 GB/s), then
  dense q8_0 (249).
- Attention matters only at depth (Inkling 16% at 32K).
- Qwen4's CPU part caps it lower: 3.7 ms of its ~35 ms token is the minimum for the CPU experts alone.
