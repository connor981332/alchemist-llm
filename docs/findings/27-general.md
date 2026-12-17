# 27. Check the imports before shrinking the prompt

**No representative 2× yet.** On ten unseen short tasks in both orders, a grammar-constrained
patch client with explicit testing on the deployed server took 115.81 s. The frozen guided
client with automatic testing and CPU execution of host experts took 87.69 s. Both finished
20/20, a **1.32×** gain. On three sequences of related edits in both orders the same comparison
was 85.95 to 54.23 s, **1.58×**, 18/18 each. The largest cold win came from choosing files.
Sending five entire synthetic repositories twice cost 521.99 s versus 36.21 s with a caller
and import index. Simply letting the model explore from a directory list took 53.64 s.

[Reproduction and source](../../results/2026-12-15-general/NOTES.md) •
[aggregate counts](../../results/2026-12-15-general/aggregate.txt) •
[per-run timings](../../results/2026-12-15-general/report.txt) •
[replay](../../results/2026-12-15-general/replay.txt)

All 330 recorded trees replayed in isolation. Of 316 reported completions, 312 passed
hidden checks. The four false reports were two SQL and two shipping attempts.
These counts include controls and repeated cases. They are an audit, not a benchmark score.

## Count every attempt

Qwen4, MTP three, effort off, A770 and i9-13900K. We pinned the session 4 client
before writing fixtures. Tasks included refunds, crate rounding, a repetitive tariff grid,
API migration, two new modules, SQL grouping, configuration, whitespace normalization
and shared mutable state. Separate public and hidden tests rejected all starting trees
and accepted reference implementations. Success requires both a completion report and
a passing final tree. The clock includes all failed attempts, validation and tool calls.
Each row repeats the same ten cases twice except the historical format. Threshold 32
is the deployed default, 2048 keeps host experts on CPU here. No production settings changed.

| Client | Threshold | Passed / attempts | Total s | s / success | Requests |
|---|---:|---:|---:|---:|---:|
| Whole file, grammar | 32 | 10/10 | 102.80 | 10.28 | 35 |
| Patch, explicit test and done | 32 | 18/20 | 141.80 | 7.88 | 82 |
| Same | 2048 | 18/20 | 93.93 | 5.22 | 86 |
| Patch, automatic tests only | 32 | 16/20 | 129.30 | 8.08 | 78 |
| Same | 2048 | 16/20 | 103.10 | 6.44 | 78 |
| Patch, grammar and explicit test | 32 | 20/20 | 115.81 | 5.79 | 52 |
| Same | 2048 | 18/20 | 94.36 | 5.24 | 52 |
| Frozen guided, automatic tests | 32 | 18/20 | 160.69 | 8.93 | 38 |
| Same | 2048 | 20/20 | 87.69 | 4.38 | 32 |

The original patch comparison gives **1.51×** with just the inference setting and **1.80×**
combined per success. Adding grammar as a stronger control after observing malformed calls
reduces that combined lead. Changing only execution with the grammar and explicit test
lost two SQL cases despite 20 reports. Changing execution with the guided client fixed
gives 2.04× per success, sensitive to one creation task. Guided stock median was 3.92 s
but one failed unique implementation cost 43.7 s. Strong baseline p50/p90 were 4.38–4.39 /
6.92–7.02 s versus 2.70–2.71 / 7.28–7.31 s combined. The tail did not improve. Outputs
can change with execution policy. No workload weighting or claim about external agents.

Short patch versus combined runs sampled 2400 MHz median, 51–52% versus 46% render,
1.6 versus 2.9 CPU cores and 13,657 versus 13,658 MiB resident local memory. Peak RSS
reached 24,891 MiB across those cells. PL2 flagged intermittently, no PL1 or thermal
samples in those cells. See raw samples for variable clocks.

## Context buys speed only if dependencies survive

Five tasks × two orders with 90 distractor modules, same guided host configuration.
Full 10/10 in 521.99 s (14 requests), directory list 10/10 in 53.64 (20), all symbols
plus matching source 10/10 in 255.05 (16), exact symbol/path and tests 10/10 in 43.51
(24), persistent caller/import lookup 10/10 in 36.21 (18), definition spans 8/10 in
43.77 (28). The first persistent parse of 94 distinct sources took 3.65 ms, including
writing a 30,876-byte cache. Warm caller lookup median load/index 0.276 ms and selection
0.067 ms. Spans hid the imported width. The model rewrote live shipping to divide by
10 like the decoy. Thirteen items cost two crates under both rules, so the public test
passed. Hidden tests across 1,000 quantities caught the error twice. Include imports
and restrict whole-file writes after partial reads.

One configurable validity check, with the same five relevant files among increasingly
many independent helpers, all 24 attempts passed. Each pair is cold / warm seconds.
Warm means replaying the original goal, not a new requirement. Order was full then graph.

| Approximate depth | Deployed patch full | Deployed patch graph | Guided CPU full | Guided CPU graph |
|---|---:|---:|---:|---:|
| 16K | 58.88 / 4.06 | 6.41 / 4.00 | 50.85 / 1.04 | 2.10 / 0.89 |
| 32K | 117.33 / 2.24 | 6.54 / 4.00 | 108.47 / 2.35 | 2.25 / 0.88 |
| 60K | 229.62 / 4.32 | 6.78 / 4.07 | 211.66 / 2.34 | 2.42 / 0.92 |

At 60K guided cold, graph selection reduced evaluated prompt tokens from 63,720 to 284
and prompt time from 210.06 to 1.14 s. A hypothetical doubling of full prefill alone
would leave about 107 s. At warm 32K the deployed patch client actually lost time with
retrieval due to another request. These are deliberately sparse repositories. We have
no estimate of how often such sparsity holds in real work. The follow-up chains contain
three consecutive changes to a tariff API, repeated under different names and rates.
Python and embedded SQL, small tests and synthetic distractions leave compiled projects,
long builds and genuinely open-ended investigation unproven.

## Where to run experts

[Threshold table](../../results/2026-12-15-general/tables.txt) and
[matched prompts and resources](../../results/2026-12-15-general/metrics.txt).
Separate instrumented e22e09ea4, fixed placement. Ascending then descending thresholds
32 through 2048. For 36 appended tokens, 32 took 1251/1249 ms and 2048 took 470/470 ms.
The first 32 run requested 3.934 GB of uploads in 803 ms of API calls.
[Upload ranges](../../results/2026-12-15-general/routing.txt) covered 38–102 indices per tensor
(median 61 across 85 tensors, 4058 calls), versus median 235 on the cold request.
Split preparation including waits fell from 1090 to 214 ms while CPU splits containing routed matmuls rose
from 24 to 121 ms. At 1024 appended tokens the comparison narrowed to 3153/3159 versus
2940/3091 ms. At 2048 cold, 6341/6226 versus 5498/5508 ms. No robust switch back to
offload in the standard sweep. A 512 microbatch raised host cold time to 6945 ms.

At four threads, CPU/transfer took 2209/2415 ms at 512 and 3058/2855 at 768.
Pinned to eight efficiency cores the same comparisons were 3408/3480 and 4784/4019.
Eight performance cores still favored CPU at 1024 (2832/3152). Affinity applies to
the entire server. This motivates [policy.sh](../../results/2026-12-15-general/policy.sh),
a launch-time selection for these worker profiles. The scheduler applies the threshold
per operation. No live weight migration or learning. Test the profile locally before use.

At threshold 512 with four threads, 36-token appends took 554–560 ms, 1024 took
3165–3166 ms. With efficiency affinity those numbers were 718–719 and 4299–4302 ms.
For eight workers, keeping threshold 2048 and pinning performance cores reduced the
guided suite from 43.93/43.74 to 41.92/41.88 s (ABBA, all passed). This final tuning
used the same tasks. The 1.32× primary result excludes it. Avoid changing global affinity.

Independent installed bench_server needles passed at 8,929 and 59,218 tokens. Threshold
32 to 2048 gave 298.0 to 332.7 and 285.4 to 307.7 prompt tok/s respectively. Deep wall
210.7 to 195.4 s. Single order. Keep the existing deployment as control.

## Remaining prefill and state

16K cold with host experts, serial/MTP/MTP/serial prompt seconds 45.54/50.30/49.91/46.34.
Draft intervals 2.26/2.29 s. CPU splits containing experts consumed 25.93/25.45 s during
the MTP requests including eight output tokens. [Separate GPU profile](../../results/2026-12-15-general/gpu.txt)
logged 22.00 s including 9.41 attention, 7.23 dense, 1.78 routed, 0.61 gated delta,
0.19 convolution and 0.26 top-k. Do not add overlapping host and GPU clocks.
The logger did not isolate dequantization. Upload requests are not wire bytes. Device
readback, queue idle, actual overlap, per-expert activity, VRAM pressure and competing CPU
load remain unresolved. Avoiding only the measured draft intervals could save about 5%
of cold time before catch-up. Serial controls do not demonstrate safe lazy MTP startup.

4K repeated prompts matched eight output IDs. Stock repeat processed four tokens in
115 ms, append three in 101 ms. After four forks the paired MTP restore processed 1027
tokens in 3.17 s including a 6.89 ms restore versus 4095 tokens in 11.80 s fresh.
Whole requests took 7.99 versus 16.10 s but outputs diverged after 174 matching IDs.
Serial diverged after 223. Both fresh/fresh pairs matched. Moving the tail to 128
also diverged after 203. With one or zero checkpoints the branch recomputed all 4095
tokens and matched fresh. This does not distinguish batch rounding from corrupt state.
Keep explicit persistent branching experimental until matched-boundary logit checks.
**Update (finding 28):** restore is bitwise exact; the divergence comes from different batch cuts, reproduced on the CPU backend.
The snapshot prompt used here is degenerate (205 distinct ids). On ordinary code two cuts agree on 0.99 of tokens.
Long sessions, tool-specific checkpoint placement and semantic equivalence remain open.

## Investment order

These limits describe measured slices, not projected end-to-end wins. Effort is relative.
Unknown incremental memory means no prototype has established a budget.

| Direction | Evidence or conditional ceiling | Effort, memory and risk | Smallest decisive experiment |
|---|---|---|---|
| Repository index | 1.48× over exploration on five sparse cases | Low, tens of KB here, missing edges | Blind dynamic imports, stale caches and dense dependencies |
| Agent and protocol | 1.32× combined on ten short cases | Low, existing context, false completion | Randomize one grammar and automatic testing on new tasks with immutable integration tests |
| CPU/GPU scheduler | Crossover changes with available cores | Medium, existing buffers, contention | Correlate copy events and CPU timestamps during a controlled competing build |
| Persistent server | About 8 s saved on one fork with divergent output | Medium, checkpoint pool, state drift | Match evaluation boundaries and compare logits at the first changed token |
| Specialized prefill | Even free prefill leaves all edit and validation work | High, scratch plus weights, layout transitions | Time one 16K block with host experts and attention overlapped |
| Model compiler and Vulkan | Attention 43% of logged GPU time, dense 33% | High, shared memory limits and spills | Compare one tiled attention implementation including conversion costs |
| Speculative verification | Perfect proposals in finding 24 remain an upper bound | High, draft state and wasted work | Charge deferred draft catch-up on complete long turns |
| Native machine code | No demonstrated advantage over Vulkan here | Very high, register and driver constraints | Inspect generated ISA for one measured spill before a microkernel |
| Whole engine | No measured incremental ceiling | Very high, second weight/KV footprint and model compatibility | Require a faster block with matching outputs before replacing a backend |

**Next investment:** a dependency-aware coding client with an exploration fallback.
Keep the CPU threshold as a reversible per-process experiment, MTP at three and production
unchanged. Prioritize hidden correctness failures and restored-state equivalence ahead of
a compiler or new engine.
