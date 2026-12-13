# 11 — XMX flash attention for the services' q8_0 cache: prompts +47-75% at 32K; int8 XMX matmuls lose to DP4A

Phase 3 of the roadmap. Fork branch `alchemist` (connor981332/llama.cpp) on b13171, Mesa 26.3.1 ANV, i915,
A770 16 GB. Raw output: [`results/2026-12-12-a770-phase3/`](../../results/2026-12-12-a770-phase3/).

## Short answer
- **Intel's "xe" flash attention path now runs on the discrete A770 with the services' q8_0 KV cache**, for
  prompts only. At 32K of context, with the cache already filled, pp512 is **+75% on Inkling (143.1 → 250.2
  tok/s) and +47% on Qwen4 (148.6 → 218.0)**. Generation is unchanged. All 6095 FLASH_ATTN_EXT tests pass, the
  full `test-backend-ops` passes (26354/26354), and Inkling perplexity is unchanged (2.5265 vs 2.5269).
- **At the services' exact settings:** with `scripts/bench.sh --server`, the fork build vs the prebuilt b13171,
  deep prompts are **+93% on Inkling (81K tokens: 140.9 → 271.6 tok/s, 10.4 → 5.7 min)** and **+19% on Qwen4
  (62K tokens: 169.4 → 201.2)**. Short prompts (9-11K tokens) are +11-12%. Generation is +6-8% on Inkling (the
  phase 2 fix) and unchanged on Qwen4.
- **int8 XMX matmuls (phase 3's third item) are correct on Alchemist but half the speed of today's DP4A path.**
  Porting the existing RDNA int8 coopmat shader took a layout fix and excluding three types. q4_K reaches 8.0
  TFLOPS vs 15.0 with DP4A, because the shader spills registers at SIMD8 (139 spills vs 0). It stays in the
  fork as an opt-in switch (`GGML_VK_ALCHEMIST_INT8_CM=1`), off by default.
- The fork also picked up two upstream fixes (#33779, scalar FA narrow-KV tiles; #34092, RMS_NORM_MUL_ROPE fusion).

## 1. xe flash attention on discrete Xe1 with a q8_0 cache
### What was in the way
`ggml-vulkan` has an Intel flash attention path ("xe", `flash_attn_prefill.comp` and two decode phases) that
uses coopmat (XMX) and has 8x8x16 settings for Xe1. Three things kept it off the A770:
1. It required a UMA device on Xe1 (`xe_fa_support`, integrated GPUs only).
2. On Xe1 its prefill kernel takes only f16 K/V. Quantized K/V were accepted only on Xe2 and only for decode.
3. The generic "dequantize K/V to an f16 scratch buffer before flash attention" step (`use_dequant_kv`) was off
   on Xe1, because it slowed down the scalar path there (upstream PR 25494).

Finding 10's probe forced only (1) and measured with f16 KV.

### The change (fork commit `89e49ca6d`)
- `xe_fa_support` also on Alchemist (`ggml_vk_intel_alchemist`). `GGML_VK_DISABLE_XE_FA` turns the path off,
  for A/B runs with one binary.
- On discrete Xe1, xe is used for **prefill only**. Its decode kernel was 2.7% slower on Inkling (finding 10).
  It was also the source of the 4 FLASH_ATTN_EXT tolerance misses in the probe, all of them f16 decode cases.
- Prefill with a quantized cache on discrete Xe1 (`xe_fa_prefill_dequant`, at least 64 queries, dense cache):
  dequantize K and V to the f16 scratch (the existing `dequant_transpose` pass), then run the xe prefill kernel
  on that scratch. The xe push constants now use f16 head and batch strides when the scratch is used. Before,
  they divided by the cache type's block size, which is only right for f16.
- Decode with q8_0 stays on the scalar path as before.

### Correctness
- `test-backend-ops -o FLASH_ATTN_EXT`: 6095/6095. Full suite on the final branch: 26354/26354.
- Perplexity, Inkling IQ3_XXS, q8_0 KV, 8K context, 6 chunks of llama.cpp docs: **2.5265 (xe) vs 2.5269
  (scalar)**, per-chunk values within 0.1%.
- The path is really taken: `GGML_VK_PERF_LOGGER`, Inkling pp512 at 4K depth, FLASH_ATTN_EXT with
  KV = 1536 is 5.28 → 2.67 ms per call (1.8 → 3.6 TFLOPS) including the dequantization.

### llama-bench at 32K depth (q8_0 KV, A-B-B-A, same binary, `GGML_VK_DISABLE_XE_FA=1` for "scalar")
Inkling UD-IQ3_XXS `-ngl 99`; Qwen4 UD-Q4_K_XL `-ngl 99 -ncmoe 20`; `-fa 1 -ctk q8_0 -ctv q8_0 -d 32768 -r 2`.

| | scalar p1 | xe p1 | xe p2 | scalar p2 | change (means) |
|---|---|---|---|---|---|
| Inkling pp512 @ 32K | 143.17 | 249.06 | 251.25 | 142.98 | **+75%** |
| Inkling tg128 @ 32K | 15.63 | 15.87 | 15.89 | 15.67 | +1.5% |
| Qwen4 pp512 @ 32K | 149.39 | 216.63 | 219.46 | 147.78 | **+47%** |
| Qwen4 tg128 @ 32K | 22.59 | 22.44 | 22.67 | 22.61 | noise |

Against finding 10's f16-KV probe (Inkling 255.6, Qwen4 209.4), the q8_0 cache costs almost nothing: the
dequantization is small next to the attention it feeds.

### Service level (prebuilt b13171 vs fork, the services' exact arguments, A-B-B-A)
Fork = branch `alchemist` at `87b9ebdfc` (phase 2 fix, xe FA, the two cherry-picks; int8 XMX off), so the
gain is from all of them together. Inkling service: UD-IQ4_XS, 192K context, 12 layers' experts on the CPU,
`-ub 2048`, effort `none`. Qwen4 service: UD-Q4_K_XL, 256K context, `--fit on --fit-target 1024`, `-ub 1024`,
MTP draft 3, effort `off`. Order prebuilt, fork, fork, prebuilt; values are means of the two runs of each.

| | prebuilt | fork | change |
|---|---|---|---|
| Inkling short prompt (11,139 tok) | 290.7 | 324.9 | **+12%** |
| Inkling short generation | 12.55 | 13.50 | **+8%** |
| Inkling deep prompt (81,458 tok) | 140.9 | 271.6 | **+93%** |
| Inkling deep generation | 10.60 | 11.20 | +6% |
| Qwen4 short prompt (9,021 tok) | 255.5 | 283.3 | **+11%** |
| Qwen4 short generation | 23.95 | 23.75 | noise |
| Qwen4 deep prompt (62,208 tok) | 169.4 | 201.2 | **+19%** |
| Qwen4 deep generation | 24.25 | 23.35 | noise (MTP acceptance 0.47-0.61 per run) |

Qwen4 gains less than in llama-bench (+47%) because at `-ub 1024` with 20 layers' experts streamed over PCIe,
attention is a smaller share of its prompt time. Inkling missed the deep run's needle in all four runs (both
builds), Qwen4 found it in all four: a model limit, not a build difference.

### Memory
The f16 scratch for K and V is allocated on first use and grows with context. It is the f16 size of one
layer's K and V for the whole context, and the services' `--fit` and manual placement don't know about it:
- Measured with DRM fdinfo (`vram-headroom.txt`): Inkling's service config uses 14,462 MiB after load; a
  184,433-token prompt raised that to 15,087 MiB (+625 MiB of scratch) and ran without errors at 199.7 tok/s.
  With the desktop's ~1.6 GB, that is past the card's 16,288 MiB, so the driver must have moved something to
  system memory. It worked, but there is no margin at full context.
- Qwen4's config uses 13,791 MiB after load (`--fit-target 1024` leaves ~0.9 GB); its scratch at 256K is
  about 512 MiB, so it fits.
- To do: count the scratch in `--fit` (or reserve it at load), or keep Inkling one expert layer lighter on the
  GPU if full-context runs show slowdowns.

## 2. int8 XMX matmuls on Alchemist (opt-in, fork commit `87b9ebdfc`)
K-quants and Q8_0 (all of Qwen4, much of Inkling's dense part) run prompt matmuls on the int8 dot-product
(DP4A) vector path (finding 08). ggml-vulkan already has an int8 coopmat shader (`mul_mmq_cm1.comp`), written
for AMD RDNA3/4. Enabling it on Alchemist took three changes:
- **Subgroup size 8.** DG2 runs coopmat at SIMD8. The shader's warptile assumed 32/64-wide waves.
- **Accumulator layout.** The shader reads accumulator elements per lane to apply the block scales, and that
  layout is implementation-defined. On ANV it is row-major across the subgroup, `row = (e * WARP + lane) / TN`,
  a new `VK_ARCH_INTEL_XE1` branch in `cm_elem_row`. With it, `test-backend-ops` passes.
- **q3_K, q6_K and nvfp4 keep DP4A.** These types have two scales per 32-value block (KSCALES = 2), and the
  shader applies them one 16-deep matrix step at a time (RDNA's int8 shape is 16x16x16). Alchemist's int8
  shape is 8x8x32, so one step spans both scales: results were wrong (error ~1.0 for q3_K/q6_K, ~0.005 for
  nvfp4). Excluding them, MUL_MAT + MUL_MAT_ID pass 4453/4453.

### Speed: slower than DP4A
`test-backend-ops perf`, m=4096 n=512 k=14336, TFLOPS:

| type | DP4A (default) | int8 XMX, 8x32/subgroup | int8 XMX, 16x16/subgroup |
|---|---|---|---|
| q4_0 | 17.04 | 8.28 | |
| q4_K | 15.01 | 7.61 | 7.99 |
| q8_0 | 9.16 | 6.31 | 7.21 |
| q5_K | 7.76 | 6.54 | |
| iq4_xs | 10.12 | 7.59 | |

Larger per-subgroup tiles are slower (16x32: 2.5 TFLOPS) or fail to build. Mesa's pipeline statistics show
why: the q4_K int8 XMX shader spills 139-463 registers (4-8 KiB scratch), while the DP4A shader spills none.
At SIMD8 each lane holds 8 elements of every 8x8 accumulator (2 at wave32 on RDNA), and the shader keeps
per-element scale state next to them. This is the same wall as the f16 coopmat matmuls (47-56 spills,
finding 08).

**Conclusion for phase 3:** getting XMX speed out of matmuls on Alchemist needs a kernel built around SIMD8
register limits, not a port. For example, scale in the int32 → float conversion with fewer live fragments, or
keep the scales in shared memory. Possibly it needs Mesa compiler work too. DP4A stays the default.

## Deployed
The services now run the fork: `scripts/install-fork.sh` builds the `alchemist` branch, installs it to
`~/.local/opt/llama.cpp/fork-<commit>` and points `current` (what the systemd units run) at it. Both services
start and answer on it. To go back to the official build: `ln -sfn ~/.local/opt/llama.cpp/b13171
~/.local/opt/llama.cpp/current` and restart the service; `llama-update` also switches `current` to the release
it installs. `bench.sh -b prebuilt` now means the newest official `bNNNNN` folder, `-b installed` means `current`.

## Caveats
One machine, Mesa 26.3.1. llama-bench depth runs use the default `-ub 512`; the services use 1024/2048.
The int8 kernel numbers come from one shape (Qwen4-like m and k); not measured in the model, since the switch
loses at kernel level.
