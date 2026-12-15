# 25. Copy long spans selectively. Avoid rewriting unchanged code when possible

2026-12-15 · [Reproduction and limitations](../../results/2026-12-15-turns/NOTES.md) ·
[Request timings and quality](../../results/2026-12-15-turns/requests.csv) ·
[Aggregate checks](../../results/2026-12-15-turns/audit.txt)

**Keep deployed MTP at three. Prioritize prefix reuse and smaller, validated edits.**
On a held-out edit, a stricter copy selector improved cached 32K latency from 4.47 to 3.33 s.
It saved only 1.08 s of a 119 s cold request. Asking for a unique replacement instead of
regenerating the file was a bigger win on the short version, 6.39 to 2.95 s cold and 4.09 to
0.60 s cached. That changes the agent protocol. The experiment does not establish a general 2× speedup.

## What we measured

One A770, i915, Mesa 26.3.1, helper active. Real Qwen4-35B-A3B UD-Q4_K_XL inference on deployed
e22e09ea4, eight threads, q8_0 K/V, 262144 context, batch 2048, microbatch 1024, flash attention,
same expert placement as [finding 24](24-perfect-draft.md). Greedy, reasoning off. Installed serial
and MTP controls, separate server/common instrumentation in a disposable build. No backend patch.
The updated fork independently passed 26744/26744 Vulkan tests. Both installed controls found
the needle twice. No production changes.

The [fixtures](../../results/2026-12-15-turns/fixtures.py) exercise a synthetic dispatch repository.
The first twelve tasks are retry generation, function edit, file rewrite, boundary fix, refactor,
unified diff, property boilerplate, test failure, tool call, conversation, prior response adaptation
and JSON extraction. One request per case per cache state in the deployed sweep. Totals weight each
case once. No observed production task frequencies or tool execution delays. The held-out tasks are
a new interval merger and a snapshot file edit. Deeper prompts add synthetic integration tests.
Shared-prefix requests change the final task. Exact cached repeats are an optimistic reuse control.

### Time per original twelve requests

Seconds summed from [raw responses](../../results/2026-12-15-turns/runs.jsonl.gz).
The first token belongs to prefill. Rates use timed commits divided by server generation time.

| Arm | Prefill | Generate | Other | Wall | Commits | tok/s | Pass |
|---|---:|---:|---:|---:|---:|---:|---:|
| Serial cold | 25.51 | 67.84 | 0.13 | 93.48 | 1752 | 25.82 | 7 |
| MTP cold | 27.27 | 37.53 | 0.15 | 64.94 | 1764 | 47.00 | 7 |
| Lookup or serial cold | 25.41 | 39.37 | 0.24 | 65.03 | 1368 | 34.74 | 7 |
| Lookup or MTP cold | 27.30 | 39.76 | 0.16 | 67.23 | 1764 | 44.36 | 7 |
| Serial cached | 1.21 | 67.89 | 0.07 | 69.17 | 1752 | 25.81 | 7 |
| MTP cached | 1.31 | 37.74 | 0.08 | 39.13 | 1764 | 46.75 | 7 |

MTP spends 42.0%/57.8%/0.2% cold and 3.3%/96.4%/0.2% cached on prefill/generation/other.
For the seven passing tasks alone, MTP spends **15.60 s prefill and 10.81 s decoding** in
26.53 s cold. Free decode would give only 1.69×. Cached, it spends 10.90 of 11.69 s decoding.
The hybrid took 28.13 s cold for those same 519 commits. All seven pass across the four main arms.
The original serial retry output repeats code and hits 768 IDs. Lookup or serial ends at 384.
The function edit lacks a def, rewrite includes a filename comment, diff fails application and
failure response includes prose. These strict failures matter. See [checks](../../results/2026-12-15-turns/quality.py).
A canned follow-up after the cached fix took the two-request total to 5.52/6.28/4.15 s for
serial/MTP/hybrid. All follow-ups failed, with 65/133/65 IDs. No task win claimed.

### Context changes the answer

| Installed MTP request | Reused + new IDs | Prefill s | Decode s | Wall s | Limit with free decode |
|---|---:|---:|---:|---:|---:|
| Snapshot 16K cold | 0 + 16384 | 54.70 | 4.26 | 59.01 | 1.08× |
| Snapshot 32K cold | 0 + 32768 | 114.68 | 4.30 | 118.99 | 1.04× |
| Snapshot 32K cached | 32764 + 4 | 0.115 | 4.35 | 4.47 | 36.6× |
| Merge 32K changed | 31740 + 1028 | 4.05 | 9.76 | 13.81 | 3.41× |
| Tool 32K changed | 31740 + 1028 | 4.03 | 0.52 | 4.56 | 1.13× |

Merge hits its 384-ID cap and fails at both deep settings. It passes at short depth, though
MTP first differs from serial at ID 55. Cold serial snapshot at 32K took 114.68 s including
106.28 s prefill. MTP saved 4.09 s in decode but spent 8.40 s more on prompt processing.
One cold run per arm. Profile this difference before attributing it to the head. At 32K MTP
used 0.69 CPU cores on average and 70.7% render busy cold versus 2.42 cores and 53.7% cached.
Measured clock and floor medians were 2400 MHz. PL2 appeared in 187/1180 samples cold.
Across installed MTP, 312/3821 samples had PL2, none PL1 or thermal. The strict selector saw
one PL1 sample and no thermal flags. Timing is not power-normalized.

## Prediction and selection

[Coverage](../../results/2026-12-15-turns/coverage.csv) counts overlapping starts, including
the first sampled ID. A retrospective search can see another occurrence anywhere. The causal
candidate set requires a matching preceding trigram and already observed continuation.
Only the ideal ranking uses future labels. The real predictor chooses the longest matching
suffix among the latest 64 occurrences, capped at 64 tokens, newest on ties.

| Serial positions with ≥7 matching IDs | Retrospective | Ideal causal selection | Practical |
|---|---:|---:|---:|
| Original 1764 | 1248 | 788 | 774 |
| Passing 526 | 206 | 123 | 118 |
| Copy-oriented 441 | 339 | 316 | 316 |
| Mixed 286 | 104 | 64 | 58 |

263 positions had competing next IDs. The original new task alone provides 400 practical
matches, 6.5% of first-half positions and 97.7% of second-half positions. On the independent
merge task **zero** positions match seven at any depth. Snapshot matches 176/199 short and
182/204 at both depths. Boilerplate also has zero despite near-perfect learned drafting.
Ignoring whitespace in a separate unanchored character search increases seven-ID substring
hits from 18 to 33 on the diff and 6 to 11 on merge. This [diagnostic](../../results/2026-12-15-turns/format.csv)
can merge unrelated identifiers. It does not imply correct token proposals.

The [index](../../results/2026-12-15-turns/span.hpp) links previous occurrences on append.
At 32K the median initial build was 325 µs, update 1 µs, lookup p99 1 µs. The snapshot index
had 2047 keys, 33223 buckets and two int arrays. Logical arrays plus 64-bit bucket pointers
use about 516 KiB before spare capacity, nodes and allocator overhead. Sampled peak server
VRAM/RSS MiB were 12563/21416 serial, 13792/21588 MTP, 13799/21680 strict. No allocator peak.
Validation checked 942 actual context drafts against history. Two non-copy SPAN lines were
missing in the filtered 16K merge log. Server counts still reconcile.

- The basic predictor drafts up to seven after three matches, otherwise serial. On rewrite,
  it reached 71.99 tok/s versus 56.19 ngram-simple and 44.46 ngram-map-k. All failed strict
  preservation. On passing adaptation the same order gave 57.01/47.76/52.61 versus MTP 46.64.
- The first hybrid falls back to MTP below six matched tokens or four available IDs. It tries
  four after 6–9 matches, otherwise up to seven. Cached adaptation passed at 61.14–61.89
  versus instrumented MTP 46.68–47.29 in A–B–B–A. But boilerplate fell from 49.08 to
  36.57 cold. Across all four original hybrid sweeps only 70/256 four-wide blocks fully
  accepted. [Pricing](../../results/2026-12-15-turns/policy.csv) the observed distributions at
  width seven gives 26.4 ms/commit for suffix 6–9 versus 13.6 for 16+, including an assumed
  3 ms per rejection. Original MTP cost 21.3 ms/commit. These are overlapping diagnostics.
- Freeze a stricter threshold at 16 and require seven available IDs. Test on unseen files.
  The selector took 22.94 s versus 24.98 s for two cached short pairs. At 16K and 32K the
  two repeated three-task sets took 27.87/27.79 versus 30.24/29.97 s. The capped merge
  remains in those totals. No material benefit on merge itself. The 32K tool request also
  stayed essentially unchanged. Only the file edit yielded large savings.

| Passing snapshot | Installed cached MTP tok/s | Instrumented MTP range | Strict range | Strict cached wall s |
|---|---:|---:|---:|---:|
| Short | 50.11 | 49.57–49.61 | 65.84–66.18 | 3.11–3.12 |
| 16K | 47.71 | 46.87–47.45 | 64.31–64.57 | 3.26–3.28 |
| 32K | 46.70 | 46.06–46.59 | 63.07–63.59 | 3.32–3.34 |

Every snapshot matched serial tokens at its depth and produced the required file after fence
removal. At 32K MTP already accepted 153/153. The strict selector fully accepted 60/66
copy blocks across three runs. Wider verification and skipping draft work explain why
lookup can help even when learned acceptance is perfect. Cold 32K fell only to 117.90 s.

### What fails in MTP

[Two instrumented short sweeps](../../results/2026-12-15-turns/acceptance.csv) reached
904/928, 870/904 and 836/868 conditional successes. These include two width-two tails.
Of 926 width-three blocks, 24/34/32/836 accepted 0/1/2/3. Drafting averaged 3.23 ms
per proposal, with 872 ms spent drafting the 90 failed blocks including their useful
prefixes. No separate causal marginal rejection time was isolated. Only two failed blocks
had a better practical lookup prefix and none had a seven-token one. Confidence below
0.5 yielded 8/30 correct reached proposals, ≥0.9 yielded 2500/2524. This is a top-ten
sampler score. Stopping requires first paying to obtain it. Space pieces succeeded 538/544,
words 1034/1070, punctuation 682/704, mixed 356/382. The failure explanation had 20
rejections versus two on boilerplate. Too few weak candidates here to prioritize a learned
confidence controller. The deep merge traces merit separate testing on longer valid outputs.

## Verification and investment thresholds

Teacher forcing on the original serial trajectories reached **78.46 tok/s over 1712 commits**.
Eight complete aligned prefixes with matching top IDs reached 77.96 over 784 commits.
The other four had one disagreement each, at new 383, diff 23, failure 25 and tool 2,
with logit gaps 0.385, 1.305, 0.165 and 0.025. The diff changes a hunk length. These
include more than ties. Divergence without rejection shows rollback is unnecessary for
the discrepancy. Different batch shapes, arithmetic and routing remain possible. No first
differing layer identified. Forced timing includes a full logits scan. It is diagnostic.
See [events and methodology](../../results/2026-12-15-turns/NOTES.md).

[Budgets by task, depth and width](../../results/2026-12-15-turns/budgets.csv) use finding
24 costs. For probability p(k) of k accepted, available extra ms/block equals allowed
ms/commit times Σ p(k)(k+1) minus verification and expected rollback. For 32K cached
snapshot at width seven, beating MTP requires mean acceptance above 3.84 with free
drafting. At 1.5× decode it takes 6.26, at 1.5× wall 6.36. Even perfect leaves only
10.58/8.97 ms respectively. Doubling decode or wall needs 93.4/96.1 verified commits/s
before drafting, a deficit of 18.0/20.4 ms per perfect block. Even the short merger
misses 2× wall by 10.6 ms. Finding 24's four-thread slowdown would consume the 1.5×
margin if repeated here. The sampled residency difference is 1229 MiB. Losing placement,
CPU contention and extra prompt work all draw from the same budget. No separate draft
model, displacement sweep, confidence cutoff or 60K run measured.

**The largest observed win came from reducing the requested output.** On the same short
snapshot edit, installed MTP emitted 22 IDs for a JSON replacement versus 199 for the
whole file. Both repetitions produced a unique applicable replacement and the exact file.
Cold wall 2.93–2.97 versus 6.36–6.43 s, cached 0.59–0.60 versus 4.07–4.12 s. Application
and validation ran offline. This single edit cannot establish a representative agent win.
Next build a prefix-stable edit loop with explicit rejection of ambiguous replacements,
fallback, tests and retry accounting. Measure checkpoint restoration and prefill before
buying a new engine or drafter. Keep the strict selector experimental.
