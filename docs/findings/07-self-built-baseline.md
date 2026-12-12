# 07 — Self-built llama.cpp matches the official prebuilt

Before testing patches we need a build of our own that performs like the official release, so that
any speed change can be attributed to the patch rather than to the build. Raw output:
[`results/2026-12-12-a770-baseline-b13171/`](../../results/2026-12-12-a770-baseline-b13171/).

## Setup
- **prebuilt**: official b13171 `ubuntu-vulkan-x64` release (generic CPU variants, GCC 11, LunarG glslc).
- **fork**: [connor981332/llama.cpp](https://github.com/connor981332/llama.cpp) at the same commit
  (`88405c1af`), built with `scripts/build-llama.sh` (native Release, GCC 16, Arch shaderc).
- `scripts/bench.sh`, llama-bench pp512/tg128, `-r 2 -t 8`, runs ordered prebuilt-fork-fork-prebuilt.

## Results (tok/s, mean of both passes)

| Test | prebuilt | fork | difference |
|---|---|---|---|
| Inkling IQ3_XXS all-GPU, pp512 | 312.6 | 312.6 | 0.0% |
| Inkling IQ3_XXS all-GPU, tg128 | 16.46 | 16.46 | 0.0% |
| Qwen4 Q4_K_XL `-ncmoe 20`, pp512 | 276.7 (±40 per run) | 283.5 (±40 per run) | +2.4%, within noise |
| Qwen4 Q4_K_XL `-ncmoe 20`, tg128 | 25.01 | 25.16 | +0.6% |
| Inkling server, ~11K prompt (pp / tg) | 209.6 / 14.6 | 209.6 / 14.6 | 0.0% |

`test-backend-ops -b Vulkan0` on the fork: 26350/26350 passed.

## Conclusions
- **GPU-only work is identical** between the two builds. The fork is a valid baseline for Vulkan
  kernel changes; patches should still be compared against the fork built from their parent commit.
- **Qwen4 generation is 0.6% faster on the fork**, consistently in both passes. Probably the CPU-side
  expert layers (native `-march` build with GCC 16 vs the prebuilt's runtime-selected CPU variant).
  Not measured: rebuilding with `build-llama.sh --release-flags` would test it. Too small to matter
  for GPU work, but don't compare a fork build against prebuilt numbers on CPU-offload configs.
- **Qwen4 pp512 is noisy** (±40 tok/s per run, also in session 1). Use more repetitions (e.g. `-r 5`)
  when a change targets prompt processing on that config.

## Correction: XMX / cooperative matrix
Earlier docs said llama.cpp reports `matrix cores: none` on the A770. That was wrong: both builds
report `matrix cores: KHR_coopmat`, and so did session 1's raw perf log at the same build. The
driver exposes cooperative matrix and llama.cpp detects it. Whether the matrix multiplications
actually run on the XMX units, and how fast, is now roadmap item 1 (not measured yet).

## Caveats
- One machine. The CPU had a machine-check crash under a 32-job build earlier in the session
  (2023 BIOS on an i9-13900K); no machine-check errors were logged during these runs.
- `bench.sh` now records each server's reported build, but both builds report the same
  `b13171-88405c1af`; only the binary directory in the file header distinguishes them.
