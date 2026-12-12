# XMX / cooperative matrix investigation, b13171

Written up in [finding 08](../../docs/findings/08-xmx-coopmat-usage.md). Same machine as the earlier
sessions, after the BIOS update (ASUS 3301, PL1 = PL2 = 253 W). Fork: branch `xmx-investigation` at
`88405c1af` (b13171), clean full-parallel build, `test-backend-ops -b Vulkan0` 26350/26350
(`fork-test-backend-ops-summary.txt`). No machine-check errors during the session. No other GPU users
(the ollama service was running with no model loaded).

Models: Inkling 2 Mini UD-IQ3_XXS (`-ngl 99 -fa 1`, all on GPU) and Qwen4-35B-A3B UD-Q4_K_XL
(`-ngl 99 -ncmoe 20 -fa 1`). f16 KV cache (llama-bench default), `-t 8`.

## Files
- `parity-<prebuilt|fork>-<model>-p<1|2>.llama-bench.txt`: prebuilt vs fork, pp512/tg128, `-r 2`, run
  order prebuilt-fork-fork-prebuilt.
- `cm-<on|off>-<model>-p<1|2>.llama-bench.txt`: coopmat on vs `GGML_VK_DISABLE_COOPMAT=1` (recorded in each
  file's `# env:` line), pp512/pp2048/tg128 (`-- -p 2048`), Inkling `-r 3`, Qwen4 `-r 5`, order on-off-off-on.
- `perf-cm-<on|off>-<model>-pp512.txt`: `GGML_VK_PERF_LOGGER=1 llama-bench -p 512 -n 0 -r 1` (two timing
  blocks per pass for Inkling: warmup and run; Qwen4's graph has 61 splits per batch). Summarize with
  `scripts/vk_profile_classes.py FILE [--blocks 61]`.
- `perf-cm-<on|off>-inkling-tg16.txt`, `...-tg16-rep2.txt`: decode profiles (`-p 0 -n 16`), the second pair
  run in reverse order (off, then on). Summarize with `scripts/vk_profile_summary.py`.
- `intel-shader-dpas-spills-inkling-pp512.txt`: per-shader `dpas` count and spills from Mesa's
  `INTEL_DEBUG=cs` output (shader cache disabled) during an Inkling pp512 run.
