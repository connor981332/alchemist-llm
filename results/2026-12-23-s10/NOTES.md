# Session 10: recover, validate, accelerate

December 23, 2026. Conclusions in [finding 32](../../docs/findings/32-pinned-offload.md). Production (b13312) was not changed.
`sysinfo.txt` names the installed production build. The measurements use the builds below.

- Upstream b13681 (newest on the day). No newer Mesa, loader, shaderc or kernel package was listed.
- Fork `alchemist` = `3ab5a2feb` on b13681, local. Backup `alchemist-b13465-backup` = `d6d660faf`. Suite: `suite-promoted.gz`, 28636/28636.
- Research branch `moonshot-s10` = `365dffd91`, suite `suite-research.gz`, 28636/28636. `patches/moonshot-s10-on-b13681.patch.gz` holds all
  35 commits after b13681 (`git am`). `patches/wide-256x2.patch` applies on top.

Build: `cmake -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DLLAMA_BUILD_MTMD=OFF -DLLAMA_BUILD_UI=OFF`.

| Switch | |
|---|---|
| `GGML_MOONSHOT_PLAN=1,2,3,4` | session 9 planner. 3 batches the boundary reads, 4 queues them behind the GPU split |
| `GGML_MOONSHOT_PROF=1` | time per scheduler phase, printed at exit |
| `LLAMA_UBATCH_MAX`, `LLAMA_ADMIT=1,2` | adaptive ubatch; 1 = exact admission, 2 = also reserve the largest ubatch |
| `GGML_VK_ALLOC_LOG=1` | every Vulkan buffer allocation |
| `GGML_VK_MOE_FUSE` | mask: 1 gate+up, 2 down+sum |

| Files | |
|---|---|
| `srv.py` | server A/B harness. `raw/qwen-rebase`, `plan-*`, `moecache0`, `cache-*`, `pp-*`, `thresh`, `admit*`, `wide`, `full262k`, `alloc262k` |
| `shape.py` | replay of the recorded coding-turn sizes. `raw/shape*` |
| `parity10.py` | planner parity, with `../2026-12-18-s9/tensor-trace.c` preloaded. `raw/parity-tensors.txt` |
| `route.py` | cache simulation on an expert routing trace. `raw/route.txt` |
| `tools/upload-bw.cpp` | upload bandwidth. `raw/upload-bw.txt` |
| `server-logs.tar.gz` | server logs. The debug logs keep only the memory lines |

The corpus was the first 1.58 MB of concatenated llama.cpp sources and is not committed. Any large source file works, with other hashes.
`raw/admit-c*` and `raw/admit2-c*` ran before the probes scaled Qwen4's sparse-attention pools: use only their estimate arm (`est`).
`raw/admit3-c*` used the binary search that `admit4` replaced. `raw/t0` and `raw/shape-smoke` are smoke tests.
The helper was running. No machine checks, and both model services were inactive before and after.
