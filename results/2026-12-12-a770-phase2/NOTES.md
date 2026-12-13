# Phase 2: the coopmat decode regression (b13171)

Written up in [finding 10](../../docs/findings/10-ub-service-and-coopmat-decode.md). Fork branch `xmx-investigation`
at `88405c1af` (b13171). Inkling 2 Mini UD-IQ3_XXS, `-ngl 99 -fa 1 -ctk q8_0 -ctv q8_0 -t 8`, llama-bench `-r 3`.
No other GPU users (ollama running with no model loaded). No machine-check errors.

- `fork-base-test-backend-ops-summary.txt`: clean full build of b13171, `test-backend-ops -b Vulkan0`.
- `debug-switches.patch`: the temporary env switches used for the bisection (not for upstream):
  - `GGML_VK_DBG_CM_FEATURE_ONLY`: the device is created with the coopmat extension and feature enabled, but
    no coopmat pipelines are built or selected.
  - `GGML_VK_DBG_CM_SCALAR_F32`: everything stays on coopmat except the f32 x f32/f16 matmul pipelines, which
    use the scalar shader with the generic non-coopmat tiles.
  - `GGML_VK_DBG_XE_FA_DGPU`: allow the Intel "xe" flash attention path on discrete Xe1 (item 3).
  - `GGML_VK_DISABLE_NARROW_MUL_MAT` already exists upstream (no narrow-n coopmat tiles for n <= 32).
  `test-backend-ops -o MUL_MAT` passed 2935/2935 with each of the first two.
- `bisect-<arm>-p<pass>.llama-bench.txt`: arms on / off (`GGML_VK_DISABLE_COOPMAT`) / feat / narrow / f32, run
  in mirrored order (on off feat narrow f32 f32 narrow feat off on); the env is in each file's `# env:` line.
- `perf-<on|f32|off>-inkling-tg16[-rep2].txt`: `GGML_VK_PERF_LOGGER=1 llama-bench -p 0 -n 16 -r 1`, order on f32
  off f32 on. Summarize with `scripts/vk_profile_summary.py`.
- `pipeline-stats-f32-matmul.txt`: `GGML_VK_PIPELINE_STATS=matmul_f32_f32` (Mesa's pipeline executable
  statistics) for the coopmat and the scalar f32 matmul shader.
- `fix-<base|fix>-<model>-p<pass>.llama-bench.txt`: the fix (`fix.patch`) against the same tree without it.
  The base arm ran the fork's `llama-bench` with `LD_LIBRARY_PATH` pointing at a copy of the unpatched build's
  `bin/` (the `# env:` line only records `GGML_*` variables).
- `xe-fa-test-backend-ops.txt`: `GGML_VK_DBG_XE_FA_DGPU=1 test-backend-ops -o FLASH_ATTN_EXT` (fix.patch + switch).
- `fa32k-<scalar|xe>-<model>[-rep2].{ops,kernel}.txt`: `scripts/kernel_bench.sh -o FLASH_ATTN_EXT -c 32768`
  (exported graph, f16 KV), order scalar xe xe scalar; compare with `scripts/kernel_bench_summary.py`.
- `xefa-d32k-<model>-<scalar|xe>-p<pass>.llama-bench.txt`: llama-bench `-p 512 -n 128 -d 32768`, f16 KV
  (llama-bench default), `-r 2`, order scalar xe xe scalar, fix.patch applied in both arms.
- `upstream-pr-draft.md`: draft text for the fix's upstream PR (not posted).
