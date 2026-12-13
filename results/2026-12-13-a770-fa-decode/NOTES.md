# Flash-attention decode on Alchemist (2026-12-13, second part)
Fork `alchemist` on b13235. Base for all A/B: `e7cbc3c0c` (deployed at the start); change: `2682115d0`.
Inkling = `Inkling-2-Mini-UD-IQ3_XXS.gguf -ngl 99 -fa 1`, Qwen4 = `Qwen4-35B-A3B-UD-Q4_K_XL -ngl 99 -ncmoe 20 -fa 1`,
both `-ctk q8_0 -ctv q8_0`. Services stopped during benchmarks. Conclusions in finding 16.

## Files
- `fa-inkling-c{512,4096,16384,65536}.{ops,kernel}.txt`: `kernel_bench.sh -o FLASH_ATTN_EXT` (exported graphs use
  f16 K/V; decode and prompt shapes, sliding window 1,536 and global).
- `fa-decode-sweep.ops.txt` / `fa-decode-sweep-base.kernel.txt`: hand-written decode shapes, f16 and q8_0, before.
- `fa-decode-q8.ops.txt`: the q8_0 decode shapes for Inkling (256-64K cells) and Qwen4 (256-64K) used for all sweeps.
- `sweep-bc-rowsplit-sg-inkling.txt`: Inkling 256/4K/64K µs and ISA for block_cols x row_split x required subgroup
  size (temporary knobs). `sweep-rowsplit-splitk-both.txt`: row_split x split count, Inkling (5 lengths) then Qwen4
  (4). **row_split 8 for Inkling (above its 4-row tile) is wrong, not fast.** Other sweeps (D_split, workgroup size)
  are in finding 16 only, because their fast configs failed the CPU comparison.
- `fadec-{base,new}-{inkling,qwen4}[-d16k]-p{1,2}.llama-bench.txt`: A-B-B-A (base, new, new, base) on one binary,
  `GGML_VK_AB_BASE=1` for base (switch removed before the commit). `abba-fadec-summary.txt`: means.
- `test-backend-ops-fa.txt`: full suite on the commit (26389/26389); FLASH_ATTN_EXT alone 6100/6100.
- `perf-inkling-d32k-summary.txt`: `GGML_VK_PERF_LOGGER` profile of Inkling decode at 32K depth after the change.
- `deploy-check.txt`: both services on `fork-2682115d0` (started, answered, stopped again).
- `fork-patches/0001-*.patch`: the fork commit (email scrubbed).

## Not kept (numbers in finding 16)
- MoE: NVFP4 table-free E2M1 + 32-bit scale load, IQ3_XXS 16-bit index loads: tests pass, Inkling tg128 34.30 vs
  34.29 (quick A-B-B-A with plain llama-bench, r=3; base binary copied before the build).
- xe decode kernel on discrete Xe1 with q8_0 (gates lifted by a temporary knob): correct, slower at long context.
- Qwen4 q6_K output projection: MMVQ vs dequant and workgroup size: current choice is best.
