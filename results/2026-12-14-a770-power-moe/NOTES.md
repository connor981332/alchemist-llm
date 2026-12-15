# 2026-12-14 (evening): GPU power knobs on the services, NVFP4 mat-vec decode, rebase onto b13298

Conclusions: [finding 21](../../docs/findings/21-power-knobs-and-nvfp4-alu-decode.md). Environment: `sysinfo.txt`.
Fork `alchemist` rebased onto b13298 (3 upstream ggml-vulkan commits: misaligned MUL_MAT_ID ids, a dequant+transpose
path for Q5/Q4_1/IQ4_NL KV caches, BF16 matmul output on CPU/CUDA; no conflicts). Backup branch `alchemist-b13269-backup`.

## Files
- `pm/qwen4-service.txt`, `.jsonl`, `.server.log`: the Qwen4 service (exact service arguments, MTP on, 256K, q8_0 KV,
  `fork-26b13f2d0`) under each power-management state, set by `scripts/gpu-pm-knobs.sh` (root), 2 greedy 735-token
  generations per state (`bench_server.py --temperature 0 --seed 1`, 6000-char source prompt), each state between
  `default` runs (A-B-B-A); `gpu_pm:` lines are `scripts/gpu_pm_sample.sh` (mean clock, RC6 share, board power).
  Run 1 (default) is warm-up and left out of the means.
- `pm/inkling-service.txt`: the same for the Inkling service (IQ4_XS, 14 CPU expert layers, 192K), 800-token generations.
- `pm/idle-power.txt`: 20 s idle per state, no server running.
- `abba/nvfp4alu-inkling-*.txt`: llama-bench A-B-B-A, NVFP4 mat-vec decode with the shared-memory tables (base,
  `GGML_VK_NVFP4_LUT=1`) vs ALU decode (new), one binary.
- `rebase-check.txt`: Inkling tg128, `fork-26b13f2d0` (b13269) vs the b13298 build with the same NVFP4 decode, O-N-N-O.
- `test-nvfp4-alu.txt`, `test-backend-ops-nvfp4alu.log`: NVFP4 op tests and the full suite on the final build.
- `ab.sh`: copy of last session's A-B-B-A helper.

## Key numbers
Qwen4 service, generation tok/s (means of the runs; draft acceptance 479/768 in every run):

| state | tok/s | vs default | clock MHz | RC6 | board W generating | board W idle |
|---|---|---|---|---|---|---|
| default (all `default` runs) | 28.3 (27.5-29.3) | | 1,840 | 0.3% | 93 | 38 |
| slpc_ignore_eff_freq=1 | 28.2 | 0% | 1,805 | 0.3% | 91 | not measured |
| slpc_power_profile power_saving | 17.6 | -38% | 804 | 0.1% | 64 | not measured |
| min freq 1800 | 30.1 | +6% | 2,010 | 0.3% | 99 | 38 |
| min freq 2400 | 32.0 | +13% | 2,385 | 0.4% | 120 | 38 |
| forcewake | 32.8 | +16% | 2,017 | 0% | 116 | 69 |
| forcewake + min 2400 | 35.4 | +25% | 2,388 | 0% | 132 | 87 |

Inkling service: default 20.0 (19.9-20.3) tok/s at 116 W; min 2400 20.4 (+2%) at 130 W; forcewake + min 2400 22.3
(+11%) at 143 W.

Kernel (test-backend-ops perf, Inkling's decode MUL_MAT_ID, 8 experts, from L2):

| change | NVFP4 (m 2304, k 1152) | IQ3_XXS (k 2304) | IQ2_S |
|---|---|---|---|
| base (tables) | 73.3 µs | 80.1 | 77.9 |
| NVFP4 ALU decode (kept) | 58.4 | | |
| IQ3_XXS grid indices as 16-bit loads (rejected) | | 79.7-80.9 (level) | |
| one-subgroup workgroups (rejected) | 73.0 | 100 | 254 |

Inkling llama-bench, NVFP4 ALU decode: tg128 35.17/35.16 -> 35.77/35.78 (+1.7%), tg128 @16K 32.39/32.39 -> 32.93/32.93
(+1.7%), pp512 435.1/435.0 -> 435.2/435.3, pp512 @16K level. Rebase: b13269 35.53/35.53 vs b13298 35.64/35.63.

Other experiments (all rejected, code not kept):
- `abba/q8rows4-*`, `abba/q8rows1-*`: dense q8_0 mat-vec rows per workgroup (2 is the default on Intel), tg128 only,
  `-r 3`: 4 rows 36.28/36.28 -> 35.55/35.56 (-2.0%); 1 row 36.26/36.26 -> 36.32/36.33 (+0.15%, noise).
- `abba/scwg32-*`: fused short conv with 32-thread workgroups (256 default). Logger per call 8.57 -> 6.90 µs (64: 7.13,
  128: 7.98, 16: 6.91), but tg128 35.73/35.76 -> 35.67/35.67, @16K 32.87/32.92 -> 32.83/32.83, pp level.

## Final build and deployment
- Fork `66940d611` (NVFP4 ALU decode on b13298), patch in `fork-patches/`; full suite 26602/26602
  (`test-backend-ops-nvfp4alu.log`); Machine Check count 0 after every build.
- `perf-inkling-d0.txt`, `profile-inkling-d0.txt`: decode profile after the NVFP4 change.
- `ceiling/`: finding 17's inputs on the final build (`ceiling.sh`); tg64 Inkling 35.95 / 32.95 / 31.01 at 0 / 16K /
  32K, Qwen4 24.05 ± 4.02 / 25.34 / 25.30 (the short-context Qwen4 run is noisy again).
- Installed as `fork-66940d611` (`install-fork.log`); `deploy-needle-*.txt`: both services, 29K-token needle found
  (Inkling 359 / 19.0 t/s, Qwen4 249 / 20.8 t/s with 158/375 drafts accepted, no GPU helper). Both services left stopped,
  as found.
