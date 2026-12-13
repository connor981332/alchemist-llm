# Phase 4: MoE and small mat-vec kernels on Alchemist, Inkling's placement applied

Written up in [finding 15](../../docs/findings/15-moe-matvec-occupancy-and-placement.md). Fork branch `alchemist`
(connor981332/llama.cpp) on b13235 (still no newer upstream release). Mesa 26.3.1 ANV, i915, A770 16 GB. No other GPU
users during the runs (both model services stopped, except for the service check); machine-check count 0 after the
first full build and at the end.

Unless noted: Inkling = `Inkling-2-Mini-UD-IQ3_XXS.gguf -ngl 99 -fa 1`, Qwen4 = `Qwen4-35B-A3B-UD-Q4_K_XL -ngl 99
-ncmoe 20 -fa 1`, both `-ctk q8_0 -ctv q8_0 -t 8`, via `scripts/bench.sh -b fork`. A-B-B-A files are named
`<step>-<base|new>-<model>-p<pass>.llama-bench.txt`, run in the order base p1, new p1, new p2, base p2, each `-r 3`
with `-p 512 -n 128 -p 0 -n 128` (llama-bench runs the cross product, so each file has several pp512 and tg128
rows; `abba-<step>-summary.txt` lists them all). "base" is the same binary with the temporary switch
`GGML_VK_AB_BASE=1` (in each file's `# env:` line), removed before each fork commit.

## Start (task 0)
- `build-and-test-start.txt`: clean build of `37e2353c0` (deployed fork) and the full `test-backend-ops -b Vulkan0`:
  26389/26389.

## Inkling placement (task 1)
- `vram-inkling-placement-6-17.txt`: `scripts/vram_probe.sh` on the deployed fork (`installed`, `fork-37e2353c0`)
  with the service's arguments (IQ4_XS, 192K, q8_0, `-b/-ub 2048`, `--fit off`) and the new offload (experts of
  layers 0-6 and 17-23 on the CPU). After load 14,433 MiB; one 194,763-token prompt (515,000 characters of llama.cpp
  `src/`): peak 14,441 MiB, 199.6 tok/s, no errors. Device budget next to the desktop ~14,659 MiB. (A first try with
  600,000 characters was 223K tokens, over the context, and was rejected; overwritten.)
- Applied: `~/.config/llama-server/inkling.env` backed up to `inkling.env.bak-2026-12-13`, OFFLOAD and its comment
  changed, service restarted (the helper reported 13.8 GiB VRAM after start).
- `server-inkling-placement-6-17.txt`: `bench_server.py` against the service, 180,000 characters (73,994 tokens) with
  the needle, effort `none`. With the default `--max-tokens 500` the model used all 500 tokens reasoning and gave no
  answer (needle "MISSING"); with `--max-tokens 4000`: prompt 316.6 tok/s, generation 14.7 tok/s, 625 tokens,
  **needle found**. Earlier sessions' "Inkling misses the needle" (finding 11) had the same 500-token cutoff.

## MoE mat-vec kernels (task 2)
Kernel level, `test-backend-ops perf` on op files cut from the model exports (`kb-base-*.ops.txt`):
`moe-tg-*.ops.txt` = the one-token MUL_MAT_ID ops, `mm-tg-*.ops.txt` = one-token q8_0/K-quant MUL_MATs.
- `kb-base-{inkling,qwen4}.kernel.txt`: start, all MUL_MAT/MUL_MAT_ID. Inkling decode MUL_MAT_ID (8 experts):
  iq2_s 204 us, iq2_xs 107, iq2_xxs 85, iq3_xxs 80, nvfp4 91, iq4_nl 58. Qwen4: q4_K/q5_K gate 10-11, q5_K down 16.5,
  q6_K down 64.
- `sweep-rows-wg.txt`: temporary knobs (rows per workgroup 1-16 for the IQ/FP4 MUL_MAT_ID pipelines, workgroup of
  one or four subgroups). Four subgroups and 4 rows (the default) is best for the IQ types; IQ2_S stays ~204-217 at
  every setting. Qwen4's q6_K down: 64 us with one subgroup (the default for k < 1024), 28 with four; q5_K the other
  way round (16.5 vs 46).
- `isa-stats.txt`: `INTEL_DEBUG=cs`: iq2_s, iq2_xs, iq3_xxs compile alike (SIMD16, ~2,100 instructions, no spills,
  128 GRF, "scheduled with mode none"); shared memory 9,216 / 5,120 / 2,048 bytes.
- Occupancy test (not kept): IQ2_XS with its shared table padded from 4 KB to 8 KB, same code: 107 -> 180-184 us.
  IQ2_S reading the grid from the buffer behind a bool spec constant: 203 -> 184 us, because the shared array was
  still declared (shared_size unchanged); sizing the array with a spec constant (1 entry) gave 78 us.

| step (fork commit) | change | kernel | Inkling tg128 | Qwen4 tg128 | pp512 |
|---|---|---|---|---|---|
| `iqgrid` (`155527baa`) | IQ grids of >= 2 KB read from the buffer in mat-vec (Alchemist) | iq2_s 203 -> 78, iq2_xs 107 -> 73, iq2_xxs 84 -> 75, iq3_s 126 -> 116 (iq3_xxs 79 vs 90: kept in shared) | 27.49 -> 29.80 (+8.4%) | = (26.0 / 26.2) | = |
| `nvfp4` (`75c8bbe0d`) | NVFP4 nibbles loaded as 32-bit words (no OCP FP4 on ANV) | nvfp4 89 -> 74 | 29.82 -> 30.59 (+2.6%) | = | = (Qwen4 305/300 vs 312/311: no NVFP4 in Qwen4, noise) |
| `q6wg` (`758bb8b06`) | four-subgroup workgroups for q6_K MUL_MAT_ID with k < 1024 (Alchemist) | q6_K down 64 -> 28 | = | 26.22 -> 26.86 (+2.4%) | = |
| `q8small` (`e7cbc3c0c`) | no MMVQ for one-token q8_0 with m <= 1024 (Alchemist) | q8_0 m=260 k=8192 26.4 -> 10.9; m=64 8.4 -> 4.8; m=512 8.5 -> 5.6; m=1024 9.8 -> 7.7 | 30.59 -> 30.93 (+1.1%) | 26.80 -> 28.46 (+6.2%) | = |

Checks per step:
- Correctness: `test-backend-ops -o MUL_MAT,MUL_MAT_ID,MUL_MAT_ID_FUSION` (4492/4492) before each A-B, full suite
  after removing the switch: `test-backend-ops-{iqgrid,nvfp4,q6wg}.txt` (summaries) and `test-backend-ops-final.txt`,
  26389/26389 each.
- Output: greedy 96 tokens (`llama-simple` for Inkling, `llama-completion --temp 0` for Qwen4) identical between the
  arms for `iqgrid`, `nvfp4` and `q6wg`. `q8small` changes Qwen4's text at the first list item (each arm deterministic,
  both coherent; Inkling unchanged). Perplexity doesn't reach the one-token path, so: `ppl-ub1-q8small-*-qwen4.txt`
  (`-ub 1`, 8 x 512 tokens of llama.cpp `docs/`): 4.8028 (base) vs 4.8674 (new), higher in every chunk;
  `ppl-ub1-cpu-qwen4-2chunks.txt` and `kld-vs-cpu-q8small-*-qwen4.txt`: KL divergence against the CPU backend's logits
  (4 x 512, `-ub 1`): base 0.02708 +/- 0.0035, new 0.02739 +/- 0.0034, same top token 93.2% vs 92.8%. Both arms are as
  far from the CPU as each other; the perplexity shift is within the GPU-vs-CPU spread (CPU 7.91/7.89 on the first two
  chunks vs base 8.05/7.83, new 8.11/8.01), not a defect.
- `rows-inmodel-inkling.txt`: rows per workgroup for the MoE mat-vecs, in the model (tg128): 1 row 28.86, 2 30.80,
  **4 (default) 31.00**, 8 29.73.
- `perf-{inkling,qwen4}-tg4-after.txt`: per-op profiles after `nvfp4` + `q6wg` (before `q8small`). Inkling: MoE
  mat-vecs ~9.3 ms of 37.1 (were ~12.9 of 41.7, finding 14): nvfp4 44 x 95 us, iq3_xxs 29 x 104, iq2_s 17 x 105 (was
  257). Qwen4: q8_0 m=260 k=8192 40 x 47 us (1.9 ms, the reason for `q8small`), q6_K output 1.33 ms.
- In isolation the dense q8_0 mat-vecs read 520-590 GB/s (weights stay in the 16 MB L2 between repeats); in the model
  20-32 us for the same 2.5-7.4 MB. `kernel_bench` can't see cold-DRAM behaviour; the MoE kernels' 8 experts (12-16
  MB) are also L2-sized there. Judge mat-vec changes in the model.

## Subgroup sweep (task 3, partial)
Of the shaders using subgroup ops (list in the finding), only flash-attention decode is large in these decode
profiles (Inkling 48 x 77 us). `fa-subgroup-inkling-tg128.txt` (temporary knob): scalar FA on Intel runs without
subgroup ops (upstream choice); SIMD16 without subgroups 30.96 vs 30.91 default, SIMD16 with subgroup ops 30.32, SIMD32
with subgroup ops 26.92. Nothing to change. soft_max, argsort and l2_norm (named in the roadmap) don't use subgroup ops.
MULTI_ADD, GATED_DELTA_NET, the HC ops are 7-17 us per call; not measured.

## Final state
- `test-backend-ops-final.txt`: full suite at `e7cbc3c0c`, 26389/26389.
- `cumul-*` (`cumul-summary.txt`): A-B-B-A, deployed fork `37e2353c0` (`-b installed`, "start") vs this session's
  build `e7cbc3c0c` (`-b fork`, "end"): **Inkling tg128 27.49 -> 30.93 (+12.5%)**, pp512 431.8 -> 431.8; **Qwen4 tg128
  26.05 -> 28.45 (+9.2%)**, pp512 306.3 -> 302.9 (start 308.3/304.3, end 301.8/304.0: within the +/-3% Qwen4's prompt
  runs spread over the session; its experts stream over PCIe).
- `fork-patches/`: the four fork commits on top of `37e2353c0` (`git format-patch`, author email replaced).

## Deploy
`scripts/install-fork.sh` at `e7cbc3c0c` -> `fork-e7cbc3c0c`, `current` points at it. Both services started on it and
answered a short `bench_server.py` request (3,000 characters, 100 tokens; `deploy-check.txt`): Qwen4 207.0 / 22.6
tok/s, Inkling (IQ4_XS, new placement) 261.5 / 18.9 tok/s (prompt / generation). A smoke test, not a benchmark. Left
stopped, as found. Machine-check count 0.
