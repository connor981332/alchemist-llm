# 04 — Decode is dispatch-overhead bound

## Observation
Inkling 2 Mini fully on the GPU decodes at only ~16.4 tok/s, and file size barely matters:

| all-GPU, llama-bench | pp512 | tg128 |
|---|---|---|
| UD-IQ3_XXS (10.9 GiB) | 312 | 16.4 |
| UD-Q3_K_XL (12.7 GiB) | 344 | 16.3 |

Not CPU bound either: `-t 1` and `-t 8` give 16.39 vs 16.41 tok/s. Flash attention off: 16.7.

## Profile
`GGML_VK_PERF_LOGGER=1`, IQ3_XXS, one decoded token (`scripts/vk_profile_summary.py`;
raw: `results/2026-12-a770-session1/inkling-iq3xxs-vk-perf-logger.txt`):

| | Dispatches/token | GPU time share |
|---|---|---|
| Weight matmuls (`MUL_MAT_ID_VEC`, quantized `MUL_MAT_VEC`) | 385 | 29% |
| Everything else (norms, MUL, SCALE, ADD, CONCAT, TANH, SUB, SSM_CONV, ...) | 4,821 | **71%**, avg ~11 us each |

Biggest non-matmul consumers: fused `RMS_NORM_MUL` (152x, 7.5 ms), `MUL` (557x), `SCALE` (533x),
`ADD` (408x), `CONCAT` (413x), `TANH` (289x). The logger inflates times (~75 ms vs ~61 ms real per token).

Even the weight matmuls are below bandwidth limits: e.g. `MUL_MAT_ID_VEC iq3_xxs` 8 experts of
2304x2304 at ~3 bpw ≈ 16 MB in ~107 us ≈ 150 GB/s, vs ~560 GB/s rated.
`MUL_MAT_ID_VEC nvfp4` (FP4 emulation) takes ~7% of the token.

## Interpretation
Inkling's looped design plus many small auxiliary ops (gates, short convolutions, loop controls,
relative attention) produce thousands of tiny dependent GPU jobs per token, each paying launch +
barrier cost. Software (fusion, fewer barriers, persistent kernels) is the lever; the kernel driver
probably isn't, since work is submitted in large batches.

## Upper bound (back of envelope)
Removing small-op overhead entirely leaves ~21 ms of matmuls (logger time) -> ~45 tok/s; making the
matmuls bandwidth-efficient could go higher. Plausible with real work: ~30-40 tok/s.

## Next steps
See `docs/roadmap.md`: op fusion for Inkling's patterns in ggml-vulkan; investigate barrier cost on
Arc; NVFP4 -> integer repack at load.
