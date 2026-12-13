# Phase 4 start: add+RMS-norm fusion on Intel, decode profile

Written up in [finding 12](../../docs/findings/12-decode-add-rms-fusion-and-dispatch-cost.md). Fork branch
`alchemist` (connor981332/llama.cpp) on b13171. No other GPU users; no machine-check errors.

- `0001-vulkan-enable-the-add-rms_norm-partials-fusion-on-In.patch`: the fork commit `bf8edb448` (author email
  replaced).
- `addrms-varying-sg-test-backend-ops.txt`: failures with the fusion switched on for Intel as is (temporary
  switch `GGML_VK_DBG_ADD_RMS_INTEL=1`), i.e. the driver picks the subgroup size.
- `addrms-final-test-backend-ops.txt`: full `test-backend-ops -b Vulkan0` at `bf8edb448` (26354/26354).
- `addrms-<model>-<base|fused>-p<pass>.llama-bench.txt`: tg128 (`-p 0 -n 128 -r 3`, plus llama-bench's
  default pp512), q8_0 KV, order base fused fused base, one binary built from `87b9ebdfc` plus the temporary
  switches `GGML_VK_DBG_ADD_RMS_INTEL=1 GGML_VK_DBG_ADD_RMS_FULLSG=1` for "fused" (see each file's `# env:` line).
  The recorded commit is the checkout's HEAD (`87b9ebdfc`); the switches were uncommitted.
- `perf-addrms-inkling-tg16.txt`: `GGML_VK_PERF_LOGGER=1 llama-bench -p 0 -n 16 -r 1` at `bf8edb448`.
  Summarize with `scripts/vk_profile_summary.py`.
