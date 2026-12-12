# 08 — XMX (cooperative matrix) on the A770: used for some quant types, at ~3% of peak

Does llama.cpp's Vulkan backend run prompt-processing matmuls on the A770's XMX units, and how well?
Build: our fork at b13171 (`88405c1af`), Mesa 26.3.1 ANV, i915. Raw output:
[`results/2026-12-12-a770-xmx-b13171/`](../../results/2026-12-12-a770-xmx-b13171/).

## Short answer
- **Yes, for some weight types.** Mesa lowers `KHR_cooperative_matrix` to XMX `dpas` instructions
  (checked in the shader assembly). Coopmat speeds up Inkling's prompt processing by **+41% (pp512)**.
- **No, for the common ones.** K-quants, Q8_0, Q4/Q5_0/1, IQ4_NL/XS, MXFP4 and IQ3_S use the int8 dot
  product (DP4A) on the vector units instead, by design. Qwen4 is almost entirely these types, so coopmat
  changes nothing for it. Flash attention never uses XMX on the A770.
- **Where it is used, it is slow:** 3-5 TFLOPS against a ~138 TFLOPS FP16 XMX peak, and about half the
  speed of the int8 vector path on identical shapes. The shaders spill registers.
- **Turning coopmat on makes Inkling decode 11% slower** (16.4 vs 18.5 tok/s).

## What the driver offers
DG2 on ANV exposes only three subgroup-scope shapes (queried with `vkGetPhysicalDeviceCooperativeMatrixPropertiesKHR`):
8x8x16 f16→f32, 8x8x16 bf16→f32, 8x8x32 int8→int32. No f16 accumulator and no 16x16x16 shape; several
ggml-vulkan paths require one or the other.

## How ggml-vulkan uses it (b13171, `ggml/src/ggml-vulkan/ggml-vulkan.cpp`)
- Detection: `:5086` (extension; `GGML_VK_DISABLE_COOPMAT`), `:5800-5893` (shapes).
- Alchemist-specific code came in two days before this test, upstream
  [#32706](https://github.com/ggml-org/llama.cpp/pull/32706) (`cdc036b0b`, 2026-12-10). It matches DG2 by PCI ID
  0x5690-0x56C2 (`:2111`), gives each subgroup a 16x16 output (2x2 of the 8x8 hardware tile) at subgroup size 8:
  small tile 32x32 per workgroup, medium 64x64, K step 16 (float) / 32 (quant) (`:2391-2399`), disables the
  large tile (`:2420`), and also builds the int8 pipelines (`:3316`). The PR reported 1.72x MUL_MAT geomean
  at n ≥ 128 on an A380 with Mesa 26.2.7.
- `ggml_vk_mul_mat_b_type` (`:7651`) picks the int8 (Q8_1 activations) pipeline whenever one exists for the
  weight type, before coopmat; the same for mul_mat_id (`:8907`).

| Weight type | Prompt-size matmul path on the A770 |
|---|---|
| Q4_0/1, Q5_0/1, Q8_0, MXFP4, IQ4_NL/XS, Q2_K-Q6_K, IQ3_S (`:2936-2972`) | int8 DP4A, vector units (no XMX) |
| IQ1_*, IQ2_*, IQ3_XXS, NVFP4, F16, BF16, F32, F8 | coopmat (XMX), dequantized to f16, f32 accumulation |
| int8 coopmat (8x8x32) | not used: built only for AMD RDNA3/4 (`:3211`) |
| Flash attention | scalar: coopmat1 FA needs 16x16x16 (`:1489`); the Intel "xe" FA path needs UMA on Xe1 (`:6017`) |

Tile choice (`:3582`): small if m ≤ 32 or n ≤ 32, else medium. Decode uses the separate vector kernels.
Model contents: Inkling IQ3_XXS's experts are IQ3_XXS / NVFP4 / IQ2_S (coopmat), its dense layers Q8_0 and
K-quants (int8). Qwen4 UD-Q4_K_XL's experts are Q4_K/Q5_K/Q6_K and its dense layers Q8_0 (all int8).

## Coopmat on vs off
llama-bench, fork build, A-B-B-A (`cm-<on|off>-<model>-p<pass>.llama-bench.txt`); tok/s, mean of both passes.

| | coopmat on | off | change |
|---|---|---|---|
| Inkling IQ3_XXS all-GPU, pp512 (`-r 3`) | 311.8 | 221.0 | **+41%** |
| Inkling pp2048 | 284.8 | 208.1 | **+37%** |
| Inkling tg128 | 16.41 | 18.53 | **−11%** |
| Qwen4 Q4_K_XL `-ncmoe 20`, pp512 (`-r 5`) | 289.3 | 287.0 | noise (±25-35 per run) |
| Qwen4 pp2048 | 290.8 | 290.5 | none |
| Qwen4 tg128 | 24.30 | 24.52 | −0.9%, borderline |

## Profiles (pp512, `GGML_VK_PERF_LOGGER=1`, `scripts/vk_profile_classes.py`)
**Inkling** (`perf-cm-<on|off>-inkling-pp512.txt`): matmuls are 72% of GPU time with coopmat (80% without);
3.9 vs 2.5 TFLOPS over all matmuls.

| Op (128 experts, 8 used, 512 tokens) | coopmat on | off |
|---|---|---|
| MUL_MAT_ID iq3_xxs (coopmat) | 3.8 TFLOPS | 2.3 |
| MUL_MAT_ID nvfp4 (coopmat) | 4.8 | 2.9 |
| MUL_MAT_ID iq2_s (coopmat) | 3.0 | 1.6 |
| MUL_MAT_ID iq4_nl (int8 path in both) | 7.1 | 6.5 |
| MUL_MAT q8_0 dense (int8 path in both) | 9.7 | 9.3 |

**Qwen4** (`perf-cm-<on|off>-qwen4-pp512.txt`, 61 graph splits per batch): matmuls 70% of GPU time,
5.6 TFLOPS, identical with coopmat off. But the GPU is busy for only **0.72 s of the 1.79 s** a 512-token
batch takes: all 120 expert matmuls run on the GPU, so the experts of the 20 CPU layers (~11 GB at their
quant sizes) are copied over PCIe every batch, ~10 GB/s effective (an estimate from the timings, transfers
not measured directly). The card's link is PCIe 4.0 x16 (the GPU function's own "2.5 GT/s x1" is a
placeholder from DG2's internal switch).

**Peaks for comparison:** ~138 TFLOPS FP16 (XMX) and ~17.2 TFLOPS FP32 (vector) at 2.1 GHz, from
[Tom's Hardware's A770 review](https://www.tomshardware.com/reviews/intel-arc-a770-limited-edition-review);
they equal 512 XMX engines x 128 FP16 ops/clock x 2.1 GHz. Intel's
[spec page](https://www.intel.com/content/www/us/en/products/sku/229151/specifications.html) lists XMX engine
counts and INT8 TOPS but no FP16/FP32 rates. The coopmat matmuls reach **2-3.5% of the XMX peak**.

## Shader assembly (`intel-shader-dpas-spills-inkling-pp512.txt`)
`INTEL_DEBUG=cs MESA_SHADER_CACHE_DISABLE=true` during an Inkling pp512 run: the coopmat matmul shaders do
contain `dpas.8x8`, 8 of them statically among 1,600-3,300 instructions, and most **spill registers**
(47-56 spills, ~120 fills; SIMD8, 128 GRF mode). #32706 reported no spills on Mesa 26.2.7. Two large SIMD32
shaders without dpas spill heavily (795 and 1,156 spills); not identified yet.

## Decode regression with coopmat on
Profile of one Inkling token (`perf-cm-<on|off>-inkling-tg16*.txt`, repeated in reverse order with the same
result): 74.9 ms on vs 68.5 ms off. About half of the difference is three ops: tiny f32 matmuls
(`MUL_MAT f32 m=1025 n=24 k=16`: 3.4 vs 1.8 ms; `m=4 n=2304 k=2`: 1.7 vs 0.9 ms) and flash attention
(4.5 vs 3.6 ms). The rest is a uniform 5-10% slowdown of unrelated small ops (RMS_NORM_MUL, CONCAT, MUL,
ADD). Not explained yet.

## Also in this session
Prebuilt vs fork rechecked after the BIOS change (`parity-*`): Inkling pp512 312.5 vs 312.4, tg128 16.37 vs
16.38; Qwen4 pp512 286.5 vs 281.6 (noise), tg128 24.21 vs 24.35. The builds still match. Qwen4 tg128 fell
from ~25.0 (finding 07) to ~24.3, likely the CPU power limits (20 layers of experts run on the CPU).

## Interpretation
1. For IQ/NVFP4 weights, XMX is used but starved: with a 16x16 output per subgroup, dequantization and
   shared-memory loads dominate, and register spills add to it. Not a sign that Mesa's coopmat is broken.
2. For K-quants and Q8_0, XMX is skipped on purpose, because DP4A measured faster than this coopmat shader.
   The int8 XMX shape is available but unused on Intel.
3. Flash attention runs scalar; it matters more at long context (finding 09).

## Next steps
Roadmap phase 2 (the decode regression) and phase 3 (DG2 coopmat tiling without spills, int8 XMX for
K-quants/Q8_0, XMX flash attention).
