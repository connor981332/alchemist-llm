# 39. Splitting Inkling's experts: faster turns at equal VRAM

[Reproduction and raw data](../../results/2026-12-31-s14/NOTES.md). **Research branch, not deployed.** Follows findings [34](34-split-experts.md) and [35](35-split-daily-use.md).

**Yes: Inkling 2 Mini IQ4_XS finishes coding turns faster when single experts, not whole layers, are placed on the GPU.** At the same peak VRAM
and the full 196,608 context, 12 held-out coding prompts with 128 output tokens each took:

| Peak VRAM, both arms | Whole layers | Split | |
|---|---:|---:|---:|
| ≤ 11,961 MiB (leaves the desktop reserve of finding 29) | 103.9 s | 77.1 s | **1.35×** |
| ≤ 14,144 MiB (what today's service placement uses) | 90.3 s | 74.6 s | **1.21×** |

The split won every [fixed-length turn in both orders](../../results/2026-12-31-s15-plan/recount.txt), and repeats differ by at most 0.08 s per turn. The gain is in decode. Long cold prompts are about a tie.

A770, i9-13900K, kernel 7.3.6-17, Mesa 26.3.1, fork b13852, q8_0 KV, flash attention, batch and ubatch 2048, 8 threads, one slot, greedy, effort none, clock helper running.
Both arms pin the host weights (`-lm none`). Controls: experts of layers 0-6 and 17-23 on the CPU (the service's placement), and 0-8 and 15-23 for the lower ceiling.

## Turns

Two orders. TTFT is the time to the first token.

| Case | Ceiling | TTFT s, control → split | ms/token, control → split | Turn s, control → split | |
|---|---|---:|---:|---:|---:|
| 9,908 tokens, cold | lower | 23.70 → 23.26 | 48.98 → 33.28 | 36.12 → 31.69 | 1.14× |
| follow-up, 81 new tokens | lower | 2.30 → 1.63 | 47.69 → 32.75 | 14.40 → 9.93 | 1.45× |
| 62,971 tokens, cold | lower | 176.19 → 174.82 | 57.97 → 42.25 | 190.89 → 185.54 | 1.03× |
| follow-up, 81 new tokens | lower | 3.14 → 2.43 | 56.62 → 40.88 | 17.50 → 12.80 | 1.37× |
| 9,908 tokens, cold | service | 22.57 → 22.81 | 41.84 → 32.26 | 33.18 → 30.99 | 1.07× |
| follow-up | service | 2.00 → 1.59 | 40.73 → 31.46 | 12.33 → 9.57 | 1.29× |
| 62,971 tokens, cold | service | 168.60 → 171.95 | 50.61 → 40.56 | 181.43 → 182.24 | **0.996×** |
| follow-up | service | 2.83 → 2.40 | 49.47 → 39.43 | 15.38 → 12.40 | 1.24× |

- **Up to 256 output tokens.** Longer answers favor the split more, shorter ones less.
- **The one loss** is the 63K cold prompt at the service's ceiling: the prompt is read 2% slower. The probable reason is more experts to upload, because the experts of the
  single-pass layers displace looped ones. This was not isolated.
- In those service rows the split peaked 9 MiB above its control. The coding turns used a trimmed budget and stayed below it (14,136 against 14,144).
- **Near-full context**, lower ceiling, one run per arm: 186,358 tokens, both found the hidden line, 790 s against 810 s, peak 11,954 against 11,944 MiB. Not run at the service's ceiling.
- **The lower ceiling is enough.** The split at 11,961 MiB is faster than the service's placement at 14,144 MiB on the coding turns (77.1 against 90.3 s, separate runs), but reads the 63K prompt 4% slower.

## Why it works

- **Skewed routing.** The 64 most used of a layer's 128 experts take 77 to 92% of the uses.
- **Every layer deserves some GPU memory.** Ranking experts by uses per byte over all layers and passes beat concentrating on the looped layers: 28.8 against 32.8 ms/token in one exploratory order.
  The looped layers get most of the memory, since each of their experts serves three passes, but the single-pass layers' hottest experts are worth more than the looped layers' coldest.
- **Overlap.** With the same experts on the GPU, computing the misses one after the other takes 35.4 ms/token, at the same time 30.1. The control takes 45.8. So about two thirds of the gain is placement and one third overlap.

| Hits, coding turns | Single-pass layers | Pass 1 | Pass 2 | Pass 3 |
|---|---:|---:|---:|---:|
| 3,280 MiB of experts | 38% | 80% | 80% | 73% |
| 5,455 MiB of experts | 58% | 90% | 91% | 87% |

(The first row also contains the 10K prompt and its follow-up.)

## Prompts

The first version read a 10K prompt 4.5% slower. Letting the host compute the experts that few tokens use ("balanced batches", extended here to merged weights and
looped layers) recovered about half. Giving the host more than that is much worse: at 11% of the uses the prompt rate fell from 441 to 279 tok/s.

Batches of 130 to 290 tokens took the decode path and were slower than the control (252 tokens: 2.48 against 2.02 s). With `LLAMA_HOT_MAX_TOKENS=47` they take 1.73 s, but prompts of
60 to 80 tokens lose about 0.15 s. 127 did as well as or better than 47 except at 128 tokens, and is the value to try next.

## Is the output right?

- **Expert outputs** on layers 3, 7, 20, 21, 22 and all three passes of layer 7, with all misses, mixed and all hits, batches of 1 to 1000 tokens: with the same input, the same routes every time.
  The worst graph differs by 2.6e-4 (relative squared error). With all experts on the host, at most about 1e-9.
- **Distance from the CPU**, 2,000 tokens of documentation, mean KL: split 0.0065 to 0.0072 over three batch shapes, ordinary GPU 0.0059 to 0.0070, the CPU against itself at another batch size 0.0064.
  Perplexity is equal (NLL 1.535 to 1.539 against 1.531 to 1.536).
- **Greedy texts differ** in most prompts, as they do between batch sizes. Eight compared texts part at a choice between two sensible wordings and stay on topic.
- **29,460 of 29,460** Vulkan tests passed on the final build. Qwen4 still works: 25.91 → 18.50 ms/token (1.40×, one order; finding 35: 1.42×).

Whether an agent solves as many tasks was **not measured**.

## Two things to know about the measurements

- **Pinning alone improved throughput by 7 to 8% with the service placement on the research build** (200 tokens: 7.09 → 6.62 s, 9,908 tokens: 29.86 → 27.65 s), for 8,023 MiB more resident system memory. The controls above already have it.
- **llama-bench exaggerates the gain here.** tg128 says 10.9 → 27.5 tok/s at the lower ceiling and 22.1 → 29.5 at the service's. The clock helper only watches `llama-server`. Without it the
  waiting GPU averages 673 MHz in the lower control, against 2,344 MHz in the server. Use the server numbers.

## Decision

**Advance.** The gain repeats at both ceilings. The next step is an agent comparison and an automatic memory budget for Inkling, which here was set by hand. Still open:

- agent success rate, long mixed load, several slots, cancelled requests with Inkling
- near-full context at the service's ceiling
- other placement profiles: the one used comes from 2,863 tokens of llama.cpp coding prompts, and the held-out prompts are from the same repository
- the prompt loss at the service's ceiling
- everything after the kernel update: the baselines above must be measured again

The driver reported 16,410 MiB of resident system memory for the split, against 10,907 to 13,094 MiB for the pinned coding-turn controls.
