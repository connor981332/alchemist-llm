# Phase 1: depth, batch size, kernel-level baseline (b13171)

Written up in [finding 09](../../docs/findings/09-depth-batch-kernel-baseline.md). Same machine and fork
build as `2026-12-12-a770-xmx-b13171` (branch `xmx-investigation`, `88405c1af`), right after it. Coopmat on
(default). No other GPU users; no machine-check errors.

Models: Inkling 2 Mini UD-IQ3_XXS (`-ngl 99 -fa 1`) and Qwen4-35B-A3B UD-Q4_K_XL (`-ngl 99 -ncmoe 20
-fa 1`), both with `-ctk q8_0 -ctv q8_0` (the services' KV type), `-t 8`.

## Files
- `kernel-cm-<on|off>-<model>.kernel.txt`: `scripts/kernel_bench.sh` (ops exported with `-c 4096 -ub 512`;
  `kernel-cm-on-<model>.ops.txt`, reused for the off runs), `test-backend-ops perf` on MUL_MAT,
  MUL_MAT_ID and FLASH_ATTN_EXT, coopmat on vs `GGML_VK_DISABLE_COOPMAT=1`. Compare with
  `scripts/kernel_bench_summary.py A B [--phase pp|tg]`.
- `ub-sweep-<model>.llama-bench.txt`: `-b 4096 -ub 512,1024,2048,4096`, pp512/pp4096/tg128. The `-ub 4096`
  case failed (out of device memory); the stderr tail is in the file.
- `depth-<model>.llama-bench.txt`: `-d 0,16384,32768,65536`, pp512/tg128, `-r 2`.
- `perf-<model>-pp512-d<0|32768>.txt`: `GGML_VK_PERF_LOGGER=1 llama-bench -p 512 -n 0 -d N -r 1`. The last
  timing block is the measured batch (Qwen4: last 61 blocks). Summarize with
  `scripts/vk_profile_classes.py FILE [--blocks 61]`.
