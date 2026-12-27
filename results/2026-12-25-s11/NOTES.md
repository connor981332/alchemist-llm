# Session 11: split experts, CPU and GPU at the same time

December 25, 2026. Conclusions in [finding 34](../../docs/findings/34-split-experts.md). Production (b13312) was not changed.
`sysinfo.txt` names the installed production build. The measurements use the research build below.

- Upstream b13719 (newest on the day, the fork is on it). No newer Mesa, loader, shaderc or kernel package was listed.
- Research branch `moonshot-s11` = `bc1a55382`, published in the fork on December 26, on fork `alchemist` `71fe491ed`. `patches/moonshot-s11-on-71fe491ed.patch.gz`:
  the four Session 10 commits and three new ones (`git am`). `patches/admit-reserve-every-step-rejected.patch` did not help and is not in the branch.
- `suite.gz`: 28911/28911 on the final backend code. The last commit only changes `src/llama-hot.cpp`.

Build: `cmake -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DLLAMA_BUILD_MTMD=OFF -DLLAMA_BUILD_UI=OFF`.

Split configuration: `-lm none -ngl 99 --fit off -ncmoe 40 -c 262144 -b 8192 -ub 1024`, MTP3, `GGML_OP_OFFLOAD_MIN_BATCH=288
LLAMA_UBATCH_MAX=4096 LLAMA_ADMIT=2 LLAMA_HOT=train.counts LLAMA_HOT_MIB=1150 LLAMA_HOT_BALANCE=4096`.
Control: the Session 10 one, `--fit on --fit-target 5376` and `GGML_MOONSHOT_PLAN=4`.

| Switch | |
|---|---|
| `LLAMA_HOT=FILE` or `-` | use counts per layer and expert (`train.counts`); `-` places without a profile |
| `LLAMA_HOT_MIB` | VRAM for resident experts. `--fit` does not know about it |
| `LLAMA_HOT_BALANCE=N` | split batches above `LLAMA_HOT_MAX_TOKENS` (287) up to N tokens |
| `LLAMA_HOT_USE_NS`, `LLAMA_HOT_UPLOAD_MBPS` | the costs the balance uses, 14000 ns and 18800 MB/s |
| `LLAMA_HOT_THREADS`, `LLAMA_HOT_PIN`, `LLAMA_HOT_LAYERS=a-b` | host threads (8), pinning (not measured), layers to split |
| `LLAMA_HOT_DUMP=FILE`, `LLAMA_HOT_TRACE_IDS=FILE` | write the counts; write the selected experts |
| `GGML_VK_HOT_SERIAL=1` | overlap off: the GPU waits for the host before its own experts |
| `GGML_VK_HOT_TRACE=1` | GPU and host time per call |

| Files | |
|---|---|
| `coding.py`, `prompts.json` | decode on model-written code. `raw/serial-ab`, `mtp-ab` (32K context), `real-mtp0`, `real-mtp3` (262K) |
| `cold.py` | cold prompts. `raw/cold-a` (no balance, several thresholds), `cold-b`, `cold-c` (both orders) |
| `../2026-12-23-s10/shape.py` | replay. `raw/shape` (48 requests, no balance), `shape2` (28, balance from live timings), `shape3` (final) |
| `tasks.py` | 12 tasks with hidden tests in a sandbox. `raw/tasks` |
| `validate.sh` | `scripts/bench_server.py` with a needle. `raw/validate-*` |
| `tpar.cpp`, `kl.cpp`, `par.py` | parity per layer, whole-model KL, token divergence. `raw/kl-*`, `parity`, `determinism` |
| `policy.py` | placement policies on recorded routes. `raw/policy.txt` |
| `ev.cpp`, `ev.comp` | event handshake benchmark |
| `suite.sh` | the Vulkan suite in parallel parts |

Only a summary was kept of the overlap trace (`raw/overlap-trace.txt`). `raw/parity-tensors.txt` is from the final build. The corpus is the one of Session 10,
not committed. `raw/validate-190k-admit-fix.txt` is the rejected patch.
The helper was running. No machine checks. Both model services were inactive before and after.
