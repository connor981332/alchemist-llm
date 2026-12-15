# Session 2 • Qwen4 verification

See [finding 24](../../docs/findings/24-perfect-draft.md). This directory contains public token IDs and measurements only. Use a fresh output directory at the same depth for reruns. All scripts run from here unless noted. Use only one server at a time, a free local port 18924 and an unused private temporary build directory. The scripts use fixed paths in /tmp on this single-user research host. Keep the helper running. Check for other GPU users first.

## Source and sequence

Upstream fetch returned new local tags b13316–18, none beyond b13326. No release interval to rebase or ggml-vulkan changes to list between b13326 and fetched upstream/master. Fork 1390232b5 unchanged. No relevant upgrade listed by pacman -Qu against local databases. Production e22e09ea4 (b13312 base) was archived so that target and server changes since deployment do not affect replay.

```bash
here=$PWD
mkdir -m700 /tmp/ms24
git -C "$HOME/Work/llama.cpp" archive e22e09ea4 | tar -x -C /tmp/ms24
cd /tmp/ms24
python "$here/instrument.py"
cmake -G Ninja -B build -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DLLAMA_BUILD_MTMD=OFF -DLLAMA_BUILD_UI=OFF
cmake --build build -j12 --target llama-server
cd "$here"
for mode in mtp serial oracle trace lookup; do bash series.sh "$mode"; done
bash test-wide.sh
bash second.sh
```

The clean build needs shaderc sources. The sandboxed fetch failed and the host build succeeded. The production MTP short arm overlapped compilation and is retained as a contaminated run. The first manual formatting attempt (smoke/) omitted Qwen4's system directive and was interrupted. A subsequent startup race returned HTTP 503. arm.sh waits for the load message. Real inputs use /apply-template with effort off, inserting tokenized repetitions of scripts/bench_server.py and truncating only that body. Subsequent arms read prompt*.json unchanged. They use /completion with prompt IDs to retain generated IDs, exactly as the server reports them. No synthetic acceptance. controls.sh separately uses the repository chat needle benchmark. All services were initially inactive except the system GPU helper.

## Data

- runs.jsonl has request start/end (Unix seconds), server timings, output IDs and raw samples every ~100 ms. Sample order is Unix seconds, actual MHz, minimum MHz, PL1, PL2, thermal, RSS KiB, i915 client resident local KiB, render/compute/copy ns, user/system ticks (100 Hz). Process memory includes mapped files. This is sampled residency, not allocation maxima. For each request warm means initial prefill and 32 tokens, excluded from comparisons. cache_n records actual cache reuse. Per-arm prompts restore a checkpoint four tokens before the end for timed trials. First warmup at 32K can reuse part of 16K.
- archive.py keeps matching log lines as gzip text, excluding private loader paths and unrelated messages. MSD is monotonic end µs, rows, target decode plus synchronize µs. MSA is generated count before block, proposals, committed count, checkpoint replay indicator. MSM gives rejected and winning ID and logits. MSR is sequence removal µs. MSS gives backend, input preparation including dependencies, compute call, extra synchronization µs. MSI gives layer, rows and selected experts. The initial post-split MSE probe read recycled temporaries on GPU, so those values are excluded. The trace includes probe overhead. routes.py uses a separate scheduler callback at top-k.
- Run python archive.py on the measurement host, then python summarize.py and python profile.py. Summary diff is first zero-based disagreement against serial per trial, dash for none. Baselines collected before serial are compared offline. tps and ms/token use predicted_n minus one. Timing columns use median request rates, pooled block medians for decode and sequence removal. CPU core time sums threads, GPU time estimates render-engine busy time from fdinfo. Both are estimated from within-generation samples normalized by measured rate. They overlap. Short intervals are noisy. Profile CSV gives arithmetic means in ms per block under forced synchronization, with nested GPU dispatch groups. The dispatch count is logger entries including fused ops counted once per invocation.
- oracle uses up to 34 timed commits and prefix up to 24, rounded down to a complete block. Zero uses the target without drafts. W:J corrupts the Jth proposal (one-based) in each sufficiently long block. prefix dist replays the first measured matched MTP acceptance lengths per depth. The same real sampler verifies every position. plain and matched are the instrumented serial and three-proposal MTP controls. For these modes the CSV uses those controls. Other sweeps compare to the longer installed serial and mtp controls. Use direct rates to compare across modes. See budgets.csv for the matched baseline calculations per target evaluation, including a final serial step where necessary.
- test-wide.sh applies wide.py with the default threshold unchanged and tests MS_WIDE=1, then compares stock and wide. second.sh adds routes.py, records top-k, runs matched, prefix and plain, then checks installed servers via bench_server.py. The warmups use the same deployment settings, with the last four prompt tokens recomputed for repeated requests. The separate needle check uses uncached chat requests.
- Run bash dense.sh after second.sh. This first runs the MTP-7, four-thread and cooperative-matrix controls. ceiling.sh refreshes the separate b13326 roadmap table with llama-bench and reuses the unchanged b13326 graph byte counts from session 1 and historical CPU allowance. These are different placements from the verification study. dense.sh then raises the dense mat-vec column constant to nine, leaving MS_WIDE unset. Run the checks below after all servers exit.

```bash
python archive.py
python validate.py >validation.txt
bash bytes.sh
python budget.py
python profile.py
```

The order matters because the harness reads the prior serial IDs and the acceptance trace. Use a fresh temporary directory and fresh runs.jsonl for another complete series. The filtered logs support offline analysis after the build is gone. Unmodified fork files, GPU limits and deployed services were left alone.


## End state and limits

Both test runs passed 26717/26717. No combined threshold run. No model service was stopped. Research servers exited, both user units checked inactive, system helper active, zero Machine Check lines in the current kernel log. No install or driver change. Local branch only. The extra b13326 ceiling table uses GGUF weights (including the Inkling loop controller) plus attention from the profile. The profile-only percentages omit that controller. Use the roadmap percentages for the combined estimate.

The CSV mode names stock, wide and dense refer to the research server with default thresholds, routed change alone and dense change alone. fourthreads and nocm use the default thresholds. mtp7 uses the 25-ID controls. The startup polling was hardened and redundant arm definitions removed after data collection. Budget columns for non-replay controls are arithmetic comparisons only. Actual MTP replay uses the prefix dist rows. No per-layer physical transaction, PCIe byte, thermal power or hidden-state equality measurements were available. Longer agent outputs and contexts beyond 32K were deferred because the 16K continuation already diverged.
