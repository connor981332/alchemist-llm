# Project Moonshot

How fast could a 16 GB Intel Arc A770 run a modern large language model if we
designed the entire inference system specifically for it? A model compiler is
one candidate. We’ll choose the architecture based on measured results.

Research proposal, 2026-12-15. The [roadmap](roadmap.md) tracks active work.
No speedup from the proposed engine has been measured.

## The bet

Can we shorten a complete coding turn by compiling a known model for one 16 GB A770?
Pay preparation costs once. Keep the current llama.cpp fork as the production service,
correctness reference and moving baseline. Start with its Vulkan backend and reuse
its GGUF loader, tokenizer, sampling and server.

Aim for **2× faster representative agent turns** as a research goal. Record cold prompt
processing, cached follow-up turns, time to first token, accepted tokens/s, peak VRAM,
context capacity and total latency separately. Freeze prompts, output lengths, cache
state, sampling settings and model quality for comparisons. Cover both models at 16K
and 32K, then check 60K and the deployed context limits. A kernel win alone cannot
meet the goal. If half a turn is prompt processing, even free decode only reaches 2×.

## First experiment — establish the memory baseline

[Intel's specification](https://www.intel.com/content/www/us/en/products/sku/229151/intel-arc-a770-graphics-16gb/specifications.html)
gives 17.5 Gbit/s per pin × 256 pins ÷ 8 = 560 GB/s. That counts raw transfers.
[Finding 14](findings/14-inkling-fusions-simd16-and-megakernel-measure.md) counts useful weight
bytes per elapsed kernel second. Inkling's Q5_K output has 201024 × 2304 / 256 blocks
of 176 bytes each. Dividing 318,422,016 bytes by 781 µs gives about 408 GB/s.
The [later trace](../results/2026-12-15-a770-repack/perf-inkling-d0.txt) also contains
calls around 781 µs. Neither measurement counts physical DRAM transactions.
Keep 408 as a historical reference. [Finding 23](findings/23-a770-stream.md) measured 420.85 GB/s at tensor size
and 420.25 GB/s at 1 GiB. Use 420 GB/s as an achieved sustained reference.
The in-model output reached 408.36 GB/s. Substituting the best reader would
save only about 23 µs/token. The physical ceiling remains unknown. Preserve
the following protocol for replication. Record power-limit flags and allow
enough warmup to reach stable clocks before comparing shaders.

1. Follow [methodology](methodology.md). Capture sysinfo, build, power state and clocks.
   Record the helper state explicitly because llama-bench does not trigger the server helper.
   Stop competing GPU workloads and restore services afterwards.
2. Adapt the [standalone repack harness](../results/2026-12-15-a770-repack/repack/)
   to read aligned device-local buffers larger than cache. Start at the output tensor
   size and repeat at 1 GiB. Rotate buffers, warm up, use GPU timestamps, consume every
   word in a checked reduction and return only small partial sums. Exclude uploads.
   Sweep independent reads per thread and workgroup size separately. Report median and
   spread over repeated runs and count each input byte once.
3. Compare the best reader with a reader following the Q5_K kernel's access order,
   then the complete projection under matched conditions. Verify outputs. Compare with
   the in-model profile and same-session llama-bench. Keep raw traces and calculation.
4. If the simple reader wins substantially, isolate access order, unpacking and reduction
   costs in turn. If both plateau together, verify clocks, counters where available and
   a second independent implementation before attributing a limit to the driver.
   Hold hardware and workload fixed for any later driver A/B.

### Handoff for the first session

Completed in finding 23. The active handoff is the fourth experiment below.

Use the existing checkout. Inspect local changes first and preserve the planning edits.
Start from `repack.cpp` and `build.sh` in the linked harness. Copy what you need to
a new session directory so the historical experiment remains reproducible. The old
shaders cover Q8_0 and IQ3_XXS. Use the fork's actual Q5_K output path as the reference
for the new test. Check that the compiler keeps the loads in the read-only variants.

Deliver a table with rows for contiguous reads, Q5_K access order, unpacking with
a checked output, and full matrix-vector multiplication. Include useful input bytes,
GPU time, effective GB/s, variability and correctness for each. Document any extra
work needed to prevent compiler elimination. Keep the same-session in-model timing
and llama-bench baseline alongside it. Explain which stage deserves the next experiment
and what remains unresolved. Finish the roadmap's session checklist before moving on.

## Second experiment — perfect drafts

[Finding 24](findings/24-perfect-draft.md) completed the first sweep. Seven perfect
proposals gave 76–78 tok/s on the opening of a single answer at 512, 16K and 32K.
Nine input rows crossed a costly kernel boundary. Extending the dense mat-vec
path by one row nearly doubled width-eight throughput but still lost to seven. Removing drafting cost while
retaining MTP acceptance lengths left only 17–20% decode headroom over MTP.
At 32K, doubling matched MTP leaves about 32 ms for seven perfect proposals and
no reliable spare time when the seventh fails. This moves acceptance by position
and the fraction of a turn spent decoding ahead of engine selection. Preserve
the following protocol for replication.

Use the deployed fork as control and isolate replay instrumentation in a research build.
First match width one against serial outputs including state after a rejected token.
Save token IDs and time blocks after the same prefix, with an untimed warmup.
Run short, 16K and 32K controls interleaved. Finding 23 saw Qwen4 short tg64
at 23.55 ± 3.76 tok/s without the server helper. Log helper state, GPU clocks
and throttle flags separately for each arm. Repeat until differences exceed
the observed noise or report an inconclusive result.

Start with Qwen4 because its [MTP baseline](findings/01-qwen4-hybrid-moe-tuning.md)
already exists. Record a greedy continuation, then replay its token IDs as free,
perfect proposals through the real verification path. Require logits for every position.
Compare with serial greedy decoding including the next token after each block.
Exercise partial rejection and state rollback separately before testing real drafts.

- Compare widths 1, 2, 4, 8 and 16 where supported. Count actual committed tokens
  including any bonus token exactly once. Measure verification, state updates, CPU
  expert time, distinct experts touched and peak memory. Compare against both serial
  and deployed MTP service baselines. Keep the prompt and cache state identical.
- For a block committing C tokens against a baseline of R tokens/s, the time available
  for drafting and other extra work is C/R minus measured block time. Repeat with real
  acceptance traces and rejection costs. Perfect replay is an optimistic bound for
  this path. It cannot establish real speculative throughput.
- If perfect replay cannot beat deployed MTP beyond run variability, profile verification
  before building a drafter. Otherwise test the cheapest real proposal source that fits
  the budget, including reuse of code already present in the prompt.

## Third experiment — useful proposals on real coding turns

[Finding 25](findings/25-coding-turns.md) measured this on synthetic Qwen4 tasks. Copying
after a six-token match lost to deployed MTP on the original suite. Requiring sixteen
and seven available proposals helped a held-out file edit. Cached 32K took 3.33 instead
of 4.47 seconds. Cold prefill alone took 114.68 seconds. Changing the output to one
validated replacement more than halved short cold latency on this edit. Wider verification
alone cannot double these turns at the measured cost. Retain the protocol below.

Freeze paired new-code, patch, repeated-file and tool-output turns. Record uncached and
cached timing, prompt and answer IDs, acceptance lengths, time to first token, memory,
clocks and total wall time. Use serial and deployed MTP controls throughout. Start with
16K and 32K and extend to 60K. Report generation divergences by position. At 16K in
finding 24 even a greedy bonus could differ, so keep matched-prefix and free-running
measurements separate. Compare longest matching spans from context and earlier responses,
with MTP fallback. Charge lookup time. Record coverage and correct-prefix survival
through seven proposals. Test whether avoiding low-confidence blocks beats always-on MTP.

Seek the smallest change that saves time over whole turns. If long matches are rare,
measure how much a cheaper verifier would have to save before designing a draft model
or scheduler. If prompt time dominates, address prefill and prompt reuse first.
Keep physical DRAM traffic, driver behavior and native code generation open questions.

## Fourth experiment — prefix reuse and validated edits

Measure time from receiving a coding task to a passing working tree. Separate inference
from tool, validation and retry time. A minimal replacement can fail when an anchor is
stale or duplicated. A cache hit can disappear when a tool rewrites the start of a prompt.
Both affect the value of a faster decoder. Keep the engine stages below conditional.

[Finding 26](findings/26-agent.md) completed this experiment on synthetic Python packages.
The strongest short result depends on changing the client. With a guided client fixed,
keeping host experts on CPU reduced eight tasks from 48 s to 29 s. At 32K cold, CPU
execution saved only about nine seconds of prefill. Moving a recurrent checkpoint
helped branches and cost extra on cold starts. Keep the default fork as the reference.

## Fifth experiment — generalization and cold repository cost

First establish whether a stronger editing baseline leaves a 2× opportunity. Freeze the
client before choosing a new evaluation set. Measure work avoided through targeted context
selection alongside quality on cross-file dependencies. Investigate scheduling for the
remaining tokens. The compiler stages below stay conditional on these results.

### Suggested Session 5 prompt

> Continue Project Moonshot from finding 26 and results/2026-12-15-agent/NOTES.md.
> Follow AGENTS.md and the roadmap, inspect both trees, preserve research and keep
> production unchanged. Recheck Inkling tg against the b13338 backup. Freeze the guided
> replacement client and compare with a competent existing patch protocol on unseen
> repositories, new code, longer test suites and repeated edits. Separate tested trees
> from reported completions. Cross full and targeted context at 16K/32K/60K with
> retrieval traps and current versus host expert execution. Match prompt IDs for
> inference controls. Trace CPU expert time, GPU work and transfer overlap before
> building an adaptive threshold. Repeat in reversed order, include cold setup and
> long restored-state checks. Complete the Git workflow in AGENTS.md.

## Sixth experiment — useful context under uncertainty

[Finding 27](findings/27-general.md) narrows the target. A stronger patch baseline
left 1.32× on short work. A dependency index saved 1.48× against exploration but
the synthetic trees were sparse. A partial read let the model erase an import
and still pass public tests. Protect file boundaries before optimizing retrieval.

### Suggested Session 6 prompt

> Continue from finding 27 and results/2026-12-15-general/NOTES.md. Follow AGENTS.md,
> preserve both trees and production, and bisect the small b13338 to b13359 Inkling loss.
> Freeze the strongest tested patch and exploration controls before creating blind tasks.
> Compare caller/import indexing plus incremental search against model-directed exploration
> on unfamiliar Python and compiled repositories with dense graphs, generated configuration,
> dynamic imports, stale indexes, consecutive edits and long integration tests.
> Require full reads before whole-file writes. Charge index invalidation, retries and failed
> attempts. Use independent hidden tests and reversed orders. Cross the best client with
> unchanged inference and the per-process CPU policy. Trace transfer and CPU/GPU overlap
> under build contention. Reproduce the 174-token divergence with identical batch boundaries
> and compare logits before recommending persistent state. Report success and cost per
> verified completion separately by workload. Complete the automatic Git workflow.

## Seventh experiment — decode now dominates

[Finding 28](findings/28-realistic.md) moved the question. On real repositories the same requests ran
1.24× faster with an adaptive ubatch and CPU experts for small extensions. Decode did not change and is
now 57% of the time, so even free prefill caps that workload at 2.16×. The repository index made
the median faster but not the results more correct. CPU/GPU lanes lost to batching, and no prefill kernel
exceeds 45% of the time. No engine is justified yet.

### Suggested Session 7 prompt

> Continue from finding 28 and results/2026-12-16-real/NOTES.md. Follow AGENTS.md, preserve
> production and the research branches. First fix the harness defect: an output cut off at the
> token cap must not be resent unchanged, and the wall budget must stop a request in flight.
> Rerun the 21 held-out steps twice for deployed+guided and ubatch+guided, in reversed order.
> Then attack Qwen4 decode, now the larger half: per-token time by op class at 2K/16K/32K with MTP,
> the narrow q8_0 mat-vecs (fork queue 1), dispatch count and barriers (queue 2), and MTP
> verification width. Every decode gain must show up in the identical-work replay. Measure
> one prefill experiment only if it is cheap: attention cost per selected row against an f16 reference.
> Ask the maintainer about deploying the adaptive ubatch. Complete the automatic Git workflow.

## Build in stages

1. **Compile one Inkling layer.** Capture representative inputs, routing and recurrent
   state. Compare identical math with the fork. Choose temporary lifetimes, fusion
   boundaries and synchronization across operators. Check state across all three loop
   passes. [Finding 14](findings/14-inkling-fusions-simd16-and-megakernel-measure.md)
   limits the case for barrier removal alone. Test persistent execution only when it
   also removes measurable work or traffic.
2. **Generate kernels.** Start with exact shapes in Vulkan. Search SIMD widths, tiles,
   load patterns and XMX schedules. Inspect spills and benchmark winners inside the
   layer. Cache choices by hardware, software versions and shape. Measure representative
   XMX shapes before choosing a compiler project.
3. **Compile a model.** Generate a local artifact with losslessly packed weights,
   scratch allocation and schedules for decode, verification and prefill. Keep dynamic
   routing and cache state in a small runtime. Avoid duplicate VRAM copies. The
   [first repack study](findings/22-lean-q8-matvec-fwht-and-repack-measure.md)
   estimated only ~0.7 ms/token for two formats. Defer general repacking until a
   specific consumer demonstrates a larger opportunity.
4. **Extend to Qwen4.** Trace expert locality and dependencies. Compare static placement
   with per-expert placement and concurrent CPU/GPU evaluation. Charge migration,
   synchronization and PCIe traffic to the turn.
5. **Go lower only with a reproducer.** Try a targeted Mesa change before native
   instruction generation. Require a measured runtime or driver bottleneck before
   replacing either. Preserve the working stack as a fallback.

At each stage run Vulkan backend correctness tests for backend changes, compare logits
and state against the reference, then measure kernels, llama-bench and server turns
with same-session baselines. Archive results per the roadmap. Expand a prototype only
when measured time saved can materially affect a turn. Keep useful fork fixes even if
the independent engine stops here.

## Risk register

Risk means spending substantial effort without a maintainable, correct end-to-end win.
Hardware and operating-system hazards are a separate consideration.

| Project | Risk | Main way the investment fails |
|---|---|---|
| Model compiler | High | Specialization wins disappear as shapes, models and upstream kernels change |
| Speculation | High | Verification, expert fan-out and rollback consume the savings |
| Native code generator | Very high | Correct scheduling, register allocation and integration cost more than the few kernels that benefit |
| CPU/GPU expert scheduler | High | Dependencies serialize work or migration outweighs reuse |
| New compressed formats | High | Unpacking costs or quality loss erase bandwidth gains |
| Vulkan runtime replacement | Very high | The time attributed to submission is actually GPU dependency time |
| SYCL rewrite | Extreme | Rebuilding a programming stack leaves the active Vulkan path unchanged |
| xe rewrite | Extreme | Kernel maintenance and system instability arrive before evidence that a driver change helps |

Keep initial work in userspace. Kernel experiments need a recovery plan and a known-good
boot option. Firmware flashing and changes to electrical or thermal limits are outside
this proposal.

### Suggested Session 8 prompt

Continue from finding 29 and results/2026-12-17-decode/NOTES.md. Follow AGENTS.md.
Keep production unchanged and preserve the research branches. Start with the
[bounded configuration](../results/2026-12-17-decode/memory/NOTES.md). Repeat
the guided agent comparison with independent correctness checks. Test an actual
long repository session for retrieval quality and memory reuse. Make fit include
adaptive graph growth before generalizing across models or changing placement.
Keep three drafts. Instrument CPU expert graphs separately from control graphs, then
prototype shape-specific narrow q8_0 dispatch. Run full Vulkan tests, reversed depth
sweeps and identical-work replay before claiming a gain. Measure completed correct
tasks and false completions. Ask before deployment and submit nothing upstream.

## Session 8 decision — build a Qwen4 planner inside llama.cpp

[Finding 30](findings/30-planner.md) recommends D, with B as the first implementation.
Keep the generic path as an executable reference and fallback. Give a model-specific
plan ownership of placement, temporary lifetimes and dependencies for a repeated
decoder block. Reuse ggml-vulkan for dispatch and add specialized kernels only
where the whole block benefits. Keep the validated patch interface independently
replaceable. No deployment decision follows from this choice.

The evidence accumulated in order matters. [23](findings/23-a770-stream.md)
measured 421 GB/s streaming against a 560 GB/s specification. Neither is a
guarantee for scattered expert reads. [24](findings/24-perfect-draft.md)
demonstrated headroom with perfect drafts on short prefixes, with divergence
on longer replay. [25](findings/25-coding-turns.md) and
[26](findings/26-agent.md) showed how avoiding generated text and validation
round trips changes wall time. [27](findings/27-general.md) narrowed that lead
against a stronger patch agent. [28](findings/28-realistic.md) found exact
checkpoints but batch-sensitive output, and large batches beat the two-lane
prototype. [29](findings/29-decode.md) exposed the reserve error and little
value in a fourth draft. This session finds an isolated workgroup win can
disappear in the actual graph.

| Direction | Scheduling and memory | Bandwidth, XMX and fusion | Compatibility, speculation and cost |
|---|---|---|---|
| A. Vulkan backend redesign | Can improve command recording and local allocation. Server fit and cross-device splits still need coordination. | Good place for tiled prefill and local fusions. Generic dispatch lacks future expert placement. | Broad reuse, low integration cost. Retains draft semantics. |
| B. Compiler inside llama.cpp | Can plan static segments and reserve across allowed batch widths. Dynamic routes still need runtime decisions. | Can schedule consumers with producers and select XMX paths for suitable shapes. | Existing loader, cache and MTP. Model-specific plans need guards against graph changes. |
| C. Separate runtime | Full control over queues, residency and memory lifetimes. No measured advantage from independence yet. | Same hardware limits. Would need its own fusion selection and tuning. | Highest maintenance risk for KV, rollback, new models, numerics and serving. |
| D. Hybrid | B owns the repeated region and fit contract. Fall back outside validated signatures. | Reuse A kernels and test selected fusions in context. Avoid duplicate buffers at boundaries. | Moderate integration cost, with explicit parity tests at each boundary. Preserve three drafts and generic serving. |

The present fit abstraction demonstrably misses post-reservation growth. Isolated
kernel selection also fails to predict the best in-graph choice. CPU expert time
is material, but a split timer cannot establish that scheduling caused it.
There is no evidence here that a new API, more XMX use in one-row decode or
a standalone runtime would remove that time. XMX utilization was not measured.
The [Session 9 experiment](findings/30-planner.md#session-9) tests whether a
different schedule inside the existing runtime buys enough to expand it.


## Session 9 assessment — keep the hybrid, validate transfer batching

[Finding 31](findings/31-expert-boundary-plan.md) implements an opt-in Qwen4
cross-device schedule within the existing ggml scheduler. Equivalent preplanned
copies did not produce a reliable gain. A separate mode batches activation and
route transfers into the CPU expert boundary using Vulkan's existing multi-read
capability; short serial decode improved in a noisy comparison, while a
10,996-token MTP request showed no convincing total-time gain. The tested CPU
expert boundary hashes, top-five probabilities, continuations and observed draft
acceptance matched. These checks do not establish full-logit or full-context
correctness.

Direction D remains the working choice: keep llama.cpp as compatibility and
correctness infrastructure, with targeted scheduler and Vulkan changes. The
per-input transfer path can be improved without proving that ggml or Vulkan must
be replaced. The present measurements do not justify a standalone runtime or
establish the total removable framework cost. The planner uses ggml's existing
lifetime allocator and does not yet perform safe model-level admission; keep
the manual bounded configuration. Focus next on validated long-context prompt
processing and complete coding turns, while testing transfer batching across
new placements, signatures, rollback paths and memory limits.

### Suggested Session 10 prompt

Continue Project Moonshot from finding 31 and the Session 9 archive. Preserve
production and the bounded adaptive configuration. First investigate the b13679
Inkling regression and restore its fusion coverage, then rebase and validate
the experimental planner before testing mode 3's batched Qwen4 CPU expert boundary
against generic execution at two unseen placements, forward and reverse context
depths, MTP rejection/rollback, complete logits and selected exact intermediate
tensors. Safely validate full configured context and desktop headroom before
changing admission. Measure per-queue and host critical paths with tracing
overhead, then repeat identical-work server replay and independent coding-task
checks. Compare the retained dense specialization separately before combining it.
Use the results to decide whether to expand the planner or focus instead on
prompt-processing and memory admission. Preserve reproducible patches, raw
data, findings, and the automatic repository workflow; do not deploy or submit
upstream without approval.

### Upstream change since the Session 9 measurements

On December 23 the isolated b13679 integration passed backend tests but reduced
Inkling serial decode from 40.27 to 26.52 tok/s; generated epilogues recovered
30.74. The research branch therefore remains at b13465. Upstream includes
Vulkan command-buffer reuse and fused MoE kernels, among other changes, and the
old Inkling fusion labels disappeared in an intrusive trace. The upstream commits
were not isolated individually. Reconcile the performance loss and establish
matched controls before expanding or deploying any result. See [the continuation notes](../results/2026-12-23-s9-resume/NOTES.md).

## Session 10 reassessment — the schedule is the limit, not Vulkan

[Finding 32](findings/32-pinned-offload.md) resolves the regression above and tests the Session 9 planner.

**How far the existing backend goes.** Every gain this session was a targeted change or a setting: matchers for the new graph (+3.2% Inkling),
command-buffer replay from upstream (Qwen4 -5% ms/token), one submission per CPU boundary (-5 to -6% serial), pinned weights with a
lower threshold (-6% per turn). Nothing here needed a new engine, and upstream now does the persistent execution that was one
argument for one.

**Removable with targeted changes.** Upload path, offload threshold, boundary submissions, fusion coverage, scheduler memory estimates.
Mostly done. Backend scratch accounting is next.

**Needs a specialized scheduler.** The CPU and GPU take turns on whole layers, so the GPU is busy 57-69% of a serial Qwen4 token.
Splitting *within* a layer, hot experts on the GPU and misses on the CPU at the same time, needs a lookup inside the graph and a
partial-result merge that ggml's split model does not express. This is the next investment. It can live inside llama.cpp.

**Would need a compiler.** Whole-layer kernels to remove the wait between small dispatches. Replay removed the recording cost and left the
rest, so the case is narrower than in session 8. Not supported by evidence yet.

**Assumptions corrected.** The 1024-token threshold belonged to mmap'd weights. The planner's value was the batching. Isolated prompt
gains (+27%) were worth 1.4% per turn until the threshold moved, because most agent prompts are a few hundred tokens.
