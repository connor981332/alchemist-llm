# 26. The fastest short edits avoid rewriting files and uploading experts

2026-12-15 · [Protocol and reproduction](../../results/2026-12-15-agent/NOTES.md) ·
[Task metrics](../../results/2026-12-15-agent/tasks.csv) · [Aggregate calculations](../../results/2026-12-15-agent/report.txt) ·
[Prompt probes](../../results/2026-12-15-agent/probes.csv)

**We exceeded 2× on small synthetic edits and exact warm repeats. We have no representative 2× result.**
A single cold 60K edit still took 203 seconds. Build a validated editing client and test a
batch-dependent expert policy in the existing server. Keep the default deployment unchanged.

## What counted

One A770 and i9-13900K. Installed e22e09ea4 Qwen4-35B-A3B with three MTP proposals,
262144 context, q8 KV, greedy sampling, effort off. The inference baseline is deployed.
The full-file agent is our synthetic control. There was no measurement of an existing
production coding client or distribution of real tasks. Inkling was a maintenance control only.

A fresh Python package per attempt, eight actions maximum. Read, search, inspect a diff, edit,
create, run a public test, receive failures and report. The client materializes the tree for
sandboxed tests. Independent hidden checks include preservation of unrelated text. For known
changes this is strict enough to reject some equivalent code. Count failed attempts and time
spent on them. The clock includes template work, rejections, application, tests and grading.
It excludes starting the model and setup of a real checkout. The fixtures are small. Test time
here tells us little about a large build. [Independent replay](../../results/2026-12-15-agent/audit.txt)
checks resulting trees separately from completion reports.

## Held-out edits

The first four cases supply relevant files. Recover from a concurrent change, distinguish
identical function bodies, rename an API across two files, and apply a newer conflicting
requirement. Total seconds per four-task set, two runs in opposite order. Same installed
binary throughout. Host means GGML_OP_OFFLOAD_MIN_BATCH=2048, keeping host-resident
expert matrices on CPU through the 1024-row microbatch. GPU-resident experts stay on GPU.

| Protocol | Default seconds | Host seconds | Completions per configuration |
|---|---:|---:|---:|
| Whole files, explicit test | 44.25 / 44.32 | 34.94 / 34.85 | 8/8 |
| Prefer unique replacements, explicit test | 22.88 / 22.85 | 17.96 / 18.00 | 8/8 |
| Whole files, automatic test and compact feedback | 35.65 / 35.65 | 23.94 / 24.05 | 6/8 |
| Prefer replacements, automatic test and compact feedback | 20.30 / 20.34 | 15.02 / 14.97 | 8/8 |

The two endpoints took 88.57 and 29.99 s pooled (2.95×). Median per task 9.98 to 3.54 s.
First non-rejected action 5.97 to 2.83 s, first edit 8.42 to 2.98, public pass 9.08 to
2.99. Rejections 6 to 4, median recovery to an edit 6.59 to 1.81 s where observed.
Requests 38 to 22. Initial prompt IDs actually grew from 2478 to 2686. Generated IDs fell
from 1950 to 546. Prompt, decode and residual seconds went from 45.73/42.15/0.69 to
17.05/12.24/0.70. Removing all baseline decode yields at most 1.91×, all prompt work
2.07×, all residual 1.01×. Parsing and application each totaled under 1 ms per arm.
Public and final validation cost about a quarter second pooled per arm.

Full-file automatic testing lost a concurrent comment after rereading. Public tests passed,
the preservation check failed. Reject stale versions atomically, require a unique old span
and verify the final diff. Use several replacements in one transaction and a file for new
modules. Neither an exact anchor nor a version check proves semantic safety.

On one development deadline bug the preferred replacement arm took 8.42 s, function 9.88,
search block 10.06, whole file 12.53, diff 19.32 including file fallback. Range and automatic
choice exhausted eight actions. The replacement run itself first returned a malformed response.
See [all attempts](../../results/2026-12-15-agent/tasks.jsonl) and [summary](../../results/2026-12-15-agent/summary.txt).
All 60 scripted combinations passed after disambiguating a block. Range, diff and block
replay use file creation for new modules. Insertion and deletion received round-trip checks
only. This evidence favors an exact replacement default, with no broad ranking of all formats.

## Discovery changed the result

Four further tasks supply a listing only. Find the cutoff bug, add a grace argument, port
a caller and implement iterator chunking. Baseline completed 6/8 in 104.19 s, combined 5/8
in 64.15 s. Independently passing trees were 8/8 and 7/8. The baseline twice ran out of turns
after passing tests. The combined agent twice reached a correct port without reporting it.
It also lost an implementation to malformed actions. No quality-preserving win here.

**Post hoc repair.** Constrain tool syntax with a grammar, accept multi-path reads and let
the client report passing tests. Reran all eight short tasks twice. Whole files and explicit
testing on default inference took 92.73/92.27 s with 14/16 completions. The grace task failed
twice. Host execution, replacement preference and automatic testing took 29.05/29.40 s
with 16/16, median 3.46 s [2.09, 6.25]. On the seven mutually successful cases, 120.32 to
51.45 s pooled (2.34×). This suite informed the repair. It needs independent replication.

**Same guided client, changing only the inference setting**, default/host/host/default took
48.07/29.08/29.15/48.02 s. Each completed 16/16 across its two runs. That is 1.65×.
Of the 37.86 s saved across two sets, 35.93 came from prompt time. Default/host median
first useful action 3.33/1.87 s, first edit 6.30/3.38, public pass 6.31/3.40, total
6.33/3.40. Prompt cost 64.10/28.17 s, decode 30.88/28.94, residual 1.11/1.12.
The faster arm now spends about half the time decoding. The setting changes numerical
execution. Requests fell from 30 to 28 and output IDs from 1404 to 1328. A one-ID 4K
extension also differed in the fixed probes. Do not claim bitwise transparency.

Sampled peaks 13647 MiB VRAM both, RSS 22840/22710 MiB. Median process cores 1.36/3.20,
render busy 52.85/43.55%. Actual and floor medians 2400 MHz. PL2 in 23/962 and 19/584
samples, no PL1 or thermal flags in this comparison. The long serial control sampled PL1
once. CPU load elsewhere may reverse the tradeoff. All 34 auxiliary needle checks passed.

## Depth and state

One twins edit per cell with the earlier explicit reporting loop. Extra repository IDs in
the system prefix. Warm repeats the exact first request on a new tree. All 12 passed.
See [traces](../../results/2026-12-15-agent/requests.gz). Seconds through independent evaluation.

| Depth | Default file cold → combined cold | Default file warm → combined warm |
|---|---:|---:|
| 16K | 61.57 → 52.73 | 5.05 → 1.58 |
| 32K | 120.24 → 105.03 | 5.12 → 1.62 |
| 60K | 225.09 → 203.24 | 5.11 → 1.64 |

At 32K default cold, 116.24 s prompt, 3.89 decode. Free decode reaches 1.03×.
Warm required 56 new IDs across three requests versus 22 across two. At 60K the faster
cold run spent 202.11 s on prompts. Peak client VRAM across the depth comparison 13909 MiB.
No measured distribution of cold starts justifies weighting these rows into a single result.

The deployed server compares token prefixes, then needs compatible recurrent state.
In tools/server/server-context.cpp it breaks before the last four and last 4 + microbatch
tokens. It saves before processing the next batch. Near-end checkpoints bypass ordinary
8192 spacing. User-message boundaries can also qualify when spans are supplied.
Here the client renders the template externally and sends IDs. In the guided control,
only two restores per arm and 20 repeated matching IDs per arm across 16 tasks. In the
original file arm the rename rolled back across generated output, contributing to 356
repeated IDs despite only two restores. Stable append usually works. We did not isolate
every template serialization or separately vary schema ordering.

With 4096 IDs, disabling checkpoints cost 12.42 s even on a repeat. One retained checkpoint
gave 0.117 s identical but 12.57 s changed. Default retained both, 0.121 and 3.42 s.
Zero/one/default sampled cold RSS 20678/20818/20887 MiB and VRAM 13681/13679/13679 MiB.
Each logged MTP state was 69.843 MiB. Two saves together cost ~42 ms and branch load ~7 ms.
Allocation and peak RSS are not equivalent. At 32K changing the tail produced a 32767-ID
request. Restoring 31740 left 1027 IDs (1028 at unchanged length). Identical replay
processed four in 117 ms. Moving the earlier checkpoint to 128 from the end in the isolated
server restored 32640. With host execution fixed, changed prefill fell 3.60 → 0.79 s,
cold rose 105.37 → 105.96. All 12 branch IDs matched fresh evaluation at 32K and in six
4K controls. This is a short output check. At 4K default scheduling the shorter boundary
also raised cold time from 12.63 to 14.46 s. Use at known branch points only.

Incremental prompt seconds, one cumulative sequence per row. Near 32K the transition
from 35 to 36 appended IDs moved 0.576 to 1.264 s. The final four run separately.
The first 32-row batch can trigger weight uploads. At 4K that step requested 4.08 GB.
Raising the threshold to 128 cut 36-ID time from 1.260 to 0.486 s.

| Start and policy | 16 | 64 | 128 | 256 | 512 | 1024 | 2048 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 16K default | .459 | 1.503 | 1.775 | 2.178 | 2.691 | 3.487 | 6.843 |
| 32K default | .467 | 1.527 | 1.805 | 2.202 | 2.772 | 3.622 | 7.063 |
| 60K default | .477 | 1.553 | 1.814 | 2.231 | 2.845 | 3.787 | 7.319 |
| 32K host | .462 | .618 | .755 | 1.190 | 1.937 | 3.518 | 6.633 |

## Where cold prefill goes

Matched 32K IDs, allocation and explicit expert placement, isolated synchronized probes.
Serial/MTP/MTP/serial prompt seconds 106.43/114.71/114.81/106.51. First 12 IDs matched.
Target time rose from 106.42 to 109.27 s and draft processing added 5.44 s. Upload requests
rose 373.04 to 402.50 GB. Added layers 39 and 40 accounted for 14.88 and 14.58 GB.
Qwen4's final target layer can crop to output rows before the expert block in serial.
MTP needs next-token hidden states for every row (crop_before_nextn in llama-graph.h)
and processes the draft head too. Skipping the head alone cannot recover the entire gap.
Deferring it would need the correct draft history before speculation. No safe lazy initialization tested.

The 402 GB represent ~15.2 GB of distinct tensor/expert ranges, strong repeated demand but
more than the available spare VRAM. Upload API intervals totaled ~54 s **inside** the graph,
including waits. No direct bus counters. Keeping those weights on CPU eliminated these requests
and moved 114.69 to 105.37 s in matched stockDeep probes. The net gain is only 9.32 s
because the CPU must do the work. Render busy fell 71.2% to 50.8%, process cores rose
0.62 to 3.26. These utilization figures do not measure overlap directly.

[Separate Vulkan logger profiles](../../results/2026-12-15-agent/gpu.txt) summed 59.63/50.54 s
of timed GPU operations. Default/host attention 24.02/24.58, dense matmul 14.65/14.53,
expert matmul 12.94/3.51, gated delta plus convolution ~1.60 each, top-k and fused routing
~0.89 each. 80482/76834 logger calls. Fused quantization, launch latency, CPU expert kernels,
physical PCIe throughput, overlap and synchronization were not independently timed. Never add
these GPU times to upload waits. The residual includes CPU work, queueing and other costs.

## Investment decision

Planning estimates below are engineering judgments for prototypes. Fractions refer to different
workloads and overlap. Removal ceilings assume every other cost stays fixed. No standalone
engine or untested speedup is implied.

| Direction | Evidence and practical limit | Investment, memory, risk and cheapest falsification |
|---|---|---|
| Coding protocol | 48% decode in original short control. 1.94× measured from preferring replacements alone, little cold leverage | Days. Keep source versions in client RAM. Test unseen languages, bigger suites and noncanonical answers with a competent patch baseline. Portable, grammar support varies |
| Persistent state | Changed 32K request 3.60 to .79 s. Rare restores on guided appends | Days to weeks. Budget ~70 MiB per Qwen4 state. Try one explicit branch checkpoint with eviction. Require long fresh comparisons. Greatest relevance to recurrent models |
| Expert scheduler | Upload intervals cover ~47% of default cold prefill. CPU substitution saved 8%, much more for small extensions | Weeks. Start with no extra VRAM, calibrate by batch on slower CPUs and smaller cards. Timestamp CPU, transfer and GPU intervals together before attempting overlap. Reject migration if it loses after transition costs |
| Prefill engine | 96.7% of default cold task. Even free attention alone would give roughly 1.27× using logger time | Weeks for a kernel, months for a runtime. Test larger attention tiles with bounded scratch in the fork first. Check spilling and KV capacity across Arc models |
| Verification | 50% decode after guided optimization. Doubling it gives ~1.33× total | Weeks. Existing MTP already costs ~1.2 GiB extra at 32K. Replay real novel outputs against the eight-row boundary before adding draft state. Model-specific acceptance risk |
| Model compiler | Dense GPU multiplies ~13% of cold time, free dense alone ~1.15× | Months. Specialize one shape with existing buffers, require an in-model win. Shape drift and memory duplication threaten portability |
| Native Intel kernels | No isolated native-code opportunity measured. The entire timed GPU share in host prefill was ~48% | Months. Try one spill reproducer with existing scratch. ISA and driver maintenance risk across cards. No justification for an assembler yet |
| New engine | Even eliminating all optimized short prompt processing gives ~1.94× at fixed decode | Multi-quarter. Must retain context and avoid duplicate weights. Demonstrate gains on both phases in one fork layer first. High correctness and portability risk |

**Build the client first.** Pair it with a reversible, per-server threshold experiment. Keep MTP at
three. For cold repositories prioritize avoiding irrelevant context with retrieval quality checks.
For unavoidable prefill, profile host expert execution and attention together. The evidence does
not justify a replacement engine. [Session 5 handoff](../moonshot.md#suggested-session-5-prompt).
