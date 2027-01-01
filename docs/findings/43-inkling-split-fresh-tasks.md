# 43. On 51 fresh tasks the Inkling split solves as many, but its server hung twice: no trial yet

[Plan, tasks, scoring code and raw data](../../results/2026-12-31-s16/NOTES.md). **Research branch, not deployed.** Follows findings [41](41-inkling-split-agent.md) and [42](42-session16-plan.md).

**No, we found no quality loss.** With the automatic split, Inkling 2 Mini IQ4_XS solved 27 of 51 fresh coding tasks, with pinned whole layers 26. It was 1.20× as fast on tasks that both solved.
**But keep it experimental.** The GPU and the split's host thread deadlocked in two of the 16 split servers of the evaluation. One server went on and returned an answer computed from broken state before it crashed. That has to be fixed before any trial.

A770, i9-13900K, kernel 7.3.6-17, Mesa 26.3.1, fork b13880, 196,608 context, q8_0 KV, flash attention, batch and ubatch 2048, 8 threads, one slot, effort none, `-lm none`, clock helper running.
Same binary for all arms, `LLAMA_GRAPH_ARENAS_DISABLE=1` (see Memory). The plan, tasks and analysis code were committed before the first scored run (c162b9f).

## Result
51 tasks from real fixes in 50 repositories and six languages, each scored by hidden checks.

| | `layers` | `split` | `layers-b` | `split-b` |
|---|---|---|---|---|
| Placement | CPU layers 0-8, 15-23 | automatic, 746 experts | layer 9 too | 20 experts fewer |
| **Solved** | **26** | **27** | 28 | 32 |
| Visible tests pass, hidden check fails: of all tasks | 9 (18%) | 9 (18%) | 8 (16%) | 8 (16%) |
| ... of the visible passes | 9 of 35 (26%) | 9 of 36 (25%) | 8 of 36 (22%) | 8 of 40 (20%) |
| Out of actions / out of time | 16 / 0 | 15 / 0 | 14 / 1 | 11 / 0 |
| Rejected actions | 48 of 642 | 80 of 655 | 50 of 636 | 47 of 633 |
| Answers cut at 4096 tokens | 3 | 3 | 0 | 4 |
| Prompt / answer, ms per token | 3.39 / 49.7 | 3.20 / 36.0 | 3.46 / 51.4 | 3.20 / 36.0 |
| Correct tasks per hour, failures included | 18.3 | 24.5 | 22.4 | 30.2 |

**Primary comparison, `split` minus `layers`:** both 23, only split 4, only layers 3, neither 21. **+2.0 points, 95% interval -9.6 to +13.9** (Tango; Newcombe -8.6 to +12.4), exact McNemar p = 1.0.
- A loss of 15 or 10 points is excluded, one of 5 points is not. **The 10 point result hangs on a single task:** one more loss gives -12.3 to +12.3.
- Without any one repository the difference stays between 0.0 and +4.0 points.
- The interval assumes independent tasks that stand for similar small fixes. I picked the tasks by hand, so it says nothing about large changes.

**The two hangs hit this arm.** By the plan both arms of the pair repeated those tasks on new servers: one was then solved by both, one by neither. Counting the hangs as failures of the split instead gives 26 against 26, **0.0 points (-12.3 to +12.3), and a 10 point loss is no longer excluded.**

**Neighbour placements:** `split-b` 32, `layers-b` 28, +7.8 points (-3.6 to +20.3). Not added to the primary result.

| Arms compared | Tasks with another outcome |
|---|---|
| Same method: layers / layers-b, split / split-b | 8, 5 |
| Different method | 7, 6, 7, 8 |

Changing the method flips no more tasks than moving a few experts does. No task was solved by both pinned placements and by neither split. One (`werkzeug-args`) was the reverse.
I read all seven tasks that only one arm of the primary pair solved. They are different misjudgements (an edge case missed, one of two copies edited, a wrong search), with no pattern that repeats.

**Speed.** On the 23 tasks both solved: 1304 → 1083 s, **1.20×** (geometric mean 1.26×), with the same number of answer tokens. Fixed-length turns in both orders: 141.8 → 110.8 s (1.28×), 46.2 → 30.8 ms per token.
The 1.34× in correct tasks per hour also contains shorter failures (2926 → 2045 s on the 21 tasks neither solved), which is not a gain on useful work.

## The hangs

| | 01:48, block 3 | 03:40, block 6 |
|---|---|---|
| Kernel | i915 fence timeouts | i915 fence timeouts for almost 5 minutes |
| Server | stopped itself: "the arguments of a split MoE layer did not arrive" | 20 s per graph, **returned a 9-token answer**, then a segmentation fault |
| Started at | a batch of 41 tokens after a context checkpoint | probably the batch of 4 tokens after a context checkpoint |

- The GPU waits for the host thread and the host thread waits for the GPU. After 20 s the kernel cancels the work. In the second case the host thread stayed one signal behind, so every later graph stalled too.
- The crash dump shows a floating point number where an expert number should be: later results were computed from leftover data. [Finding 35](35-split-daily-use.md) said that output is never wrong after a stall. **That does not hold here.**
- Only the wait for the arguments has a time limit. The wait for the GPU's signal has none, which is why the second server did not stop.
- Two hangs in 2.3 hours of split servers (95% range about 0.1 to 3 per hour), none in 2.8 hours of pinned layers. Both were on `split`, none on `split-b`, too few to tell those apart.
- Session 15 ran 66 minutes of mixed load without one, on b13874, before arenas existed. So the new base, this session's port or plain chance are all possible. **The cause is not known.**
- The desktop kept running and new servers worked at once. I did not try to reproduce it: that means provoking GPU hangs, which waits until the maintainer is home.

## Memory
b13880 keeps compute buffers at full size for reuse ("graph arenas", #31156). This breaks the 12,192 MiB ceiling in both arms:

| Peak, MiB | Arenas on | Arenas off |
|---|---|---|
| `layers` | 12,278, stopped | 12,004 at 194K tokens |
| `split` | 12,347 at 61K tokens, stopped | 11,912 at 194K tokens |

So every run used upstream's switch `LLAMA_GRAPH_ARENAS_DISABLE=1`. In the agent runs the peaks were 12,011 and 11,889 MiB, sampled every 50 ms (longest gap 57 ms). The automatic budget does not know about arenas.
The split needs more RAM: 16 to 17 GB pinned, and 7.6 GB were left at the lowest point, against 10.3 GB with pinned layers.
The port also needed a fix: with several graphs kept for reuse, a batch was planned from the wrong graph and crashed (5b08dca69).

Checks before scoring: 29,488 of 29,488 Vulkan tests (29,485 on the clean fork), expert parity, KL inside the normal GPU range (0.0060 against 0.0064 to 0.0067), split off equal to the clean fork in text and speed. Qwen4 MTP3 25.9 → 18.2 ms per token.

## Correction to finding 41
Session 15's "trimmed" split was not the default minus 20 experts. Its script numbered the passes of the looped layers wrongly, so it did not drop the least used ones, and it started from an older placement. It differed from the default by about 75 experts each way.
This session's `split-b` is exactly the automatic set without its 20 lowest ranked.

## Recommendation
**Keep the split experimental. No trial, not even a limited one.** The frozen quality rule passed, by one task. The plan did not foresee a server that hangs and answers from broken state, and that outweighs it.
1. **Find the deadlock** with the maintainer at home: the same agent load on b13874 and b13880, arenas on and off.
2. **Put a time limit on every wait** and end the server without an answer. That does not need the cause.
3. Then run several hours of agent load without a hang, and count the arenas in the automatic budget.
4. Quality needs more tasks only if 5 points matter. At this rate of disagreement (7 of 51), an interval of ±5 points takes about 210 tasks, or about 10 hours for one pair. Repeats of the same tasks would not help.

**For any upgrade to b13880 or later:** pinned whole layers at these settings also need `LLAMA_GRAPH_ARENAS_DISABLE=1` or more room on the card. The installed b13312 is not affected.
