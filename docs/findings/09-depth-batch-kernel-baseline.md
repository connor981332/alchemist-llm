# 09 — At agent-sized contexts, attention dominates prompt processing

Phase 1 of the roadmap: the measurements needed before choosing which kernel to work on. Fork build
b13171 (`88405c1af`), coopmat on (the default), q8_0 KV cache as in the services, `-t 8`. Raw output:
[`results/2026-12-12-a770-phase1/`](../../results/2026-12-12-a770-phase1/).

## Short answer
- **Prompt speed halves by 32K tokens of context and falls to a third by 64K**, on both models.
- **At 32K, flash attention is 57% (Inkling) to 71% (Qwen4) of the GPU time** of a prompt batch, running
  at 1.0-1.6 TFLOPS on the scalar path. It is the biggest single target, ahead of the matmuls.
- **A bigger batch (`-ub 2048`) is a large, free prompt-speed gain for Qwen4** (+32% over the service's
  1024 at pp4096; +105% over 512), because fewer batches mean fewer copies of the CPU-resident experts
  over PCIe. Inkling: +8% over 1024. `-ub 4096` does not fit in VRAM in these configurations.
- New kernel-level benchmark on the models' exact ops (`scripts/kernel_bench.sh`).

## Depth (`depth-*.llama-bench.txt`, `-r 2`)
`llama-bench -p 512 -n 128 -d 0,16384,32768,65536`; tok/s.

| Context depth | Inkling pp512 | Inkling tg128 | Qwen4 pp512 | Qwen4 tg128 |
|---|---|---|---|---|
| 0 | 317.4 | 16.22 | 284.2 (±32) | 24.14 |
| 16K | 197.4 | 15.15 | 186.3 | 21.52 |
| 32K | 144.2 | 14.39 | 148.9 | 21.80 |
| 64K | 95.5 | 13.11 | 110.4 | 21.68 |

Decode loses less: -19% (Inkling) and -10% (Qwen4) at 64K.

## Where the time goes at depth (`perf-<model>-pp512-d<0|32768>.txt`)
`GGML_VK_PERF_LOGGER=1`, one 512-token batch, `scripts/vk_profile_classes.py` (`--blocks 61` for Qwen4).

| | Inkling d0 | Inkling d32K | Qwen4 d0 | Qwen4 d32K |
|---|---|---|---|---|
| GPU time per batch | 1.61 s | 3.51 s | 0.76 s | 2.52 s |
| Wall time per batch (512 / pp tok/s) | 1.63 s | 3.58 s | 1.63 s | 3.41 s |
| Flash attention share (TFLOPS) | 4.3% (2.2) | **57.4% (1.0)** | 3.5% (1.6) | **70.8% (1.6)** |
| Matmul share | 73% | 32% | 72% | 20% |

- Inkling's 8 full-context attention layers alone take 1.78 s per batch at 32K; its other 40 attention
  layers use a short window. Its looped layers keep one KV entry per loop pass, so at depth 0 attention
  already sees 3x the tokens (k length 1536 for a 512-token batch).
- Qwen4's wall time exceeds its GPU time by ~0.9 s per batch at both depths: the PCIe expert copies
  (finding 08).
- Back of the envelope, not measured: flash attention 5x faster (5-8 TFLOPS, still a small fraction of the
  XMX peak) would take a 32K batch from 3.5 s to ~1.9 s on Inkling (~+80% pp) and from 3.4 s to ~2.0 s on
  Qwen4 (~+70%).

Parser note: the perf logger prints large values in scientific notation (`1.78e+06 us`), which
`vk_profile_summary.py` and `vk_profile_classes.py` silently skipped. Fixed in this session; only the
Inkling 32K profile was affected (finding 04's and 08's numbers stand).

## Batch size (`ub-sweep-*.llama-bench.txt`)
`-b 4096 -ub 512,1024,2048,4096`, pp4096 (Inkling `-r 2`, Qwen4 `-r 3`); tok/s.

| `-ub` | Inkling pp4096 | Qwen4 pp4096 (`-ncmoe 20`) |
|---|---|---|
| 512 | 285.8 | 278.8 |
| 1024 (both services today) | 328.1 | 432.3 |
| 2048 | **354.6** | **571.4** |
| 4096 | out of VRAM (8.2 GB compute buffer) | out of VRAM (5.0 GB compute buffer) |

tg128 is unchanged by `-ub`. **Caveat:** llama-bench pins `-ncmoe 20`, while the Qwen4 service uses
`--fit` at 256K context; the larger compute buffer of `-ub 2048` may push more experts to the CPU and cost
decode speed. Needs a server-level test with the real settings before changing the services.

## Kernel-level benchmark (`kernel-cm-<on|off>-<model>.kernel.txt`)
`scripts/kernel_bench.sh` exports every op of a model's prompt (512 tokens) and decode graphs
(`test-export-graph-ops`, `-c 4096`) and times them with `test-backend-ops perf --test-file`;
`scripts/kernel_bench_summary.py` reports TFLOPS and compares runs. Selected prompt-shape ops:

| Op | coopmat on | off | on vs off |
|---|---|---|---|
| Inkling MUL_MAT_ID iq3_xxs (128 experts, 8 used) | 8.4 TFLOPS | 3.9 | 2.17x |
| Inkling MUL_MAT_ID iq2_s | 5.6 | 3.0 | 1.88x |
| Inkling MUL_MAT_ID nvfp4 | 7.9 | 4.8 | 1.65x |
| Inkling MUL_MAT_ID iq4_nl (int8 path) | 12.1 | 12.1 | 1.00x |
| Qwen4 MUL_MAT_ID q4_K / q5_K / q6_K (int8 path) | 7.1-12.7 | same | 1.00x |
| Qwen4 MUL_MAT q8_0 dense (int8 path) | 9.8-11.2 | same | 1.01x |
| Qwen4 MUL_MAT bf16 8192x512x2048 | **13.2** | 6.1 | 2.18x |
| Flash attention, 512 queries, 4K KV | 1.1-1.2 | 1.2 | 0.92-1.04x |

- The best case anywhere is 13 TFLOPS (BF16 through coopmat), ~10% of the XMX peak.
- **Isolated kernels run ~1.7-2.2x faster than the same ops inside the model** (iq3_xxs: 5.2 ms vs 11.4 ms
  in the finding 08 profile; iq4_nl: 1.8 vs 3.0 ms). test-backend-ops routes tokens to experts uniformly at
  random; real routing is skewed. Likely cause, not verified. Use the kernel benchmark for relative
  comparisons and confirm with llama-bench.
- The exported prompt graph computes the 201K-vocab output head for all 512 tokens; real prompt
  processing computes it for the last token only. Ignore that row.
- **The coopmat decode regression (finding 08) does not reproduce in isolated kernels** (decode ops sum to
  1,159 vs 1,154 us). It depends on the surrounding graph, not on one kernel; phase 2 needs in-model runs.

## Conclusions
1. **Phase 3 starts with XMX flash attention**, not matmuls: at 32K it is 57-71% of prompt GPU time at
   1.0-1.6 TFLOPS, and long contexts are the normal case for agents.
2. **Qwen4 `-ub 2048`** is worth testing in the real server config now; potentially +30% prompt speed with no
   code. Inkling gains less (+8%).
3. The kernel benchmark is fast and correct for relative comparisons; its MUL_MAT_ID absolute numbers are
   optimistic.

## Caveats
One machine; services' real settings (256K/192K contexts, `--fit`, MTP, Inkling's IQ4_XS with partial
offload) differ from these llama-bench configurations. No machine-check errors during the session.
