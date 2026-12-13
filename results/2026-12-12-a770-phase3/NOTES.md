# Phase 3: xe flash attention with a q8_0 cache, int8 XMX matmuls, fork vs prebuilt at service level

Written up in [finding 11](../../docs/findings/11-xe-flash-attention-q8-and-int8-xmx.md). Fork branch `alchemist`
(connor981332/llama.cpp) on b13171; its commits are in `fork-patches/` (author emails replaced). No other GPU
users during runs; no machine-check errors.

Note: llama-bench and bench.sh record the git HEAD of the fork checkout, not the commit the binary was built
from. The `d32k-*` files say `f469268b6`, but the binary was built from `89e49ca6d` (xe FA). The `srv-*` files
say `87b9ebdfc`, which is what was built.

- `xefa-q8-test-backend-ops-fa.txt`: `test-backend-ops -b Vulkan0 -o FLASH_ATTN_EXT` at `89e49ca6d` (6095/6095).
- `alchemist-test-backend-ops-summary.txt`: full `test-backend-ops -b Vulkan0` at `87b9ebdfc` (26354/26354).
- `xefa-q8-perplexity.txt`: llama-perplexity, Inkling IQ3_XXS, q8_0 KV, `-c 8192`, xe vs `GGML_VK_DISABLE_XE_FA=1`.
- `xefa-q8-op-profile.txt`: `GGML_VK_PERF_LOGGER=1` FLASH_ATTN_EXT times, Inkling pp512 at 4K depth, xe vs scalar.
- `d32k-<model>-<scalar|xe>-p<pass>.llama-bench.txt`: `-p 512 -n 128 -d 32768 -r 2 -fa 1 -ctk q8_0 -ctv q8_0`,
  same binary, scalar arm with `GGML_VK_DISABLE_XE_FA=1`, order scalar xe xe scalar.
- `int8-cm-test-backend-ops.txt`: `GGML_VK_ALCHEMIST_INT8_CM=1 test-backend-ops -o MUL_MAT` and `MUL_MAT_ID`.
- `int8-cm-kernel-sweep.txt`: `test-backend-ops perf` m=4096 n=512 k=14336 for DP4A vs int8 coopmat tiles
  (tile sizes chosen with a temporary switch, since removed), plus `GGML_VK_PIPELINE_STATS` spill counts.
- `srv-<model>-<prebuilt|fork>-p<pass>.*`: `scripts/bench.sh --server` with each service's exact arguments
  (Inkling `-ub 2048`, Qwen4 `-ub 1024`; see each `.server.txt` `# command:` line), prebuilt b13171 vs fork
  `87b9ebdfc`, order prebuilt fork fork prebuilt. `.server.log` is llama-server's log (MTP acceptance is there).
- `vram-headroom.txt`: VRAM in use (DRM fdinfo `drm-resident-local0`) with each service config loaded on the
  fork, and the peak during a near-full-context Inkling prompt.
