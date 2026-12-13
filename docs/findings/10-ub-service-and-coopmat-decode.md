# 10 — Coopmat f32 matmuls cause the Inkling decode regression; `-ub 2048` is a trade-off for Qwen4

Phase 2 of the roadmap and the tuning check from finding 09. Fork b13171 (`88405c1af`) and the official
prebuilt b13171, Mesa 26.3.1 ANV, i915. Raw output:
[`results/2026-12-12-a770-ub-service/`](../../results/2026-12-12-a770-ub-service/) and
[`results/2026-12-12-a770-phase2/`](../../results/2026-12-12-a770-phase2/).

## Short answer
- **The coopmat decode regression (finding 08) comes entirely from the f32 x f32 matmul pipelines.** Building
  only those from the scalar shader on Alchemist brings Inkling tg128 from 16.24 to **17.85 tok/s (+9.9%)**,
  the same as coopmat off, and keeps the coopmat prompt gain (pp512 -1.0%). `test-backend-ops` passes
  26350/26350. A one-hunk patch for upstream (`fix.patch`).
- Running the coopmat f32 shader also slows **the other ops in the graph** (flash attention, RMS_NORM_MUL, MUL,
  ...): with the fix they return to their coopmat-off times. Why is not known; a lead for a Mesa report.
- **`-ub 2048` in the Qwen4 service: prompts +36% (9K) / +20% (62K), generation -16%**, because `--fit` moves
  about six more layers of experts to the CPU to make room. A trade-off, not a free win.
- **`-ub 2048` in the Inkling service: prompts +14% / +8%, generation unchanged** (placement is fixed by
  `--override-tensor`). It fits in VRAM at 192K context.
- **The Intel "xe" flash attention path, forced on for the discrete A770, speeds prompts at 32K context by
  +140% (Inkling) and +41% (Qwen4)** with f16 KV (6.3x faster attention kernel), with 4 of 6095 FA tests slightly
  over tolerance. It does not take the services' q8_0 KV on Xe1 yet. Phase 3 is "extend the existing path".

## 1. Batch size at the services' real settings (`results/2026-12-12-a770-ub-service/`)
Prebuilt b13171, each service's exact arguments, only `--ubatch-size` changed, order 1024-2048-2048-1024,
`bench_server.py` short and deep (needle) prompts. tok/s from the server's timings, mean of two passes.

| | Qwen4 `-ub 1024` | Qwen4 `-ub 2048` | Inkling `-ub 1024` | Inkling `-ub 2048` |
|---|---|---|---|---|
| Short prompt (9K / 11K tokens) | 249.6 | **339.2 (+36%)** | 256.2 | **292.8 (+14%)** |
| Generation after short | 24.3 | **20.3 (-16%)** | 12.7 | 12.6 |
| Deep prompt (62K / 81K tokens) | 169.5 | **203.5 (+20%)** | 130.2 | **141.0 (+8%)** |
| Generation after deep | 24.1 | **20.5 (-15%)** | 10.7 | 10.6 |

- Per-pass values agree within 1-2% except Qwen4 generation (23.5-24.9 at 1024, 20.1-20.5 at 2048), which
  varies with the MTP draft acceptance (temperature 1.0). Acceptance was 0.50-0.56 at 1024 and 0.53-0.57 at
  2048, so the drop is not from worse drafts.
- **Expert placement** (`qwen4-fit-params.txt`, `llama-fit-params` with the service's arguments minus MTP):
  `-ub 1024` puts the experts of layers 14-40 (and part of 13) in system RAM; `-ub 2048` those of layers 8-40
  (and part of 7). The larger compute buffer costs ~6 layers of experts on the GPU.
- Inkling's compute buffer grows from 1.47 to 2.30 GiB (server log); it still fit at 192K with the desktop
  running. Free VRAM headroom was not measured.
- Needle: found in all four Qwen4 deep runs. Inkling found it in two of four (one per `-ub`); in the other two
  its reasoning (Inkling reasons even at effort `none`) used the 500-token budget before any answer.

What it means for an agent turn (estimate from these rates, not measured): Qwen4 with 30K new prompt tokens
and 1,000 generated is ~191 s at 1024 vs ~170 s at 2048; with 3K new tokens (a turn on a cached prefix) it is
~53 s vs ~58 s. `-ub 2048` helps turns dominated by new prompt and hurts turns dominated by generation.

## 2. The coopmat decode regression (`results/2026-12-12-a770-phase2/`)
Finding 08: with coopmat on, Inkling decode is 11% slower; the profile showed the tiny f32 matmuls, flash
attention, and a uniform 5-10% slowdown of unrelated small ops. Finding 09: not reproducible in isolated kernels.
In-model bisection with temporary switches (`debug-switches.patch`), Inkling IQ3_XXS all-GPU, q8_0 KV,
llama-bench `-r 3`, order on-off-feat-narrow-f32-f32-narrow-feat-off-on, mean of both passes:

| Arm | pp512 | tg128 |
|---|---|---|
| coopmat on (default) | 316.4 | 16.24 |
| coopmat off (`GGML_VK_DISABLE_COOPMAT`) | 222.7 | 17.88 |
| coopmat device feature on, no coopmat pipelines | 222.6 | 17.89 |
| no narrow-n coopmat tiles (`GGML_VK_DISABLE_NARROW_MUL_MAT`) | 317.0 | 16.21 |
| **coopmat on, f32 matmuls on the scalar shader** | **313.6** | **17.91** |

- Enabling the coopmat feature on the device costs nothing; the narrow-n tile is not the cause.
- On the A770, flash attention never uses coopmat (the coopmat1 FA path needs a 16x16x16 shape and falls back to
  scalar), so "coopmat except flash attention" is the same as coopmat on.
- **Decode profile** (`perf-<on|f32|off>-inkling-tg16*.txt`, logger timing per token): coopmat on 76.6 ms,
  f32-scalar 70.0 ms, coopmat off 70.0 ms. With the f32 switch every op returns to its coopmat-off time, not only
  the f32 matmuls: `MUL_MAT f32 m=1025 n=24 k=16` 3.31 → gone from the top list, flash attention 4.44 → 3.60 ms,
  RMS_NORM_MUL 7.25 → 6.87 ms, MUL 4.11 → 3.97 ms; "everything else" averages 10.9 vs 9.7 us per dispatch.
- Shader statistics (`pipeline-stats-f32-matmul.txt`, Mesa's pipeline executable statistics): both f32 shaders
  run at SIMD8 and spill (coopmat: 56 spills, 2 KiB scratch, 6 KiB shared memory, `dpas`; scalar: 45 spills,
  1 KiB scratch, 4.3 KiB shared). Spilling alone does not explain the neighbour slowdown, since the scalar
  shader spills too. **Not explained**; candidates for a Mesa (ANV) report: scratch-size changes between
  dispatches, or state changes around `dpas` shaders. A reproducer would interleave small coopmat dispatches
  with small elementwise ones and time the elementwise ones.

### The fix (`fix.patch`)
On Alchemist (`ggml_vk_intel_alchemist`), the `matmul_f32_f32` and `matmul_f32_f16` pipelines are built from
the scalar shader with the generic non-coopmat small and medium tiles; all other coopmat pipelines are unchanged.
`test-backend-ops -b Vulkan0`: 26350/26350. Against the same tree without the patch (`fix-*`, A-B-B-A):

| | base | fix | change |
|---|---|---|---|
| Inkling tg128 (`-r 3`) | 16.24 | **17.85** | **+9.9%** |
| Inkling pp512 | 316.6 | 313.4 | -1.0% |
| Inkling pp2048 | 296.5 | 293.7 | -1.0% |
| Qwen4 tg128 (`-ncmoe 20`, `-r 5`) | 23.96 | 24.24 | +1.2% (noise level) |
| Qwen4 pp512 / pp2048 | 289 / 286 | 298 / 290 | noise (±10-34 per run) |

The prompt cost: in the prompt graph some f32 matmuls are faster through coopmat (finding 08's profiles:
`m=64 n=512 k=4608` 174 vs 328 us, `m=2304 n=512 k=64` 66 vs 85 us), ~10 ms of a 1.6 s batch. Choosing by
shape (coopmat for large k, scalar for the tiny decode shapes) could keep both, at the cost of a second f32
pipeline set; a follow-up if reviewers want it.

## 3. Probe: the Intel "xe" flash attention path on the discrete A770
ggml-vulkan has an Intel flash attention path (`get_xe_fa_tuning_params`; `flash_attn_prefill.comp`,
`flash_attn_decode_phase_{1,2}.comp`) with Xe1 settings (subgroup size 8, 8x8x16 coopmat), but it is enabled on
Xe1 only for integrated GPUs (`device->uma`). The switch `GGML_VK_DBG_XE_FA_DGPU` lifts that. On Xe1 the path
takes only f16 K/V (q8_0 only for Xe2 decode), so the services' q8_0 KV cache would not use it as is.

- Correctness (`xe-fa-test-backend-ops.txt`): 6091/6095 FLASH_ATTN_EXT tests pass; the 4 failures are f16 KV
  cases with errors of 0.00057-0.00108 against a 0.0005 tolerance (precision, not garbage).
- Kernel level, f16 KV, `-c 32768` (`fa32k-<scalar|xe>-<model>[-rep2].kernel.txt`, two passes agree within 1%):

| Op | scalar | xe | speedup |
|---|---|---|---|
| Inkling FA, 512 queries x 32K KV, hs 128, 24 heads | 244 ms (0.84 TFLOPS) | 38.4 ms (5.37) | **6.3x** |
| Inkling FA, 512 queries x 1.5K KV (window layers) | 8.1 ms (1.20) | 1.72 ms (5.60) | 4.7x |
| Qwen4 FA as exported (hs 256, 16 heads, 8 queries, 32K KV) | 242 ms (1.13) | 94 ms (2.92) | 2.6x |

  The Qwen4 export shows 8 queries rather than 512 for its prompt graph; not looked into.
- In-model, llama-bench `-p 512 -n 128 -d 32768`, f16 KV, `-r 2`, order scalar-xe-xe-scalar
  (`xefa-d32k-<model>-<scalar|xe>-p<pass>.llama-bench.txt`), fix.patch applied in both arms:

| At 32K context, f16 KV | scalar FA | xe FA | change |
|---|---|---|---|
| Inkling IQ3_XXS pp512 | 106.3 | **255.6** | **+140%** |
| Inkling tg128 | 16.20 | 15.77 | -2.7% |
| Qwen4 Q4_K_XL (`-ncmoe 20`) pp512 | 148.8 | **209.4** | **+41%** |
| Qwen4 tg128 | 22.1 | 22.2 | noise |

  For comparison, today's q8_0 KV on the scalar path (finding 09, without fix.patch): Inkling 144.2, Qwen4 148.9
  at 32K. Even against that, xe with f16 KV is +77% (Inkling) and +41% (Qwen4), but f16 KV needs twice the
  KV memory, which the services cannot spare at 192K-256K context.

## Conclusions
1. Phase 2 has its patch: small, measured, correctness-tested. It is committed on the fork's `alchemist` branch;
   sending it upstream is deferred (roadmap, Upstream backlog).
2. Qwen4 `-ub 2048` trades generation speed for prompt speed; Inkling `-ub 2048` is a small free prompt gain.
   **Decision:** Inkling's service moves to `-ub 2048`; Qwen4's stays at 1024, because most agent turns run on a
   cached prefix with a few thousand new tokens, where 1024 is faster (the ~53 s vs ~58 s case above).
3. Phase 3's flash attention item looks like **"tune and enable the existing xe path on discrete Xe1"** rather
   than a new kernel. The path exists, is correct within ~2x of test tolerance, and already gives +41-140% prompt
   speed at 32K. Open work: accept q8_0 K/V on Xe1 prefill (the services' cache type), fix the small precision
   misses, use it for prompts only (decode was 2.7% slower on Inkling), check Xe1 tuning (the decode settings
   and tile sizes were written for integrated Xe1), then measure at the real service settings.

## Caveats
One machine and one Mesa version. Server runs sample at temperature 1.0 as the services do. The xe numbers use
f16 KV; the services use q8_0. No machine-check errors during the session.
