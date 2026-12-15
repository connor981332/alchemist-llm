# 22. Dense q8_0 mat-vec rewritten lean (+4.2% Inkling, +3% Qwen4); Hadamard rotations as a fast transform (+1.8% Inkling); repacked weights measured, not worth it yet

Session 2026-12-15, raw output in [`results/2026-12-15-a770-repack/`](../../results/2026-12-15-a770-repack/).
Fork `alchemist` rebased onto b13312 (backup `alchemist-b13298-backup`; no conflicts). Upstream ggml-vulkan commits
in our areas: 9fcef8970 (IQ3_S/IQ3_XXS mul_mm with packed 16-bit loads: prompts), 0dd4d2268 (top_k_rows op for
qwen4exp; the flash-attention mask optimisation now needs GQA ratio 1 or few rows: touches code we changed, merged
cleanly), 2dbf557c4 (n-first mul_mmq, AMD GCN only). Full test suite 26717/26717 on the final build. Mesa ANV
26.3.1, i915, kernel 7.3.6, A770 16 GB; no newer system packages available. The GPU helper `llama-gpu-awake`
(forcewake + 2400 MHz floor while llama-server works) was installed this session; llama-bench runs don't trigger it,
so the kernel A-B-B-A numbers below are without it.

## Short answer
- **A repacked GPU layout (task 1) was measured with a standalone kernel and is not worth a backend change yet.**
  At Inkling's real shapes, read from VRAM: dense q8_0 3.32 ms per token repacked vs 3.54-3.62 with a lean kernel on
  today's 34-byte blocks (bandwidth limit 3.14); IQ3_XXS 77 vs ~91 µs per call. Together ~0.7 ms per token, under
  the ~1 ms bar for a change that every consumer of both types (mat-vec, MUL_MAT_ID, mul_mm, get_rows, copies) would
  have to understand. Design written for later: [`repack/DESIGN.md`](../../results/2026-12-15-a770-repack/repack/DESIGN.md).
- **IQ3_XXS is not bound by its grid lookups** the way NVFP4 was: removing them makes the kernel slower (106-112 vs
  98 µs in the replica), and reading the grid from its buffer is slower still (122-129).
- **The measurement showed where the q8_0 time goes instead: llama.cpp's generic mat-vec shader.** It compiles to
  ~2,000 instructions for q8_0 (a hand-unrolled loop, B reloaded per row, generic tails, a one-thread reduction).
  A 190-instruction replica on the same blocks ran 3.59 ms per token against the model's 4.33. **Kept: a lean
  one-token q8_0 shader** (`mul_mat_vec_q8_0_lean.comp`, 64 threads in full subgroups of 16, 4 rows per workgroup,
  B loaded once per step, all four rows' 16-bit loads issued together, one row reduced per thread). Used for every
  one-token q8_0 mat-vec with f32 B, also above 1024 rows where MMVQ ran before, which saves the q8_1 quantize
  dispatch too. A-B-B-A on one binary (`GGML_VK_Q8_LEAN`, removed afterwards):

  | | base | lean | change |
  |---|---|---|---|
  | Inkling tg128 | 35.85 | 37.37 | **+4.2%** |
  | Inkling tg128 @ 16K | 32.95 | 33.70 | +2.3% |
  | Inkling pp512 / @ 16K | 446.3 / 367.0 | 446.2 / 366.9 | level |
  | Qwen4 tg128 | 27.31 (± 1.4) | 28.14 | +3.0% |
  | Qwen4 tg128 @ 16K | 26.58 | 27.85 | +4.8% |
  | Qwen4 pp512 | 306 (± 13-34) | 301 (± 10-51) | level within noise |

  The first variant was slow until the loads were taken out of the per-row structs: ANV scheduled struct-based loads
  interleaved with the math (3.94 ms); a raw 16-bit view with B loaded first gave 3.54-3.62.
- **Inkling's rotations (task 2): the KV-cache matrices are Walsh-Hadamard, so they now run as a fast transform.**
  llama.cpp builds them with `ggml_gen_hadamard` (orthonormal Sylvester matrix). The backend recognizes a whole-tensor
  f32 upload with exactly that content in `set_tensor` and remembers the buffer range. Any other write to that range,
  a clear or a free forgets it. `rot_fused.comp` then computes H·x/√D in log2(D) butterfly stages (subgroup shuffles,
  then shared memory) instead of loading the 128x128 matrix. Per call: K 13.0 -> 8.5 µs, **Q 16.2 -> 7.4**, V 10.0 ->
  7.5, after attention 7.5 -> 5.4; the four kernels 2.12 -> 1.32 ms per token in the logger. A-B-B-A
  (`GGML_VK_ROT_FWHT`, removed): **Inkling tg128 36.95 -> 37.60 (+1.8%), at 16K 33.39 -> 33.85 (+1.4%)**, pp512
  level. Tests run every ROT_FUSED case with a random matrix, the exact Hadamard and the Hadamard with one entry
  changed (which must not take the fast path).
- **Depth mix and MoE routing (task 2): no change made.** The depth mix costs ~3 µs per call alone at any stack size
  (new perf cases, n = 2304, B = 2/8/16) but 21.5 µs per call in the model's logger: it waits on its neighbours, it
  isn't slow. The routing kernel (one subgroup per token, 8 arg-max rounds of shuffles) is ~13 µs per call in the
  logger with a few µs of its own work, so at most ~0.2 ms per token is left there. Both are dispatch and serialization
  costs, the megakernel/dispatch-count problem of finding 14, not kernels to tune.
- **Lead for next session: Qwen4's narrow q8_0 mat-vecs** (hyper-connection projections and friends) are 3-30x off
  bandwidth in the model. 40 calls of 260x8192 take a median 38 µs per call in the logger. The same lean kernel
  standalone does them in 17 µs (r4), or 11.6 µs with 256-thread workgroups and 2 rows; 15 calls of 64x2048 take
  13.6 µs in the model against 3 µs standalone. Tune workgroup shape by k (long k, few rows: more threads per row) and
  find out why the model's calls are 2x the standalone ones (the old "3-4x isolated" lead).

## Against stock and the previous install
llama-bench, order stock-old-new-new-old-stock (`stock-vs-fork/`), stock b13171, old = `fork-66940d611` (b13298),
new = this session's build:

| | stock | old fork | new fork | new vs stock | new vs old |
|---|---|---|---|---|---|
| Inkling tg128 | 16.20 | 35.76 | 37.57 | +132% | +5.1% |
| Inkling tg128 @ 16K | 15.12 | 32.93 | 33.86 | +124% | +2.8% |
| Inkling pp512 | 317.4 | 435.2 | 446.4 | +41% | +2.6% (upstream's IQ3_XXS mul_mm loads) |
| Inkling pp512 @ 16K | 196.8 | 356.4 | 366.7 | +86% | +2.9% |
| Qwen4 tg128 | 24.05 | 27.66 | 28.04 (27.6-28.5) | +17% | +1.4% |
| Qwen4 tg128 @ 16K | 21.36 | 25.73 | 27.62 | +29% | +7.4% |
| Qwen4 pp512 | 295 (286-305) | 318.2 | 315.2 | +7% | -1.0% (noise range) |
| Qwen4 pp512 @ 16K | 185.0 | 243.3 | 250.9 | +36% | +3.1% |

The rebase itself lost nothing: the lean A-B-B-A's base arm (rebased build, old q8_0 path) ran Inkling tg128 at 35.85
against the old install's 35.76.

## Deploy
Installed as `fork-e22e09ea4`; both services start and find the needle in a 37K-token prompt with the GPU helper
running (Qwen4 284 / 29.3 t/s, Inkling 351 / 19.9 t/s; clock ~2,200-2,300 MHz, RC6 0% while serving, min freq back
to 300 after stop). Details in the results' `NOTES.md`.

## Decode ceiling (finding 17's table, final build; bytes per token unchanged)

| model, depth | MB/token | ceiling @408 GB/s | measured tg64 | % of @408 | % of @560 GB/s |
|---|---|---|---|---|---|
| Inkling, short / 16K / 32K | 3,357 / 3,753 / 4,039 | 122 / 109 / 101 tok/s | 37.79 / 34.00 / 31.57 | 31 / 31 / 31% | 23 / 23 / 23% |
| Qwen4, short / 16K / 32K (+309 MB on the CPU) | 2,800 / 2,978 / 3,156 | 94 / 91 / 88 | 27.13 (± 3.6) / 27.31 / 26.57 | 29 / 30 / 30% | 24 / 25 / 25% |

Inkling's token (26.5 ms, profile scaled to the measured tg): weight mat-vecs 14.7 ms at 203 GB/s (dense q8_0 3.60 ms
at 309 GB/s, was 4.4 at 254; NVFP4 3.33; IQ3_XXS 2.72; IQ2_S 1.52), other dispatches 8.3 ms (depth mix 1.75 + 0.50,
short conv 1.27, RMS_NORM+MUL 1.05, routing 0.68, rotations 0.70 + ~0.3), attention 1.8, loop controllers 1.4.

## Method notes
- The standalone harness (`repack/repack.cpp`, Vulkan, no dependencies) keeps every weight copy in device-local
  memory, runs 256 dependent calls with a barrier between them, each on a different copy (>= 256 MB of q8_0 copies,
  8 random experts of 128 for IQ3_XXS), takes the median of 9, and checks against a CPU reference. It reproduces the
  model's per-call times for llama.cpp's own shader (m = 1024: 15.1 vs 14.9 µs scaled logger) where `kernel_bench.sh`
  ran from L2. ReBAR-mapped vs staged device memory made no difference; the clock held 2400 MHz during runs.
- In the model, the one-token q8_0 path above 1024 rows was MMVQ, not the dequant shader (the first harness comparison
  didn't match the model until that was found).
