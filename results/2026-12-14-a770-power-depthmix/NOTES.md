# 2026-12-14: rebase onto b13269, Inkling critical path (depth mix, rotation chains), MoE rows sweep

Conclusions: [finding 20](../../docs/findings/20-inkling-rotation-fusion-and-critical-path.md). Environment:
`sysinfo.txt`. Fork `alchemist` rebased onto b13269 (upstream compiles shaders at first use with shaderc), commits
`c54509704` (depth mix tail in registers), `239cab510` (rotation fusion), `26b13f2d0` (graph debug output); installed as
`fork-26b13f2d0`. Models and settings as in `docs/methodology.md`: Inkling UD-IQ3_XXS `-ngl 99 -fa 1`, Qwen4 UD-Q4_K_XL
`-ngl 99 -ncmoe 20 -fa 1`, q8_0 KV, `-t 8`.

## Files
- `ab.sh`: A-B-B-A llama-bench on one binary with an env switch (base env, new env); output in `abba/<name>-*.txt`.
- `abba/`: every A-B-B-A of the session.
  - `dmsplit-*`: depth mix over 9 workgroups in two dispatches, `dmgs-*`: one dispatch with a grid barrier
    (both negative; code in `depthmix-split-experiment.patch`).
  - `dmkeep-*`: depth mix tail in registers (kept).
  - `win30-*`: graph_optimize window 30 (noise).
  - `rot*-inkling-*`: rotation fusion versions:
    - `rot`: first version, all sizes;
    - `rot8`: only up to 8 tokens;
    - `rot8b`: cheap parser exit;
    - `rot8c`: at most 256 rows;
    - `rotv2`: subgroup reduction;
    - `rotv3`: per-element q8_0 quantization, kept.
  - `rotv3-qwen4-*`: Qwen4 check.
  - `nvfp4rm8-*`: NVFP4 MUL_MAT_ID at 8 rows per workgroup.
- `perf-depthmix-*.txt`, `perf-dmkeep-*.txt`: perf-logger decode profiles of the depth-mix variants.
- `perf-concurrent-before-rot.txt`: `GGML_VK_PERF_LOGGER_CONCURRENT=1` profile (every barrier group timed as it runs).
- `sync-levels-window.txt`, `sync-levels-rot.txt`: barrier groups vs true dependency depth per decode token
  (`scripts/vk_sync_levels.py` on `GGML_VK_SYNC_LOGGER=1 GGML_VK_SYNC_LOGGER_SRCS=1` output).
- `moe-rows-per-wg-sweep.diff`: the temporary rows-per-workgroup switch for the MoE mat-vecs (not committed).
- `ceiling/`: finding 17's ceiling inputs on the final build (`ceiling.sh`), `profile-inkling-d0.txt`.
- `stock-vs-fork/`: Inkling, stock b13171 vs fork, S-F-F-S.
- `deploy-needle-*.txt`: both services on `fork-26b13f2d0`, `bench_server.py --needle` (findings corpus, 80K chars).
- `test-backend-ops-final.log`: full suite on the final fork build, 26538/26538.
- `pm_ab.sh`: the prepared service A-B-B-A for the power knobs (needs `scripts/gpu-pm-knobs.sh` running as root);
  **not run this session** (the root helper was never started).

## Key numbers
| change | Inkling tg128 | tg128 @16K | pp512 | Qwen4 |
|---|---|---|---|---|
| depth mix split, 2 dispatches | 33.64 -> 32.18 | | | |
| depth mix split, grid barrier (256 x 9) | 33.65 -> 32.76 | | | |
| depth mix tail in registers (kept) | 33.78/33.73 -> 33.83/33.84 | 31.32/31.30 -> 31.33/31.33 | 435.1/435.4 -> 435.6/435.5 | no depth mix |
| graph_optimize window 30 | 33.82 -> 33.74 | | | tg noise |
| rotation fusion, all sizes | 33.83 -> 35.28 | 31.33 -> 32.40 | 435.5 -> 423.4 | |
| rotation fusion final (kept) | 33.81/33.84 -> 35.40/35.40 | 31.28/31.34 -> 32.59/32.63 | 435.3 -> 435.4 | 27.00/27.59 -> 27.49/27.21 (noise; no rotations) |
| NVFP4 MUL_MAT_ID 8 rows/WG | 35.40/35.40 -> 35.33/35.32 | 32.63/32.63 -> 32.47/32.58 | level | |

Stock b13171 vs fork, Inkling (S-F-F-S, means): tg128 16.23 -> 35.41 (+118%), tg128 @16K 15.13 -> 32.61 (+116%),
pp512 317.4 -> 435.2 (+37%), pp512 @16K 196.9 -> 356.4 (+81%).

Ceiling (tg64, final build): Inkling 35.14 / 32.36 / 30.55 at 0 / 16K / 32K; Qwen4 24.59 ± 5.65 / 25.24 / 25.27.
