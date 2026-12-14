# Long-context decode attention and the dynamic-tap short conv (2026-12-13, third part)
Fork `alchemist` rebased onto b13253 (`d5cb30fd3` = finding 16's head on b13253). Commits: `0b8b9e736` (3-row FA decode
tile + perf/eval tests), `8ba597086` (dynamic-tap short conv fusion). Inkling = `Inkling-2-Mini-UD-IQ3_XXS.gguf -ngl 99 -fa 1`,
Qwen4 = `Qwen4-35B-A3B-UD-Q4_K_XL -ngl 99 -ncmoe 20 -fa 1`, both `-ctk q8_0 -ctv q8_0`. Services stopped during all runs.
Conclusions in finding 18; the ceiling table that uses these builds is in finding 17 (`../2026-12-13-a770-ceiling/`).

## Files
- `fa-decode-q8.ops.txt`: finding 16's hand-written q8_0 decode shapes plus 32K cells (no bias, KV-cache layout).
- `sweep-stage-rs.txt`: shared-memory staging and row_split knobs (temporary); per arm one line of the bias perf cases
  (contiguous K/V, 1.5K/4K/16K/32K/64K) and one of the hand-written shapes (Inkling 256-64K, Qwen4 256-64K).
- `ablation-base.txt`: timing with parts of the loop skipped (flag bits 4096 = V, 8192 = K, 16384 = mask/bias; sums
  combine). Results are wrong by design; timing only.
- `sweep-br3.txt`, `sweep-br3-cachelayout.txt`, `sweep-headorder.txt`: the 3-row tile (`GGML_VK_FA_BR=3`) on the
  contiguous and cache-layout bias cases; the head-neighbour workgroup remap (bit 32768). Not kept: staging, row_split
  changes, the remap.
- `kernel-ab-3row.txt`: the change vs base (`GGML_VK_AB_BASE=1`), FA tests in both arms, kernel A-B-B-A on the
  cache-layout bias cases (1.5K, 4K, 8K, 12K, 16K, 32K, 64K) and the hand-written shapes.
- `fa3-{base,new}-{ink,qwen4}[-d16k|-d32k]-p{1,2}.llama-bench.txt`: model A-B-B-A for the FA change (base, new, new, base).
- `perf-sc-{base,new}-inkling-tg4.txt`: perf-logger decode profiles with and without the short-conv fusion.
- `sc-{base,new}-{ink,qwen4}[-d16k]-p{1,2}.llama-bench.txt`: model A-B-B-A for the short-conv fusion
  (`GGML_VK_AB_BASE_SC=1` = base).
- `test-backend-ops-full.txt`: full suite on the final build (both changes).
- `fork-patches/`: the two fork commits (email scrubbed).

## Deploy
`scripts/install-fork.sh` -> `fork-8ba597086` (`current`). Both services started and passed `bench_server.py --needle`
(40K characters of `ggml-vulkan.cpp`, ~11-14K tokens): Qwen4 found it; Inkling found it with `--max-tokens 1500`
(with 128 it spent them all reasoning: Inkling reasons despite `reasoning_effort: none`, identical greedy text on the
previous install `fork-2682115d0`, so not from this session). Services left stopped, as found. Machine checks: 0.
