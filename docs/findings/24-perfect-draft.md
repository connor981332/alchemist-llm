# 24. Qwen4 verification on A770 • the eight-row boundary

[Session notes and reproduction](../../results/2026-12-15-perfect/NOTES.md) ·
[All timings, ratios, memory and budgets](../../results/2026-12-15-perfect/summary.csv) ·
[Kernel groups](../../results/2026-12-15-perfect/profile.csv) ·
[Routing](../../results/2026-12-15-perfect/routes.csv)

**Seven free proposals gave 75.7–77.6 tok/s on an exactly matched answer prefix. Replaying the deployed drafter’s acceptance lengths for free gave only 35.1–36.6.** The first number measures an opportunity. The second explains why simply speeding up MTP is unlikely to halve coding-turn latency.

## Matched scaling curve

Median generated tokens/s from server timings. The instrumented production revision runs the deployed MTP configuration. Width seven, serial and MTP all emit the same 25 IDs. To avoid the 16K disagreement described below, smaller comparison windows end at a complete block within the first 24 timed commits. The last column includes sampling and host overhead.

| Configuration | Timed commits | 512 | 16384 | 32768 | 32K ms/block |
|---|---:|---:|---:|---:|---:|
| Serial | 24 | 25.67 | 24.31 | 23.79 | 42.0 |
| MTP max 3 | 24 | 30.80 | 29.93 | 29.52 | 81.3 |
| Free, MTP lengths | 24 | 36.55 | 35.14 | 35.27 | 68.0 |
| Perfect 1 | 24 | 38.93 | 36.55 | 36.28 | 55.1 |
| Perfect 2 | 24 | 50.74 | 50.00 | 49.64 | 60.4 |
| Perfect 3 | 24 | 59.40 | 56.59 | 56.75 | 70.5 |
| Perfect 4 | 20 | 62.48 | 59.52 | 60.11 | 83.2 |
| **Perfect 7** | **24** | **77.61** | **75.74** | **77.20** | **103.6** |
| Perfect 8 | 18 | 31.05 | 29.44 | 29.22 | 308.0 |
| Perfect 16 | 17 | 52.01 | 48.78 | 48.12 | 353.3 |

Width seven spans 75.83–78.49, 75.57–76.52 and 75.00–79.03 across repetitions. That is 3.02/3.12/3.25× serial and 2.52/2.53/2.62× MTP by median. It is the best width tested on the existing path. Each width-16 trial has just one block. The longer initial replay confirms the broad shape. These short experiments do not bound every continuation or explain how often an agent can exploit this speed.

At 32K the width-seven block took 100.9 ms in synchronized target decode, with 103.6 ms per eight commits overall. The render engine was busy about 53% of the time and process CPU time totaled about 302 core-ms/block. Sampled clocks and floor had medians of 2400 MHz. No PL1, PL2 or thermal flags were sampled during these matched width-seven decode intervals. This is a substantial CPU workload. A CPU drafter must pay for contention.

## What the experiment means

One A770, i915, Mesa 26.3.1, 13900K. Qwen4-35B-A3B UD-Q4_K_XL, deployed fork e22e09ea4, a 262144-token context with q8_0 K and V in one sequence, flash attention, eight threads, batch 2048, microbatch 1024. Deployed MTP auto-fit selected 42 layers with 30 overflowing, GATE. We reproduced its target placement explicitly elsewhere. Layer 12 down is on CPU, as are routed experts in 13–39. Loading the additional MTP head changes the model allocation. The target GPU buffer is 8179 MiB, 8218 with MTP.

The request asks for a Python TTL/LRU cache and tests after repeated reference code. Greedy, effort off. The samples cover the **opening** of one answer, including its docstring. There is no basis for extrapolating its acceptance rate to entire coding turns. Verify the recorded serial continuation through the server's own target batch, greedy sampler, sequence removal and recurrent replay. Only proposal generation and its bookkeeping are bypassed. Keep the previous sampled token and every proposal as inputs with logits. A width W block therefore has W+1 rows and commits accepted proposals plus exactly one target correction or bonus. The first emitted token belongs to prefill. Server generation time covers N−1 commits. We exclude warmups and profiling and use medians of three requests. Cold shader compilation can affect the first trial.

### Correctness and controls

- Three 103-token installed serial runs per depth agreed. Installed MTP at maximum three proposals first differed at zero-based positions 38, 28 and 100. The first short MTP controls overlapped a build. Use the separate, matched short-output controls for comparisons.
- The initial replay sweep used complete blocks up to 34 commits. At 512 and 32K, width seven returned the same 33 IDs as serial, at 80.39 and 75.95 tok/s. At 16K, widths 1–7 changed token 28. Width 7 preferred ID 29174 over 854 by 0.135 logits, width 4 by 0.330, width 2 by 0.552. At width one the change was a bonus, also present with forced rejection. Width zero and width 16 preserved the serial token. This is consistent with batch-dependent arithmetic or routing. The first differing operation is unknown. Subsequent mismatches can be large once histories differ. The observed 59.71 tok/s at 16K width seven includes rejections and cannot be treated as perfect.
- Depths were grouped for checkpoint reuse. Widths ran forward, backward and forward, with serial checks in the research server. Separate server processes prevent complete interleaving. The GPU helper was active. Clock and throttle samples in the CSV refer to decode. A 100 ms sample interval misses brief events.

## Where the time goes

The diagnostic run forces synchronization on each scheduler split and enables Vulkan timestamps. Its times are inflated. Compare categories within this run. Times below are mean ms per short block. CPU includes all CPU splits. Prep covers input handling, copies and dependency waits. Sync is additional explicit waiting. Neither column isolates physical PCIe time. GPU groups are nested within the Vulkan backend call.

| Width | CPU | Prep + sync | Dense except narrow/output | 260-row | Output | GPU experts | Flash attn | Delta + conv | Unique experts/layer |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 15.8 | 6.7 | 10.7 | 4.1 | 1.4 | 1.3 | 1.1 | 0.7 | 12.8 |
| 2 | 19.3 | 6.6 | 11.4 | 4.1 | 1.5 | 1.6 | 1.2 | 0.8 | 16.5 |
| 3 | 23.1 | 6.7 | 13.1 | 4.9 | 1.9 | 1.8 | 1.3 | 0.9 | 19.9 |
| 4 | 26.5 | 6.8 | 17.7 | 9.0 | 2.0 | 2.1 | 1.6 | 0.9 | 23.4 |
| 7 | 42.0 | 7.0 | 20.4 | 9.3 | 2.3 | 3.1 | 1.8 | 0.9 | 31.5 |
| 8 | 47.9 | 7.4 | 99.4 | 76.7 | 16.0 | 19.7 | 9.2 | 1.1 | 34.6 |
| 16 | 78.7 | 7.6 | 102.7 | 78.1 | 9.1 | 22.2 | 8.2 | 1.4 | 50.2 |

At width 7, 64 expert selections per layer hit 31.5 distinct experts on average. At width 16, 136 hit 50.2. That is an opportunity for grouped computation. Repeated IDs do not establish actual cache hits or DRAM bytes saved. A separate top-k callback captured all 40 layers. The initial post-split readback encountered reused storage and was discarded.

The switch from eight to nine rows changes dense MUL_MAT_VEC to MUL_MAT and also changes the routed path. The logger reports 2258 versus 2268 dispatches and 60 scheduler splits in both cases. The dense time jump dwarfs the increase in CPU work. SET_ROWS stays around 0.3 ms. This does not isolate all KV traffic, driver submission, or the recurrent cost embedded in the next graph. No physical bandwidth or compiler-spill measurement here distinguishes competing causes within a shader.

Changing only the routed threshold from 8 to 17 rows passed 26717/26717 backend tests. Matched short runs at widths 7/8/16 changed from 80.26/32.12/53.30 to 79.24/33.76/56.08 tok/s. All IDs matched. The width-seven ranges overlap. This change alone leaves the best width unchanged.

**The dense threshold was the larger lever.** Increasing only `mul_mat_vec_max_cols` from eight to nine, with the routed threshold back at eight, passed a separate 26717/26717 tests including a nine-column q8_0 case. At width eight the synchronized decode median fell from 272.54 to 137.08 ms and throughput rose from 32.12 (31.38–32.48) to 63.36 (63.00–64.08) tok/s. Widths seven and 16 reached 82.16 and 52.15, within or overlapping control ranges. All generated IDs matched. These were separate processes, without a reverse-order repeat across builds. This supports a kernel selection problem and gives a small reproducible fork experiment. It does not improve the winning production width or the four-row MTP path. Combined changes, broader thresholds and other hardware remain untested.

Four threads instead of eight reduced short width-seven throughput from 80.26 to 67.95 tok/s. Disabling cooperative matrices gave 80.83 at seven and 31.44 at eight. Neither experiment identifies a driver fault. These runs used the longer short-context replay and all IDs matched.

## What a real drafter can spend

For a window with N timed commits, K target evaluations and measured generation time T ms, the average available **additional** time per evaluation at target rate R is (1000 N / R − T) / K. This includes any new synchronization, contention, cache movement and rollback work beyond what replay already paid. Use the entire window including shortened tails. Negative values mean even free proposals miss the target. See [all depths and both target definitions](../../results/2026-12-15-perfect/budgets.csv).

| 32K case | Beat serial, ms | Beat MTP | 1.5× MTP | 2× MTP |
|---|---:|---:|---:|---:|
| Perfect 1 | 29.0 | 12.6 | −10.0 | −21.2 |
| Perfect 2 | 65.7 | 41.2 | 7.3 | −9.6 |
| Perfect 3 | 97.7 | 65.0 | 19.9 | −2.7 |
| Perfect 4 | 127.0 | 86.2 | 29.7 | 1.5 |
| Perfect 7 | 232.7 | 167.4 | 77.0 | 31.9 |
| Perfect 8 | 70.3 | −3.2 | −55.8 | −155.6 |
| Perfect 16 | 361.4 | 222.6 | 30.7 | −65.3 |
| Reject proposal 4 of 7 | 68.4 | 35.8 | −9.4 | −32.0 |
| Reject proposal 7 of 7 | 150.3 | 101.4 | 33.6 | −0.3 |
| Actual MTP length sequence | 32.9 | 13.3 | −13.8 | −27.4 |

For seven perfect proposals across depths, beating 1.5× **serial** leaves 105–121 ms and 2× serial leaves 53–65 ms. A stricter comparison against the 103-token installed 32K MTP rate of 36.31 tok/s leaves only about 6.5 ms to double it at our 103.6 ms block cost. That sensitivity check compares different lengths and divergent outputs. It illustrates the danger of treating any one MTP baseline as universal.

Peak sampled server VRAM at 32K was 12564 MiB serial, 13793 MTP and 12460 for width seven. RSS was 20911, 21027 and 21142 MiB. Matching MTP residency would leave approximately 1260/1300/1333 MiB for the drafter across depths, including its cache and scratch. This is a planning allowance. Allocator peaks and actual fit with an additional model are untested. Time alone cannot set a memory limit.

### What rejection costs

The harness replaces the chosen proposal with a known wrong ID. Normal sampling supplies the correction. The server trims the sequence and Qwen4 replays retained recurrent inputs in the next graph. The target uses a 16-position rollback window (91.64 MiB recurrent allocation versus 69.81 for deployed MTP). The explicit removal call alone understates the cost. At 32K after the first block, five-row decode took 77.60 ms without rejection and 78.81/80.16/81.35 with rejection at positions 1/2/4. Median removal took 7 versus 10 µs. The differences include different routing and positions. They cannot isolate recurrent replay to microsecond accuracy. See [full-size blocks](../../results/2026-12-15-perfect/rollback.csv).

At width four those rejections gave 12.60/24.88/46.76 tok/s versus 60.11 perfect. At seven, rejecting the fourth gave 40.10 and rejecting the seventh gave 58.89. Each fixed rejection pattern ran once per depth. The short common-prefix checks reproduced subsequent serial IDs including repeated first-position rejection at width one. This tests observable behavior through the measured horizon, without proving bitwise equality of hidden states.

For the 25-ID controls MTP accepted 14 of 27 proposals at each depth. The order differed. At 32K the nine blocks committed 3,1,4,1,1,1,4,4,4 followed by one serial token. Replaying those lengths with a controlled wrong token reproduced the commits. It does not reproduce the rejected token embeddings or MTP head operations. The saving from eliminating drafting and related differences was about 13 ms per target evaluation. Even perfect removal of that overhead gave only 1.19× MTP.

## Decision

- Keep deployed MTP at three. On the short matched task, seven actual MTP proposals accepted 16/51 and yielded 24.44 tok/s versus 30.80. Three-token prompt lookup with maximum seven accepted 0/14 per 103-token run and reached 24.04. That task called for new code. Test edit reuse separately.
- A separate [needle control](../../results/2026-12-15-perfect/check.jsonl) found the needle in all four 96-token outputs. Installed serial generated 25.6–26.2 tok/s and MTP 38.1–38.6, with total request times 6.4–6.7 versus 5.5–5.7 seconds. Cold prompt time matters. Even a 2.6× decode gain needs about 81% of the original turn spent decoding to double total speed if other costs stay fixed.
- Build a trace-driven proposal selector next. Capture edits, new code and repeated tool output with realistic cache reuse, acceptance by position and wall time. Try longest exact matching spans in the prompt and previous responses, falling back to MTP when matches are weak. Cap verification at seven initially. Compare with MTP alone on identical turns. A lightweight independent drafter deserves a trial only if it fits the measured memory and acceptance budgets. CPU drafting competes with CPU experts. Measure overlap before relying on it. Trees add rows and state branches across an expensive kernel boundary. Defer trees, a replacement verifier and a new engine until a trace shows enough high-acceptance opportunities or a clear benefit from cheaper verification.
