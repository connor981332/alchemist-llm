# Results

One folder per session and machine: `YYYY-MM[-DD]-<gpu>-<label>/` (`scripts/bench.sh` creates
`YYYY-MM-DD-<gpu>-<label>/` and fills it). Each folder should contain:
- `sysinfo.txt` — output of `scripts/sysinfo.sh`
- raw tool output (`llama-bench` tables, `bench_server.py` lines/JSON, perf logs)
- a short `NOTES.md` if anything needs explaining

## 2026-12-a770-session1
A770 16 GB, i915, Mesa 26.3.1, kernel 7.3.6, i9-13900K, 64 GB DDR5. llama.cpp b13132 (Qwen4 sweeps)
and b13171 (Inkling, SYCL comparison). Written up in `docs/findings/`.
- `qwen4-context-sweep-no-mtp.txt` — note: MTP was accidentally off in this run (relative comparison only)
- `qwen4-context-sweep-mtp.txt`
- `inkling-server-configs.txt` — empty answers here are reasoning hitting max_tokens=500, not failures
- `vulkan-vs-sycl-llama-bench.txt` — lines without a backend label are SYCL crashes
- `inkling-iq3xxs-vk-perf-logger.txt` — `GGML_VK_PERF_LOGGER` output

## 2026-12-12-a770-baseline-b13171
Same machine as session 1. Official prebuilt vs our fork build, both b13171 (`88405c1af`), on
Inkling IQ3_XXS (all-GPU) and Qwen4 Q4_K_XL (`-ncmoe 20`). See `NOTES.md` there and finding 07.
- `<build>-<model>-p<pass>.llama-bench.txt` — llama-bench pp512/tg128, `-r 2`
- `<build>-inkling-iq3xxs-server.server.{txt,jsonl}` — one short `bench_server.py` run per build
- `fork-test-backend-ops-summary.txt` — `test-backend-ops -b Vulkan0` summary (26350/26350 passed)

## 2026-12-12-a770-xmx-b13171
After the BIOS update. Fork (branch `xmx-investigation`, b13171) vs prebuilt recheck, coopmat on/off
A-B-B-A on Inkling and Qwen4, perf-logger profiles, Mesa shader assembly stats. See `NOTES.md` there
and finding 08.

## 2026-12-12-a770-phase1
Same session and build as above. Depth sweep (0-64K), `-ub` sweep, depth profiles, and the first
kernel-level benchmark (`scripts/kernel_bench.sh`) with coopmat on/off. See `NOTES.md` there and finding 09.
