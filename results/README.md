# Results

One folder per session and machine: `YYYY-MM-<gpu>-<label>/`. Each folder should contain:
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
