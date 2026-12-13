# Draft upstream PR (not posted; needs the maintainer's OK)

**Title:** vulkan: use the scalar f32 matmul on Intel Alchemist with coopmat

Since #32706 enabled coopmat on Alchemist (DG2), token generation on models with small f32 matmuls in the graph
got slower. On an A770 (Mesa 26.3.1 ANV) with Inkling 2 Mini IQ3_XXS, tg128 is 16.2 t/s with coopmat versus
17.9 t/s with `GGML_VK_DISABLE_COOPMAT=1`.

Bisecting in the model: enabling the coopmat device feature without coopmat pipelines costs nothing, and
disabling the narrow-n tiles changes nothing. Building only `matmul_f32_f32` / `matmul_f32_f16` from the scalar
shader recovers all of it. The decode graph's f32 matmuls are tiny (e.g. m=1025 n=24 k=16, m=4 n=2304 k=2) and
take about twice as long through coopmat. Running them through coopmat also slows the other dispatches in the
graph by 5-10% (flash attention, RMS_NORM_MUL, ...), which is not yet understood; with this change every op
returns to its coopmat-off time.

This PR builds the f32 x f32/f16 matmul pipelines from the scalar shader, with the generic non-coopmat tiles, on
Alchemist only. All other coopmat pipelines are unchanged.

`test-backend-ops -b Vulkan0`: 26350/26350 passed.

A770 16 GB, Mesa 26.3.1, i915, llama-bench, q8_0 KV, A-B-B-A:

| model | test | master | PR | change |
|---|---|---|---|---|
| Inkling 2 Mini IQ3_XXS | tg128 | 16.24 | 17.85 | +9.9% |
| Inkling 2 Mini IQ3_XXS | pp512 | 316.6 | 313.4 | -1.0% |
| Inkling 2 Mini IQ3_XXS | pp2048 | 296.5 | 293.7 | -1.0% |
| Qwen4-35B-A3B Q4_K_XL (`-ncmoe 20`) | tg128 | 23.96 | 24.24 | +1.2% |
| Qwen4-35B-A3B Q4_K_XL (`-ncmoe 20`) | pp512 | 289 | 298 | noise |

The 1% prompt cost comes from a few larger f32 matmuls that coopmat does speed up (e.g. m=64 n=512 k=4608).
Selecting by shape could keep those, at the cost of a second set of f32 pipelines; happy to do that if
preferred. Not tested on A380/A580/A750 or Windows.

(Disclosure line per the repo's contribution rules, e.g. "Assisted-by: Claude", as the maintainer chooses.)
