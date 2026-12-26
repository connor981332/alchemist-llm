# 34. Split a layer's experts between the GPU and the CPU

[Reproduction and raw data](../../results/2026-12-25-s11/NOTES.md). **Research prototype, not deployed.**
The CPU can compute the experts that are not in VRAM while the GPU computes the others, inside one Vulkan graph. At the same peak
VRAM as the Session 10 control and 262144 context, Qwen4 decode went from 25.8 to 19.5 ms/token with MTP3 (**-24%**) and from 36.9 to
26.1 serial (**-29%**). A replay of coding-turn sizes fell from 96.1 to 80.7 s (**-16%**, 1.19×).
**The overlap itself is the smaller part**: 7.6-8.8% of decode time. The rest comes with the new placement and graph.
On a 52,000-token prompt the prototype is about 5% slower at reading the prompt.

Qwen4-35B-A3B Q4_K_XL, A770, i9-13900K, fork b13719, helper running, q8_0 KV. Control ("layers"): the Session 10 research
configuration, which places whole layers. Both arms ran in the same session on the same binary, forward and reversed.

## How it works

- **Placement.** Experts are ranked by how often a profile of 12 coding prompts used them, per byte. The best ones that fit a budget
  stay in VRAM, from any layer. All of them also stay in pinned RAM. The evaluation prompts were not in the profile.
- **Routing in the graph.** The GPU looks up the selected experts, copies the ids, weights and FFN input to pinned memory and
  sets a `VkEvent`. A host thread computes the misses while the GPU computes its hits. The GPU waits on a second event in its command
  buffer and adds the host's weighted sum once. A token needs no scheduler split and no submission per layer.
- **Batches of 288 tokens or more.** The graph is split before the experts. The host sees which experts the batch selected, uploads those with many
  tokens and computes the rest itself, so that both sides should end together. About 55-85 experts per layer are uploaded and
  105-110 rarely used ones, with 6-10% of the work, stay on the CPU.

An event handshake costs about 4 µs per layer when the host has nothing to do.

## Decode

Held-out coding prompts, greedy, 96 tokens each, 262144 context. ms/token, two orders that differ by at most 1%:

| Arm | Serial | MTP3 | Drafts accepted |
|---|---:|---:|---:|
| Control, whole layers | 36.90 | 25.77 | 68.0% |
| Split, overlap **off** | 28.67 | 21.13 | 69.8% |
| Split, overlap **on** | **26.14** | **19.52** | 69.8% |
| Split, overlap on, 16 threads | 26.52 | 19.33 | 69.8% |

The two split arms have the same placement and give the same tokens. Only 1150 MiB of experts fit at this context, 25-30% hits. Peak VRAM
with MTP3 was 9806 MiB in every arm. Serial, the split used 7731 MiB against the control's 9494.

With a 32K context, 10,200 MiB of experts fit (half of them), about 90% hits, and the split needed 740-770 MiB less than the control:

| Arm | Serial | MTP3 |
|---|---:|---:|
| Control, `-ncmoe 20` | 29.45 | 20.17 |
| Split, overlap off | 24.25 | 16.75 |
| Split, overlap on | **23.08** | **15.76** |

`llama-bench` in the second setup, mean of two orders: tg128 32.3 → 39.8 tok/s (+23%), pp512 546 → 625 (+14%, one run spread ±48).

A trace of the calls at 90% hits shows the overlap. The GPU's own experts take ~84 µs, the host's 61 µs on average, and the GPU then
waits 19 µs, so 69% of the host's time is hidden (74% with MTP3). Adding the result takes 3-4 µs. The remaining wait comes from
the calls with several misses, up to 140 µs of host time at the 95th percentile.

## Prompts

Cold prompts, 262144 context, ms, two orders:

| Tokens | Control | Split | |
|---:|---:|---:|---:|
| 64 | 515 | 408 | -21% |
| 200 | 888 | 792 | -11% |
| 300 | 1156 | 781 | **-32%** |
| 600 | 1512 | 1124 | **-26%** |
| 1000 | 1899 | 1546 | -19% |
| 2000 | 3894 | 3174 | -18% |
| 4000 | 6053 | 5663 | -6% |
| 8000 | 11961 | 11525 | -4% |
| 52,036 | 101,300 | 106,700 | **+5%** |

Splitting without uploads stopped paying at 287-400 tokens, and uploading below that was worse. Balancing both removed the crossover.

**The loss at 52K is open.** Admission allows 4096-token ubatches only up to 24,576 cells for the split graph, against 73,728 for the
control, so most of a long prompt runs in smaller batches. That is the likely cause, not isolated. Reserving the buffer
for every step did not raise the limit and was dropped: the size the probe computes and the size the allocator then uses disagree
(1255 against at most 1015 MiB for one case).

## Coding turns

28 requests with the recorded turn sizes, forced text, MTP3, peak 9874 MiB in every arm:

| Arm | Prompt s | Decode s | Sum s |
|---|---:|---:|---:|
| Control, two orders | 42.6 | 53.4 | 96.1 |
| Split, balance from live timings, two orders | 33.8 | 44.3 | 78.1 (1.23×) |
| Split, final build, one order | 34.1 | 46.6 | **80.7 (1.19×)** |

An earlier 48-request replay without balanced batches: 159.1 → 140.2 s.

12 small Python tasks with hidden tests, two orders, greedy: both arms got 11 of 12 right each time and failed a different task. Time
148.3 → 108.9 s, **534 → 727 correct answers per hour**. The split's answers were 8% shorter by chance; per token the gain is 1.29×. These are
single-turn tasks that repeat exactly. **They do not show an agent gain or an equal success rate.**

## Is it correct?

- The Vulkan suite passed 28,911/28,911 with the new backend code. The two new operations have no cases of their own in it.
- The expert sum of layers 5, 20 and 38 against unsplit execution: normalized error 1e-9 to 5e-4 for all-hit, all-miss and mixed routes,
  batches of 1 to 1024 tokens. That is what the CPU's and GPU's different rounding gives.
- **Output text differs from the control's.** On 640 and 1900 tokens of given text, the split is as far from CPU execution (mean KL
  0.011-0.016) as ordinary GPU execution is (0.013-0.017), with the same likelihood of the text. The control's own token divergence is the same effect.
- The final build repeats exactly (KL 0). An earlier version balanced from live timings and did not.
- At 52,036 tokens the needle was found in every run, with a peak of 10,311 MiB against 10,690.
- One prompt of 242,727 tokens finished in 616 s without errors: needle found, 398 tok/s prompt, 39.5 tok/s decode, peak 11,755 MiB. The control was
  not run at this size.

**A driver trap.** On ANV the host can see a `VkEvent` before the data written ahead of it, in spite of the barrier. This happened in over 90% of
calls, by 2-5 µs. The first version computed garbage from it and **most greedy tokens still matched**, so matching tokens are not a
correctness test. The host now marks the memory and waits until every word has changed. A shader value equal to the marker (a NaN pattern) would
hang for 2 s and abort. The GPU's flush also needs a later dispatch, which crashed the first overlap-off arm.

## Would moving experts at run time help?

Simulated on the held-out routes, hits / uploads per token:

| Budget | Static | Best static for these prompts | LRU | At most 2 swaps per token |
|---:|---:|---:|---:|---:|
| 1000 MiB | 29.1% / 0 | 32.6% | 43.7% / 180 | 34.6% / 1.8 |
| 4000 MiB | 63.0% / 0 | 67.6% | 78.7% / 68 | 66.4% / 2.0 |
| 10200 MiB | 89.6% / 0 | 93.0% | 94.5% / 17 | 91.7% / 2.0 |

At finding 32's upload rate LRU costs 20, 7.6 and 1.9 ms of GPU time per token, more than it saves on the CPU. Two swaps per token save
0.2-0.4 ms of CPU time for 0.2 ms of uploads. **Static stays.** A profile from other work than coding was not tested.

## Limits

One model, one machine, one corpus for the long prompts. Profile and evaluation are both short coding prompts. The replay with the final build
ran once, against a control about 20 minutes older. The tasks and the cold prompts up to 8000 tokens ran before the last change (constant balance costs).
Sampling, several slots, LoRA and context shifts were not tested. The split needs all experts in pinned RAM (~20 GiB).
