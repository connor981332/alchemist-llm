# 30. Plan a complete Qwen4 block before replacing the runtime

[Archive and reproduction](../../results/2026-12-17-s8/NOTES.md) ·
[Architecture comparison](../moonshot.md#session-8-decision--build-a-qwen4-planner-inside-llamacpp)

**Keep production unchanged.** The bounded agent lost one correct step and added
one false completion versus installed guidance. The faster standalone shader
did not improve complete inference. Build a hybrid planner inside llama.cpp.

## Correct work

[One pass per cell](../../results/2026-12-17-s8/report.txt), 21 previous steps
plus six sequential changes in two unseen repositories. Both agents emit patches.
Guidance runs tests after each accepted edit. Every step gets an independent check
on a copy. False means reported complete but failed that check.

| Configuration | Correct /27 | False | Correct/h | Median / p90 s | Prompt / decode s total | Peak MiB |
|---|---:|---:|---:|---:|---:|---:|
| Installed explore |20|3|48.21|40.44 / 99.20|759.61 / 698.49|13735|
| Installed guided |23|4|66.24|35.28 / 91.71|695.28 / 493.94|13730|
| Bounded explore |21|4|65.05|33.48 / 85.11|558.65 / 558.94|9189|
| Bounded guided |22|5|65.10|37.53 / 113.92|617.09 / 534.26|9573|

Bounded means the original b13397 adaptive build, fit target 5376 MiB,
cap 4096, batch 8192, initial ubatch 1024, offload threshold 1024, q8_0 KV,
262144 context and three MTP drafts. Installed is b13312. This bundles several
changes. Agent paths and output lengths differ. Sampling was greedy, the order
was fixed and some runs throttled. A single pass cannot establish equivalence.

On the old set bounded guided reached 60.21 versus 42.34 installed explore
(**1.42×**, previously 1.55×), behind installed guided at 61.12 and 19/21
versus 18/21. Across all steps the ratio drops to **1.35×**. Doubling 48.21
requires 96.42 correct/h, another 46% over the best observed 66.24. Against
that stronger guided baseline the target is 132.48. These are throughput
targets, not measured latency gains at fixed quality.

On the six new steps every cell solved four and falsely reported two.
[All eight cold starts](../../results/2026-12-17-s8/retrieval.txt) read the
expected module first. The tasks named APIs and were easy to locate.
Strict case-insensitive removal with a one-pass iterator failed and the next
change inherited it. Bounded guided achieved 102.62 correct/h versus installed
guided 110.04. [Fixed replay](../../results/2026-12-17-s8/adaptive.txt)
of six opening requests improved only from 27.65 to 26.90 s. Prompt work
fell from 15.2 to 13.85 s while generation rose from 12.45 to 13.05 s.
All 24 outputs matched by construction. This does not test free-generation parity.

## Dense decode

All five full suites passed 27432/27432, including the target shapes.
[Rebase check](../../results/2026-12-17-s8/regression.txt) tg128 means
installed → b13450 were 38.17 → 40.31 Inkling and 27.11 → 26.44 Qwen4.
Qwen4 changed sign between orders, within substantial repeat spread.
Keep the research rebase and recheck against its backup before promotion.

[Patch](../../results/2026-12-17-s8/narrow.patch) switches only single-column
q8_0 × f32 on the lean Alchemist path, 64 threads and subgroup 16, four rows
to one. This quadruples workgroups and reduces activation reuse per group.
[Isolated](../../results/2026-12-17-s8/isolated.txt) and
[in-model](../../results/2026-12-17-s8/splits.txt) means in µs per dispatch,
two orders, 20 CPU expert layers, in-model depth 2048.

| Shape | Alone control → narrow | Model control → narrow | Calls/token |
|---|---:|---:|---:|
|260 × 8192|10.85 → 8.34|19.83 → 20.66|80|
|64 × 2048|4.60 → 3.73|7.98 → 6.76|30|

The historical 38 and 13.6 µs were not reproduced as per-dispatch times.
The logger reports both averages and totals. Each layer has attention and
FFN projections. A line for two calls can total roughly 38 µs. The prior
archive also contains grouped records. Weight by call count before comparing.
The larger shape costs 21.40 µs in two-call splits versus 18.25 in the
40-call region. The smaller costs 7.63 versus 8.32 in single versus 15-call
splits. Layer location and dependencies vary too. A constant submission
penalty cannot explain both patterns. Repeated standalone reads favor cache
reuse. Occupancy, cache misses, barrier stalls and dependency waits were
not separately measured. The previous doubled-barrier probe and small queue
time in finding 29 do not rule out waiting for producers.

Host timing around graph compute separates 20 CPU graphs containing three
MUL_MAT_ID nodes each (control mean **6.02 ms/token**) from one other CPU
graph (**0.061 ms**). Vulkan host calls average 3.27 ms. Copies outside
compute are excluded. These timings include other graph work, and asynchronous
host and GPU durations cannot be summed. Focus on the expert path before
optimizing control dispatch.

Reversed llama-bench tg64 at 2K / 16K / 32K averaged **28.06 / 26.11 / 26.31**
control and **28.08 / 26.25 / 26.27** narrow. The estimated logged cost
of these two shapes together increased about 30 µs/token. Even eliminating
their entire logged control time would remove about 1.83 ms from a nominal
35.6 ms token if fully serial and representative. This is an illustrative
bound, not a prediction. [MTP3 replay](../../results/2026-12-17-s8/replay.txt)
took 30.4/30.5 versus 30.5/30.5 s. All 24 outputs matched. Reject this
combined specialization. Verification can use wider matrices.

### Second intervention

The [256-thread, two-row variant](../../results/2026-12-17-s8/wide.patch)
changes only 260×8192, keeping the other shape at baseline. Against its own
control, [standalone](../../results/2026-12-17-s8/wide/isolated.txt)
fell from 10.82 to 6.05 µs and [in-model](../../results/2026-12-17-s8/wide/splits.txt)
from 19.74 to 13.67 µs (31%). Both split groups improved. This demonstrates
sensitivity to parallelism along K. It does not identify occupancy as the cause.
The remaining gap to isolated timing is 7.62 µs. The logged saving across
80 calls is about 0.49 ms/token. Reversed tg64 means were 28.05 → 28.07,
26.92 → 27.10 and 26.11 → 25.76 at increasing depths. [Forced replay](../../results/2026-12-17-s8/wide/replay.txt)
matched all outputs and took 30.3 versus 30.4 seconds. Retain for block
experiments only. Changing the reduction tree can change unforced outputs.

## Memory

[Offline admission prototype](../../results/2026-12-17-s8/planner.py) adds
measured graph growth and the largest remaining forward residual (1045 MiB)
to 9159 MiB fit. It chooses the lowest mean first-content time across the four
depths that fits both current free memory and physical capacity less 4096 MiB,
with an experimental 512 MiB guard. Reverse errors were +208, +118 and −2 MiB
for 1024, 4096 and 8192. Without a guard it admits 8192. With 256–1024 it
selects 4096. The guard is a sensitivity test. The growth inputs come from
shutdown logs at this placement. Reverse order tests reuse the same model
and are not independent validation across placements. Keep manual bounds.
262080 prompt plus 16 generated tokens was demonstrated in finding 29 only.
This session did not repeat the capacity test or measure long-range recall.

## Sustained editing and recovery

The [Requests follow-up](../../results/2026-12-17-s8/long.txt) kept the tree,
chat and KV cache for ten guided issues. Both passed 8/10 with two false
completions. After the explicit iterator report both recovered on issue four
and passed the remaining checks. Both read the intended module on the first
action of every step. Bounded took 170.40 versus 201.49 seconds (1.18×).
Contexts reached 22,095 versus 17,420 tokens. This development sequence
repeats the opening three issues and is excluded from the main comparison.

The [maintenance sessions](../../results/2026-12-17-s8/maint.txt) asked the
agent to build a dispatch report on this project's actual logs. Ten linked
changes ran in one checkout per arm with cumulative tests and no resets.
These were live model edits on a scripted backlog, without a human developer.
The agent had source tools but no general shell to inspect compressed input.
Visible assertions gave little information about actual mismatched values.

| Guided | Correct /10 | False | Wall s | Prompt / generation s | Largest cached + fresh prompt | First → last peak MiB |
|---|---:|---:|---:|---:|---:|---:|
|Bounded|3|0|1269.19|336.03 / 927.51|104363|8987 → 9270|
|Installed|0|0|1440.75|485.64 / 948.02|126205|13714 → 14161|

Installed failed record accounting immediately. Bounded lost interval accounting
on step four and ended with invalid syntax. Both exhausted 20 actions per
failed step. Neither delivered the tool. No meaningful speed ratio follows.
The server reported 8.23M and 10.93M reused token positions respectively,
counting prefixes repeatedly. Memory stayed within the desktop budget only
on bounded. Single trajectories and correlated failures cannot measure a
population success rate. Hidden tests assess specific contracts, not general
model quality. Failure to pass cumulative tests can mask later correct edits.

## Session 9

1. Implement a guarded Qwen4 block plan inside llama.cpp. Start with one
   CPU-expert boundary, adjacent projections and their consumers. Capture
   route IDs, byte counts, copies, fence waits, per-queue timestamps and
   live ranges. Compare unchanged code, recorded dispatch with identical
   dependencies, then one changed dependency or fusion. Hold placement,
   graph shapes, weights and activation inputs fixed. Vary hot versus
   rotating weights separately. Keep an immediate generic fallback.
2. Use the same plan to compute scratch peaks for every reachable prefill
   cut, verification width and KV occupancy. Include simultaneous MTP,
   staging and old/new buffers during growth. Reject or reduce batch before
   allocation. Validate at two unseen placements and full context in both
   orders, including actual desktop load, before replacing manual bounds.
3. Run the full Vulkan suite, compare intermediate outputs, logits, cache
   rollback and unforced continuations, then reversed depth and fixed replay.
   Expand only if whole inference improves repeatedly without capacity or
   quality loss. If the equivalent recorded schedule fails to move the
   critical path, keep the backend and target the largest measured producer.
   A separate runtime needs evidence of an unavoidable framework cost.
4. Separately test failure recovery from the last passing patch with concrete
   expected/actual diagnostics and a bounded trace reader. Compare against
   installed guidance on new tasks and independent long sessions. Count
   abandoned work and false completions. Do not combine this change with
   engine changes until each has its own control.
