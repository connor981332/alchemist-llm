# 32. Pin the host experts and send smaller prompts to the GPU

[Reproduction and raw data](../../results/2026-12-23-s10/NOTES.md). **Research configuration, not deployed.**
Pinned host weights, an offload threshold of 288 tokens and batched CPU expert transfers together cut a replay of coding-turn
shapes from 171.1 to 156.5 s (**-8.6%**) and a cold 262,000-token prompt from 934 to 659 s (**-29%**, control run once). The fork is
rebased on b13681 with the Inkling regression fixed.

Qwen4-35B-A3B, A770, i9-13900K, helper running, q8_0 KV. Control: fit target 5376, `LLAMA_UBATCH_MAX=4096`, `-b 8192 -ub 1024`,
`GGML_OP_OFFLOAD_MIN_BATCH=1024`, MTP3, 262144 context, on the same b13681 build.

## Coding turns

48 requests with the prompt sizes, generated sizes and context growth recorded in session 6, two orders. **The recorded prompts no
longer exist**, so the text is llama.cpp source forced with a grammar. All outputs matched. This measures turnaround for equal work,
not task success, and 46% of the drafts were accepted, so decode is not representative of model-written text.

| Configuration | Prompt s | Decode s | Sum s | vs control |
|---|---:|---:|---:|---:|
| Control (first series) | 81.7 | 90.9 | 172.5 | |
| Pinned (`-lm none`) | 78.9 | 91.1 | 170.0 | -1.4% |
| Pinned, batched transfers | 80.2 | 88.2 | 168.4 | -2.4% |
| Control (second series) | 80.6 | 90.6 | 171.1 | |
| Pinned, threshold 288 | 69.4 | 91.4 | 160.7 | -6.1% |
| **Pinned, threshold 288, batched transfers** | 68.7 | 87.8 | **156.5** | **-8.6%** |

The two orders of an arm differ by at most 1.8%. Requests of 256-1023 new tokens were 75% of the control's prompt time. They are
below the old threshold, so their experts ran on the CPU and pinning alone could not help them.

## Why pinning moves the threshold

Host experts are mmap'd by default. `-lm none` loads them into pinned memory, and the GPU copies them itself.

| Upload into VRAM | GB/s |
|---|---:|
| CPU writes through the BAR, 1-12 threads | ~10.5 |
| GPU copy from pinned memory | 18.8 |

Seconds for a cold prompt, mean of two orders:

| Tokens | mmap, CPU experts | mmap, GPU | pinned, CPU | pinned, GPU |
|---:|---:|---:|---:|---:|
| 128 | 0.68 | 1.66 | 0.76 | 0.78 |
| 256 | 1.08 | 2.38 | 1.10 | 1.14 |
| 384 | 1.48 | 2.72 | 1.50 | **1.36** |
| 512 | 1.79 | 2.86 | 1.82 | **1.49** |
| 768 | 2.52 | 3.17 | 2.43 | **1.76** |
| 1000 | 3.09 | 3.41 | 3.10 | **2.03** |

The crossover falls from above 1000 tokens to about 256-384. A threshold of 288 with mmap'd weights would be a loss.
At 8K depth with `-ncmoe 24`, pinning alone gave 519.8 → 659.5 tok/s at ubatch 2048 (+26.9%) and 661.5 → 758.9 at 4096 (+14.7%),
with the GPU 94-95% busy instead of 76-84%. Text hashes matched.

The cost: host experts occupy RAM that the kernel cannot drop. This machine has 64 GB.

**Threaded BAR uploads are a dead end.** A first test showed 25-33 GB/s, above what the link can carry. A new buffer was not
in VRAM until its first GPU use, so the test wrote to system RAM.

## Session 9's planner: keep the batching, drop the preplanning

Serial decode, ms/token, mean of depths 512 and 8192 in both depth orders:

| Placement | Generic | 1: preplanned | 3: batched reads | 4: reads queued behind the GPU split |
|---|---:|---:|---:|---:|
| `-ncmoe 26` | 35.14 | 35.01 | 33.33 | **33.24** (-5.4%) |
| `-ncmoe 34` | 39.10 | 38.87 | **36.73** | 36.75 (-6.0%) |

Preplanning alone is within noise. Batching is a real gain. The new mode 4 needs one submission per boundary instead of two and is no
faster than mode 3. With MTP3 the gain is about 3%. Generic, mode 3 and mode 4 gave the same tokens, top-1000 probabilities,
boundary activations and expert outputs, serial and with MTP3 including rejected drafts, at `-ncmoe 26`. Route ids were not hashed
for multi-row MTP batches (not contiguous). Complete logits were not compared.

Where a serial token goes at `-ncmoe 20` (generic → mode 4, ms): waiting for the GPU at boundaries 10.4 → 11.1, reads 2.73 → 0.05,
CPU experts 6.3 → 6.0, uploads 0.35, recording 0.7. The GPU-only layers after the last boundary take most of the remaining ~11.
The GPU is busy 57-69% of a serial token: the CPU and GPU take turns.

## What did not work

- **Upstream's MoE expert cache.** On Vulkan each lookup goes through the host. At matched VRAM, serial 35.5-45.2 ms/token against 32.1
  for static placement, MTP3 22.1-22.5 against 18.3-18.6. Routing is skewed (a global LRU holding half the experts would hit 95% in a trace of
  827 steps), so the idea is sound and the per-layer round trip is the cost.
- **256x2 dense specialization**, alone: -0.53 and -0.27 ms/token at 512 and 8192 (0.8-1.6%), and it changes the output text. Not adopted.
- **A second hardware queue** for copies: the driver exposes one queue, and `ANV_QUEUE_OVERRIDE` did not add any.
- `llama-bench` at ubatch 4096 with the perf logger lost the device after ENOMEM. The cause is not known.

## The upstream regression

b13679 lost 34% of Inkling's decode for four separate reasons, fixed in the port:

1. Upstream builds the depth mix with `OUT_PROD`, so our pattern no longer matched.
2. The loop controllers' inputs became strided views, and the matcher required contiguous ones.
3. The generic overlap check now includes graph leaves, which rejected the short convolution.
4. Upstream's fused `MOE_DOWN_SUM` is slower than our kernels for NVFP4 on Alchemist. It is off for that type.

| tg128, forward/reversed | b13465 | b13681 port |
|---|---:|---:|
| Inkling decode, tok/s | 40.15 / 40.22 | **41.50 / 41.48** (+3.2%) |
| Inkling prompt 512, tok/s | 471.6 / 471.1 | 466.7 / 466.6 (-1.0%) |
| Qwen4 serial (server, `-ncmoe 20`), ms/token | 33.76 / 33.39 | **31.89 / 31.69** (-5.3%) |

Command-buffer replay gives Qwen4 its whole gain (33.83 ms/token without it) and Inkling about 0.6%. Fusion still matters: replay
removes recording cost, not the wait between dispatches. The full Vulkan suite passed 28636/28636 on the promoted commit and on the
research branch.

## Memory admission: a prototype, not yet a guarantee

`LLAMA_ADMIT=2` asks the allocator for the exact compute-buffer size of each larger ubatch at increasing KV fill, uses a ubatch only
where it fits the reserved buffer, and reserves the largest one up front so that `--fit` counts it. The probes take under 0.5 s.
It replaces the rows x cells estimate. Fit target 5376, MTP3, MiB:

| Context / prompt | Arm | Fit predicts | Observed peak | Miss | Compute buffer growth |
|---|---|---:|---:|---:|---:|
| 64K / 12K | estimate | 9262 | 10419 | 1157 | 455 |
| 64K / 12K | admission | 9195 | 9806 | 611 | 0 |
| 256K / 12K | estimate | 9165 | 10201 | 1036 | 356 |
| 256K / 12K | admission | 9267 | 10067 | 800 | 0 |
| 256K / 262,000 | estimate | 9165 | 11397 | 2232 | 693 |
| 256K / 262,000 | admission | 9267 | 11665 | **2398** | 7 |

**The scheduler's buffers are now predictable; the backend's are not.** An allocation log shows a Vulkan scratch buffer that the
allocator never sees, growing about 4 KB per occupied cell to 930 MiB. It is probably flash attention's decoded copy of the
q8_0 K/V (not traced to the op). The MTP context's KV (640 MiB at 256K), its 256 MiB row buffer and smaller scratch are the other large items;
how much of them fit already counts is not known. Both placements stayed inside the 12192 MiB budget of finding 29.

Better admission did **not** put more layers on the GPU. The reserved buffer took the room: at a fit target of 4800 still 38 layers
overflowed and the replay did not get faster (169.3 against 168.4 s). Keep 5376 until the scratch is counted.

Two traps: Qwen4 sizes its sparse-attention pools from the whole cache, so a probe that only changes the KV cells always passes;
and the sizes are not monotonic in the cells, so a binary search can approve a range with a hole.

## Full context

Cold prompts, 262144 configured, one order, outputs matched:

| Prompt | Control | New | |
|---:|---:|---:|---|
| 32,768 | 71.7 s | 59.4 s (repeat 60.1) | -17% |
| 262,000 | 934.4 s | 659.2 s (repeat 667.4) | **-29%** |

The new arm also uses admission, which allows ubatch 2048 to about 205-238K cells instead of 131K, so this gain is pinning and admission
together. Decode at 262,000 was 24.46 ms/token for the control and 26.36 and 23.89 in two runs of the new arm: no
difference established.

## Where the time is now

Of the 156.5 s replay: decode 56%, prompts of 288-1023 tokens 31%, prompts under 288 tokens 10%, longer prompts 3%. In a
2048-token profile the prompt matmuls ran at 8.8 TFLOPS, about 6% of the 138 TFLOPS XMX peak, and were 68% of GPU time.
Serial decode reaches about 36% of the bandwidth ceiling on both models (finding 17).

## Limits

Single prompts per depth from one corpus. The 262K control ran once. No agent task evaluation was run, and the replay's text is a
substitute. RAM use with pinned weights next to a desktop workload was not studied.
