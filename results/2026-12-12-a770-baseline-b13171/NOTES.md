# Baseline: self-built fork vs official prebuilt, b13171

Question: does our own Vulkan build of llama.cpp perform the same as the official prebuilt release
at the same commit? If yes, the fork is a valid baseline for patches. Written up in
[finding 07](../../docs/findings/07-self-built-baseline.md).

## Builds
Both are b13171, commit `88405c1af`.
- **prebuilt**: official `llama-b13171-bin-ubuntu-vulkan-x64` release (built upstream on Ubuntu 22.04,
  GCC 11, LunarG SDK glslc, `GGML_NATIVE=OFF GGML_CPU_ALL_VARIANTS=ON GGML_BACKEND_DL=ON`).
- **fork**: `scripts/build-llama.sh -j 4` (Arch, GCC 16.2, shaderc 2026.4, `GGML_NATIVE=ON`, Release).

Both report `matrix cores: KHR_coopmat` (see `fork-test-backend-ops-summary.txt`).

## Commands
```
scripts/bench.sh -s 2026-12-12-a770-baseline-b13171 -b prebuilt|fork -m MODEL -l LABEL -a "ARGS"
```
llama-bench: `-p 512 -n 128 -r 2 -t 8`, plus `-ngl 99 -fa 1` (Inkling IQ3_XXS, all on GPU) or
`-ngl 99 -ncmoe 20 -fa 1` (Qwen4 UD-Q4_K_XL). Run order per model: prebuilt p1, fork p1, fork p2,
prebuilt p2 (ABBA, to spread thermal drift evenly).

## Results (tok/s, mean ± stdev of 2 repetitions)

| Model | Run | pp512 | tg128 |
|---|---|---|---|
| Inkling IQ3_XXS | prebuilt p1 | 312.67 ± 1.18 | 16.45 ± 0.01 |
| | fork p1 | 312.59 ± 0.90 | 16.44 ± 0.01 |
| | fork p2 | 312.51 ± 1.33 | 16.47 ± 0.00 |
| | prebuilt p2 | 312.47 ± 1.20 | 16.47 ± 0.01 |
| Qwen4 Q4_K_XL `-ncmoe 20` | prebuilt p1 | 277.99 ± 37.88 | 25.00 ± 0.20 |
| | fork p1 | 286.29 ± 45.89 | 25.10 ± 0.04 |
| | fork p2 | 280.65 ± 38.50 | 25.21 ± 0.02 |
| | prebuilt p2 | 275.43 ± 45.82 | 25.01 ± 0.14 |

Server (`*-server.server.txt`, Inkling IQ3_XXS, `-c 16384`, ~11K-token prompt, effort `none`):
both builds 209.6 tok/s prompt, 14.6 tok/s generation. The answers are empty because Inkling
reasons even at effort `none` and used all 500 tokens on reasoning (see finding 03); the timings
are still valid. Prompt corpus: llama.cpp `src/` at `88405c1af` (recipe in the file header).

## Conditions and caveats
- Desktop compositor running; an idle Ollama system service was running (no model loaded, no GPU
  device open). No llama.cpp services ran during the benchmarks.
- Earlier in the session the machine hard-reset during a `-j 32` build with CPU machine-check
  errors (i9-13900K on a 2023 BIOS). The builds and all benchmarks here ran with no machine-check
  errors logged. Treat CPU-side numbers (Qwen4 with experts on CPU) with that in mind.
- Qwen4 pp512 has a large spread (±40) in every run, as in session 1; with `-r 2` it cannot
  resolve differences below roughly 15%.
- `fork-test-backend-ops-summary.txt` summarizes `test-backend-ops -b Vulkan0` (26350/26350 passed);
  the full 5 MB log is not committed.
