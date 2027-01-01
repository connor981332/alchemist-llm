# 41. The Inkling split on real coding steps: faster, and as good as we can tell

[Reproduction and raw data](../../results/2026-12-31-s15/NOTES.md). **Research branch, not deployed.** Follows findings [39](39-inkling-split-experts.md) and [40](40-session15-plan.md).

**In this test yes: with split experts, Inkling 2 Mini IQ4_XS gets 1.28× as many correct coding steps per hour as with pinned whole layers, and leaves 4 GiB of the card to the desktop.**
The gain repeats (1.30×, 1.26×). But the split solved 12 of 21 steps and the pinned layers 15, the same ones in both repeats.
Follow-up runs with slightly different placements gave 15 for the split and 14 for pinned layers, so the difference does not follow the method. They do not prove that quality is equal.

A770, i9-13900K, kernel 7.3.6-17, Mesa 26.3.1, fork b13874, 196,608 context, q8_0 KV, flash attention, batch and ubatch 2048, 8 threads, one slot, effort none, `-lm none`, clock helper running.
Pinned layers = experts of layers 0-8 and 15-23 on the CPU. Same binary for both.

## The agent

Session 6's harness, 19 tasks with 21 steps, hidden tests, greedy, 20 actions. Order: layers, split, split, layers. The [plan](../../results/2026-12-31-s15/agent/PLAN.md) was committed before the first scored run.

| | Pinned layers | Split |
|---|---:|---:|
| **Correct steps per hour**, repeat 1, 2 | 34.95, 35.49 | **45.55, 44.65** |
| Pooled | 35.22 | **45.10 (1.28×)** |
| Solved, of 21 | 15, 15 | 12, 12 |
| Time for all 42 steps | 3,067 s | 1,916 s |
| Reported done but wrong | 6 | 10 |
| Ran out of actions | 6 | 8 |
| Rejected actions | 17 of 438 | 42 of 440 |
| Timeouts, answers cut at 4,096 | 0 | 0 |
| Answer tokens | 38,996 | 27,089 |
| Prompt | 3.80 ms/token | 3.60 |
| Decode | 48.54 ms/token | **34.59 (1.40×)** |
| Time on the 24 step runs that both solve | 998 s | 750 s (**1.33×**) |

**What the 1.28× is made of.** The pinned runs' own tokens at the split's speeds would take 1.24× less time. The split also wrote 31% fewer answer tokens, mostly on steps that both arms
fail (`commander-ipv6`, `syn-schedule`), and solved fewer steps. **Expect about 1.2× for equal work**, not 1.28×: on the steps both solve it is 1.22× after the same correction.

## Does the split solve less?

`expat-version`, `itertools-dedup` and `sqlfluff-case` were solved by the pinned layers only, and no step by the split only. The traces show sensible, well-formed actions in both arms. They part early,
for example at searching for `case_expression` or for `procedural`, and the split then ends with a wrong or unfinished edit:

- `sqlfluff-case`: a guard that does not catch the reported case. Visible tests pass, the hidden one fails
- `expat-version`: the pointer comparison does not detect the empty value. The pinned run made the same mistake first, then corrected it
- `itertools-dedup`: the new type was not exported. Out of actions while searching for the place

Two greedy repeats of a placement are near copies (19 of 21 steps word for word), so they cannot separate the method from chance. **After the scored runs** we wrote down and ran two diagnostics. They are not part of the result above.

**1. Neighbour placements**, one run each:

| | Layers | Layers, 1 more on the CPU | Split | Split, 20 experts fewer |
|---|---:|---:|---:|---:|
| Solved, of 21 | 15 | 14 | 12 | **15** |
| `expat-version` | yes | no | no | no |
| `itertools-dedup` | yes | yes | no | yes |
| `sqlfluff-case` | yes | yes | no | yes |
| `nx-smallworld` | no | no | no | yes |

None of the three steps follows the method. A changed placement moves the split by three steps (correction, [finding 43](43-inkling-split-fresh-tasks.md): it differed from the default by about 75 experts each way, not by 20). This pair ran at 43.97 and 64.11 correct steps per hour (1.46×).

**2. How close were the choices?** We replayed the first point where the arms differ in 18 steps on six servers. Most are near ties. Change in the log odds of the two choices, median over 17 steps:

| Compared with pinned layers | Median | Other choice preferred |
|---|---:|---:|
| one more layer on the CPU | 0.10 | 2 |
| **ubatch 512 instead of 2048** | 0.47 | 5 |
| split | 0.58 | 7 |
| all experts computed on the CPU | 0.60 | 7 |

So the split moves the choices about as much as a change of batch size or of the processor. Two cautions. The points were picked because layers and split differ there, which counts against the split. And the split
is a little farther from the CPU (0.75) than the pinned layers are (0.60). Over 2,000 tokens of text not picked that way, the split is no farther (KL 0.0061 against 0.0064 for the ordinary GPU).

**What is not known:** a real loss of one or two steps in 21 would not show here. Over all placements it is 27 of 42 for the split and 29 of 42 for layers.

## The memory budget

The automatic budget works without Session 14's overrides: 12,192 MiB − model 1,138 − context 3,630 − compute 3,888 − scratch 328 = 3,205 MiB of experts.

| Automatic budget | Peak on the card |
|---|---:|
| predicted | 12,191 MiB |
| after loading | 11,875 |
| 10K tokens | 11,883 |
| 61K, 118K | 11,879 |
| **193,574 + 486 tokens** | **11,910** |

- The hidden lines were found at every depth, and the answers made sense. At 194K tokens the prompt took 800 s and decode 63 ms/token. At least 19.9 GB of RAM stayed available.
- After the first prompt about 3 GB of the card are free, and come back into use as the context grows. The budget has to count the full size, and does.
- **One fix:** an explicit placement that is too large was refused only after 4.4 GiB had been loaded. Now all eight oversized or malformed settings tried are refused within 0.3 s, with nothing allocated on the card.
- The price is system memory: 16,410 MiB pinned against 13,094, plus up to 8 GiB of the server's prompt cache in both arms.

## Turns, with the frozen settings

`LLAMA_HOT_MAX_TOKENS` 47, 127 and 287 on calibration prompts: 19.9, 20.2 and 22.9 s for the cold sizes, 22.8, 23.1 and 25.9 s for the cached ones. **47 stays.** (127 is better at 48 to 52 tokens, 47 at 123 to 125.)

The automatic budget peaks 74 MiB below the pinned layers (11,885 against 11,959), so no trimming was needed and automatic and matched are the same comparison. Held-out prompts, both orders:

| Case | TTFT s | Prompt tok/s | Turn s, layers → split | |
|---|---:|---:|---:|---:|
| 12 coding turns, 128 tokens | | | 104.1 → 77.5 | **1.34×** |
| 9,908 tokens, cold | 23.53 → 23.14 | 424 → 431 | 29.71 → 27.36 | 1.09× |
| follow-up | 2.30 → 1.79 | 37 → 48 | 8.30 → 5.84 | 1.42× |
| 62,971 tokens, cold | 176.94 → 175.21 | 356 → 360 | 184.25 → 180.51 | 1.02× |
| follow-up | 3.15 → 2.63 | 27 → 32 | 10.24 → 7.70 | 1.33× |

Decode without the 63K rows is 46.38 → 30.76 ms/token. These answers have a fixed length.

## Correctness and stability

- 29,460 of 29,460 Vulkan tests on the final build, 29,457 of 29,457 on the clean fork. Expert outputs and KL as in finding 39. With the split off, 28 of 28 texts equal the clean fork's, at the same speed and memory.
- Qwen4 with MTP3 still works: 26.03 → 18.41 ms/token (one order).
- **66 minutes of mixed load:** 33 rounds, 132 cancelled requests, no error, none of the fixed requests changed its answer, peak 11,875 MiB, no kernel message. Prompts up to 27K tokens. One slot; several were **not tested**.
- Base b13874 against the installed build: Inkling IQ3_XXS tg128 37.5 → 42.1 and pp512 445 → 482, Qwen4 tg128 28.1 → 31.0. Qwen4's pp512 is too noisy to tell.

## Recommendation

**A trial as a service is justified**, by the criteria written before the runs: the gain repeats, it holds on the steps both solve and in ms per token, memory and stability passed, and the lost steps are explained.
Make it easy to switch back, and watch for edits reported as done that are wrong. The decision is the maintainer's.

The weak point is quality. **Next discriminating test:** new tasks, not these 21, with several placements per arm, because repeats of one placement add almost nothing. The measure is the share of steps solved, not time.
Everything here ran on the old kernel and has to be repeated after the update.
