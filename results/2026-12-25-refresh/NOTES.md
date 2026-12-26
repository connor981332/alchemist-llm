# Pre-Session 11 refresh

A770, December 25 local time. Both model services inactive, GPU helper active. No matching graphics or kernel updates
in checkupdates. The installed baseline in sysinfo.txt is fork e22e09ea4 on b13312. The fork remote already
pointed to 3ab5a2feb when checked. Saved that revision as alchemist-b13681-backup and rebased 31 commits onto
b13719 as 71fe491ed. Only the opt-in INT8 patch changed in git range-diff. Preserved Xe2 tile selection and Xe1's
opt-in SIMD8 path and K-tile exclusions. Tested default settings on Xe1 only.

Upstream ggml-vulkan changes since b13681

- 0e0a8c2e4 Intel Xe2 INT8 cooperative matrix support
- 2227b5a97 AMD proprietary driver flash attention flip and register choices
- 6530e17ae Qualcomm large-head scalar attention cap
- 2dea8bdc5 DGX and RTX Spark device-local memory
- db5c03862 BF16 cast in cooperative flash attention

Build from the llama.cpp root and run with model servers stopped. Save the old installation path before changing it.

```bash
cmake -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DLLAMA_BUILD_MTMD=OFF -DLLAMA_BUILD_UI=OFF
cmake --build build -j16 --target test-backend-ops llama-bench llama-server
build/bin/test-backend-ops -b Vulkan0
bash ../alchemist-llm/results/2026-12-25-refresh/bench.sh "$PWD/build/bin"
```

See [finding 33](../../docs/findings/33-refresh.md) for interpretation.

- `suite.gz` contains the full Vulkan0 log, 28,911/28,911 passed.
- `int8.diff.gz` contains the resolved second patch (bf7f5302c) relative to the first rebased commit.
- `bench.txt` contains the output of `bench.sh`. Old is e22e09ea4 and new is 71fe491ed.
Both model services remained inactive after testing. The kernel journal showed zero machine checks.
