# 31. Plan Qwen4 expert boundaries and batch their Vulkan reads

[Reproduction and raw data](../../results/2026-12-18-s9/NOTES.md). **Research
only; do not deploy.** An opt-in planner executes the existing Qwen4 scheduler
splits and batches two GPU-to-CPU reads at eligible CPU expert boundaries. It
produced identical checked boundary hashes and outputs in the tested cases, and
improved short serial decode in these runs. It has not been validated at full
context or on complete coding tasks. The planner does not yet own block-level
scratch allocation or model-level memory admission.

## What runs

At a compatible allocated graph, the planner recognizes Qwen4 graph markers and
at least one CPU `MUL_MAT_ID` split between non-CPU splits. It caches the order
of activation and host-weight copies for all graph splits. A 20-CPU-layer decode
graph had 42 splits; a 30-layer graph had 62. Existing ggml graph construction,
backend placement, graph allocation, CPU expert math and Vulkan kernels remain in
use. Routing IDs and tensor contents stay dynamic. The normal scheduler remains
the fallback when guards fail; one scheduler copy is required. Reset and split
rebuild invalidate the plan, and graph reuse relies on ggml's existing
allocation-validity checks. Direct buffer mutations outside that contract have
not been tested. The guard recognizes graph structure; it is not a comprehensive
hardware or model identity check.

`GGML_MOONSHOT_PLAN=1` is equivalent preplanning. Mode 2 additionally caches
prefetch write checks and skips repeat waits on one prefetch event. Its counters
showed **zero** prefetch waits in the observed Qwen4 decode, so that wait change
had no opportunity to help. Mode 3 isolates a different specialization on top
of mode 1: it groups eligible expert-boundary activation and route reads into
one Vulkan `get_tensor_n` call. It checks source backend and buffer compatibility,
CPU destination, layout, input flags, and prefetch state; otherwise it falls
back to the original copies. A 47-execution graph logged 940 batched boundaries,
1,880 tensors and 7,730,560 bytes: 20 boundaries and 8,224 bytes per execution.
For an observed block the dependencies are:

```text
Vulkan: mixed activation + top-k route IDs
              | two device-to-host reads, batched in mode 3
CPU:     gate + up expert matmuls -> SwiGLU -> down expert matmul
              | expert output copied to Vulkan
Vulkan:  weighting / reduction -> shared expert and block consumers
```

This is an execution plan for the real cross-device graph region, not a new
complete decoder-block compiler. It neither records reusable Vulkan command
buffers nor independently chooses kernels. Plan preparation logs were typically
10–17 µs at the 42-split decode signature and 19–51 µs in sampled 62-split MTP
graphs. They exclude the preceding graph-marker and boundary scan and the
existing graph construction/allocation. One logged plan was reused 127 times;
shape changes reset and rebuild it. The final plan at teardown is not included
in reset counters, so these are not complete invalidation statistics.

## Performance and correctness

Same experimental binary, Qwen4, 20 CPU expert layers, q8_0 KV, tg128, three
repetitions per cell, generic / mode 1 / mode 3 / mode 3 / mode 1 / generic.
[Raw tables](../../results/2026-12-18-s9/batch-bench.txt):

| Strategy | Two run means, tok/s | Mean of run means | Difference |
|---|---:|---:|---:|
| A: existing | 27.04, 26.20 | 26.62 | reference |
| B: preplanned copies | 27.16, 27.03 | 27.10 | +1.8% vs A |
| C: batched reads | 27.57, 28.13 | 27.85 | +2.8% vs B; +4.6% vs A |

Individual reported standard deviations were 1.67–2.82 tok/s; clock samples
ranged from 750 to 2400 MHz, including loading and idle. B's gain is not
established, and the C comparison needs tighter controls. An earlier mode-2
experiment did not show a convincing improvement.

Reversed local-server tests used identical greedy synthetic prompts, 48 output
tokens, and three MTP drafts where specified. Every output and every reported
per-token top-five probability matched, and draft acceptance matched. For the
14- and 1,196-token prompts, mean serial decode times per pair were 3,250 ms A,
3,256 ms B and 3,102 ms C; MTP3 decode totals were 2,083, 2,073 and 2,042 ms.
Each mean comprises only two runs. This is not a coding-turn benchmark.

At 30 CPU expert layers and 16K configured context, a 10,996-token cold prompt
with MTP3 had mean prompt-plus-decode times of 47.25 s A, 47.42 s B and 47.22 s
C across two runs each. All reported probabilities and text matched; each run
accepted 17 of 35 drafts. The few hundredths of a second difference is not a
credible complete-request gain. One spot sample was 9,500.6 MiB server VRAM and
76°C; it is not a peak. These settings are not the separately maintained
262144-token bounded adaptive configuration.

The final Vulkan backend suite passed **27,432/27,432**, but does not itself
exercise the model-specific guard. An independent preload tracer recorded 340
CPU expert executions for the same 16-token benchmark: activation, route-tensor
and final expert-output hashes, including the first route ID, matched across A,
B and C, with no noncontiguous-hash fallbacks. Hashes are not a proof of exact
byte equality and the probe covers only these tensors and this short signature.
The server output checks cover two short contexts and the 10,996-token prompt;
they check top-five probabilities, not complete logits. MTP rejection occurred
in both short and longer tests. Inkling did not activate the planner in a short
fallback smoke test. Full-context capacity, long-range quality, other
placements, concurrent slots, exhaustive route and speculative rollback cases,
and memory stability remain unverified.

## What costs remain

A preload trace counted whole-process calls, including startup and warmup. In two
runs A made 19,537 Vulkan synchronizations and 13,107 individual tensor copies;
C made 14,397 and 2,827. A's individual copy calls took 865–940 ms total, but C
moves those reads into a batched function that the tracer does **not** time;
that difference is not a measured saving. Vulkan synchronization wall time was
6.40–6.67 s in A and 6.50–6.52 s in C and includes waiting for useful GPU work.
These totals can overlap and cannot be added to kernel durations. Instrumented
versus uninstrumented tg128 means differed by roughly 0.9–1.0%, within the run
spread. A synchronized CPU/GPU timeline, occupancy and cache counters are not
available from this probe.

Finding 30 measured 6.02 ms/token in 20 CPU graphs, including essential expert
computation, and a nominal 35.6 ms/token. Even if that entire interval were
serial and removable, the illustrative Amdahl ceiling would be about 1.20×;
this is neither a measurement of framework overhead nor a prediction. The
present experiment does not establish the total scheduler cost, what fraction
is removable, or a bandwidth/compute breakdown. The existing allocator already
tracks graph lifetimes and backend scratch dependencies; this prototype adds no
independent lifetime planner and does not fix the fit estimator.

## Decision and next step

Continue the hybrid inside llama.cpp: equivalent preplanning has no established
benefit, while batching exposed an actionable scheduling opportunity using an
existing backend capability. It is premature to expand coverage or replace the
runtime based on two short repetitions. The scheduler's per-input synchronous
copy path is a demonstrated limitation for this region; this experiment does
not show a fundamental Vulkan or ggml limitation, or justify a standalone
runtime. A full-context memory admission plan and prompt-processing work remain
larger opportunities for complete coding turns.

Next, validate the batched path at two unseen placements, forward/reverse
context sweeps and 262144 configured context with conservative admission;
compare exact intermediate tensors, full logits, unforced continuations and
MTP rollback. Repeat server replay and real coding tasks with equal work and
quality, add per-queue timestamps and measure batch read time itself. Test the
retained 256×2 dense specialization independently before combining it. Keep
production and the 5376 MiB fit target / 4096 adaptive cap / MTP3 research
configuration unchanged until validated.
