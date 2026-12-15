# Moonshot 3 • coding turns on Qwen4

[Finding 25](../../docs/findings/25-coding-turns.md) explains the results. All code examples and conversations here are synthetic. The machine was running i915 with the existing GPU helper active and both model services inactive. No driver, limit or deployment changes.

## Source and reproduction

Fetched upstream tags and rebased alchemist from b13326 to b13338 (901d3e0c7) after retaining alchemist-b13326-backup. No ggml-vulkan commits in this interval. d316259b1 shares compute buffers between draft and target, so keep the new release separate from the deployment comparison. No relevant upgrade in pacman -Qu against local databases. Rebuilt llama-server, llama-bench and test-backend-ops in the fork Release Vulkan tree. Ran test-backend-ops -b Vulkan0 (26744/26744, backend.gz, ANSI removed), then maintain.sh. Installed/rebuilt/rebuilt/installed tg128 in abba.txt. No clear regression. The helper only engages for servers. The separate roadmap tg64 controls use -ncmoe 20, refreshed GGUF counts via Session 2 bytes.sh, and historical profile shapes. Include Inkling's loop controller in roadmap totals.

For another run copy the scripts and header into a new sibling results directory, leaving the prior perfect directory in place. Start from an unused private /tmp/ms25 and free local port 18924. Check the helper, power state and other GPU clients before starting. Run from the new directory. Existing prompt files can be copied to freeze exact inputs. Regenerate serial references for a new target. The script appends to the gzip stream. Do not concatenate different experiments without labelling them.

```bash
set -e
mkdir -m700 /tmp/ms25
mkdir /tmp/ms25/src
here=$PWD
git -C "$HOME/Work/llama.cpp" archive e22e09ea4 | tar xf - -C /tmp/ms25/src
cd /tmp/ms25/src
python "$here/instrument.py"
cmake -G Ninja -B build -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DLLAMA_BUILD_MTMD=OFF -DLLAMA_BUILD_UI=OFF
cmake --build build -j12 --target llama-server
cd "$here"
for mode in serial mtp hybrid span forced lookup map pair; do bash series.sh "$mode" 0; done
for mode in serial mtp gate; do bash series.sh "$mode" 1 16384 32768; done
bash series.sh protocol 2
python quality.py >quality.txt
python validate.py >validation.txt
python oracle.py
python whitespace.py
python policy.py
python summarize.py >summary.txt
python audit.py >audit.txt
```

The deployment binaries must still be e22e09ea4. series.sh reuses the Session 2 launch flags and the same explicit placement for non-MTP. MTP uses production auto-fit. GPU model buffers were 8179 and 8218 MiB. The isolated patch changes server/common code only. Greedy, one slot, no shifts, text only. Do not expose this diagnostic server to clients. The harness uses /apply-template with effort off, token IDs through streaming /completion, seed 42 and task-specific generation limits. bench_server.py runs an additional chat needle check after the installed controls. The 96-token warmup per process is excluded, as are per-case warmups for replay and paired tests. No simultaneous servers. The order above is part of the protocol.

## What is in the archive

- fixtures.py defines the 12 original cases, two held-out cases and edit representation control. The 16K and 32K body consists of generated shard tests, cut to exact token count before the final task. Repeated scaffolding stresses lookup ambiguity. These are controlled depth tests. No private repo, actual user mix or autonomous tool execution. The original retry task repeated its own implementation. Keep it for failure analysis. pilot/ preserves the earlier discarded prompt that included unrelated code. The initial hybrid aborted on the four-row output limit. The final build reserves seven proposals for rollback and logits, capping MTP itself at three. The extra gate condition was compiled after the original series. No changes to Vulkan kernels.
- Each case-depth JSON contains prompt IDs. ref- files are serial outputs including end IDs when present. pieces.json maps IDs to separately decoded pieces. runs.jsonl.gz contains the full response text and IDs, timestamps, server timings and filtered numeric events. Samples every ~100 ms follow [Session 2](../2026-12-15-perfect/NOTES.md). CPU time is process core-ms from ticks. GPU time is render-engine busy ms from fdinfo. These overlap and miss partial intervals. Memory columns are sampled RSS and client resident VRAM MiB, not allocator peaks. The floor and actual MHz are request medians. Flags count positive samples. TTFT is arrival of the first streamed token ID. Wall includes HTTP, excludes template preparation and actual tool work. Other time is wall minus server prompt and generation intervals. Throughput counts predicted_n minus one. Tiny negative residuals can reflect timing boundaries.
- cold disables reuse. cached repeats the exact request, usually reevaluating four IDs. shared changes the final task. incremental appends the fixed serial fix response and a user regression request to the preceding cached fix. It is a frozen token extension including the recorded end ID and another end marker. It is not a fresh chat template or a live agent loop. follow has no separate oracle reference. Report actual reuse. Short cold and cached samples are separate. pair runs trace/hybrid/hybrid/trace cached after warming each task. gate runs the stricter policy once then trace/gate/gate/trace cached. trace means three learned proposals in the instrumented server. The first hybrid cached run preceded pair, so there are three hybrid cached runs per initial case. Protocol alternates replacement and full file twice with installed MTP.
- PROP gives zero-based output offset, custom source flag, draft microseconds including lookup and candidate logging, then proposed IDs. ACC gives offset, width and accepted proposals excluding correction/bonus. A final end token can truncate visible commits. CONF gives proposal position from zero, ID, top probability and candidate count. EVAL gives target rows and synchronized microseconds. SPAN gives offset, suffix length, candidates inspected, endpoint, index update and search µs, unique trigrams and hash bucket count. History and posting arrays each store an int per token. Hash buckets and nodes are additional. Existing server prompt copying remains charged. DIFF gives teacher-forced index, reference and top ID, and logit gap. Only numerical log lines are archived.
- forced uses complete eight-row blocks through the longest aligned serial prefix. It reads the logits of every row and scans the vocabulary for argmax, then substitutes reference IDs for the committed block. The original greedy sampler stops on first rejection and its history can differ after substitution. Use only with this stateless greedy setup. Subsequent KV and recurrent inputs follow the reference on the batched trajectory. No serial checkpoint restoration or guarantee of equal hidden states. The extra CPU scan costs time. An empty DIFF list indicates matching top IDs on this prefix. Forced ACC counts are artificial. Free-running modes never read the reference for drafting.
- quality.py runs checks in offline bubblewrap namespaces with read-only /usr, resource limits and a temporary directory. Use only with these public fixtures. Check results are keyed by request start. A single outer fence and trailing file newline are tolerated. Check exact edits, git apply and final file, JSON fields, and Python behavior including new tests. No automatic repair of missing syntax or extra prose. Test results are limited to the assertions in the script. Generated tests are not a security boundary. Do not run untrusted outputs directly. No score for teacher forcing.
- matches.csv.gz records every serial position. Retrospective permits another disjoint occurrence anywhere, even later, with no anchor. Causal selects the best continuation after an existing matching trigram using future labels only to rank. Practical selects the longest preceding suffix up to 64 tokens among the last 64 postings with ties favoring recency. It scores the full available continuation before width truncation. Prompt includes previous messages. Branches count distinct next IDs. covered3 is the union of spans of length at least three. geN counts starts, conditionalN is geN/ge(N-1), with the first denominator all positions. End effects count as failures. validate.py cross-checks real proposals against history and server counts.
- policy.csv prices overlapping candidate positions, excluding the first ID. It uses the full prefix histogram and Session 2 median block costs with an illustrative 3 ms penalty per rejection (finding 24 width-four range). This sensitivity model does not simulate scheduling. budgets.csv uses each installed MTP request and the Session 2 curve. Required mean accepted is verification ms divided by available ms per commit minus one. Add drafting, stalls and expected rollback to the numerator for a real candidate. Negative spare or required mean above width rules out that target at this cost. No assumption of independent acceptances. requests.csv reports individual component removal ceilings. blocks.csv, acceptance.csv, summary.txt and audit.txt support the analysis. Confidence buckets use floor(10p) on the logged top-ten candidate distribution. Token classes describe proposed pieces, including whitespace and punctuation, not a parser.

format.csv searches the already available decoded text for each upcoming seven-token string,
first exactly and then stripping all whitespace from both. It ignores alignment and can join
words. summary.txt columns are split, arm, phase, nominal depth (0 means short), requests,
passes, wall/prompt/generation/residual seconds, timed commits and pooled tok/s. Forced rows
are unscored. The held split includes the separate protocol comparison. Two SPAN timings were
absent for non-copy blocks. The paired request records include all server and lookup costs.

At shutdown both user units were inactive as found, helper active, no llama-server process,
zero Machine Check lines in the current kernel log. Reapplying instrument.py to clean deployed
sources reproduced all three modified source files byte for byte. No research commit or push.
