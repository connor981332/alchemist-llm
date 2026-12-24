# Session 9: Qwen4 execution planning

[Finding 31](../../docs/findings/31-expert-boundary-plan.md) records the result,
limitations and decision. Production stayed on b13312; the GPU helper was active
and no model services were stopped. The existing b13397 bounded adaptive build
was not modified or retested. The research base is `d6d660faf` on b13465;
`alchemist-b13450-backup` preserves the previous tip. The experimental fork
branch `moonshot-s9-planner` is `a8ed8b872` and is also preserved on the fork
remote. `planner.patch.gz` is the same change against that base.

The code is opt-in: `GGML_MOONSHOT_PLAN=1` caches copy decisions, `=2` adds
prefetch dependency caching and duplicate-wait elimination, and `=3` isolates
batched expert-boundary reads on top of mode 1. Unset or any other value is the
normal path. Do not deploy this prototype.

## Build and test

```sh
# Use a disposable clone or worktree; do not modify the long-lived branch.
git checkout -b experiment d6d660faf
gzip -dc /path/to/alchemist-llm/results/2026-12-18-s9/planner.patch.gz | git apply
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DLLAMA_BUILD_UI=OFF
cmake --build build --target llama-bench llama-server llama-cli test-backend-ops -j 6
build/bin/test-backend-ops -b Vulkan0 > backend.txt 2>&1
```

The final suite passed 27432/27432. `backend.gz` contains the captured output.
The suite does not trigger the planner's Qwen4 guard; use the model tests below.
The source revision's bundled shaderc build downloads pinned sources when they
are not cached. No new system package was installed.

Set `BIN` to the experiment's `build/bin`, `OUT` to an empty writable
folder, and `S9_LOOPBACK_NAME` to the system's loopback hostname. `parity.py` runs generic, mode 1, mode 3, mode 3, mode 1, generic in
that order for serial and MTP3. It uses two synthetic prompts, 48 predicted
tokens, seed 42, greedy sampling, top-five probabilities, 20 CPU expert layers,
4K context, q8_0 KV and fit off. This short-context comparison occupied about
13,308 MiB of model buffers on the GPU, so it does not satisfy the 4 GiB desktop
headroom objective. `deep-parity.py` uses 30 CPU expert layers, 16K context, one
10,996-token prompt and 32 predicted tokens with MTP3 in the same order. It
spot-sampled 9,728,664 KiB GPU residency and 76°C during one run; neither is a
peak measurement. Both scripts shut down each local server in `finally`.

```sh
BIN="$SRC/build/bin/llama-server" OUT=/tmp/s9-parity python3 parity.py
BIN="$SRC/build/bin/llama-server" OUT=/tmp/s9-deep python3 deep-parity.py
BIN="$SRC/build/bin" OUT=/tmp/s9-bench bash batch-bench.sh
```

`batch-bench.sh` runs the same reversed A/B/C order using tg128, `-r 3`, and
20 CPU expert layers. `serial-bench.sh` reproduces the earlier backup/rebase
and prebatch comparison when `BACKUP`, `RESEARCH`, and `PLANNER` point to the
respective build directories and `OUT` is set. The earlier mode-2 results
preceded the addition of mode 3 and should not be attributed to it. On the
short CPU/GPU Qwen graph, mode 3 logged 20 batched boundaries per execution.

The source files `sync-prof.c` and `tensor-trace.c` implement optional preload
instrumentation. They do not alter the experimental branch. Build with:

```sh
cc -O2 -shared -fPIC -o /tmp/s9-sync-prof.so sync-prof.c -ldl -pthread
cc -O2 -shared -fPIC -I"$SRC/ggml/include" -o /tmp/s9-tensor-trace.so tensor-trace.c -ldl -pthread
BIN="$SRC/build/bin" OUT=/tmp/s9-profile PROFILER=/tmp/s9-sync-prof.so bash profile.sh
```

For the tensor check, run the same `llama-bench` command with `-n 16 -r 1`
under modes 0, 1 and 3 with `LD_PRELOAD=/tmp/s9-tensor-trace.so`, then compare
`S9_TENSOR` lines. The reference trace has 340 records in `tensor-hashes.txt`;
the three streams matched. The tracer hashes contiguous CPU expert activations,
route tensors and the last expert output after each CPU split, not every
intermediate or the full logits. It changes timing and is for correctness only.

`server-summary.txt`, `deep-summary.txt`, `batch-bench.txt` and
`profile-summary.txt` summarize the runs. The gzipped archives retain full
captured logs or response JSON, including graph traces and probabilities. For
privacy, home paths, machine/user identifiers, address-like strings and long
hex strings were replaced before archiving; measurement values are otherwise
unchanged. Epoch/clock samples are in the two `*-clocks.txt` files. The earlier
prebatch mode-2 wait counters were zero. The profile counts include startup and
warmup, and batched reads bypass the individual-copy timing hook. Do not add its
wall-time categories or interpret the missing copy time as all saved.

No full 262144-token test, complete coding workload, full logits comparison,
model-level admission validation, GPU timestamp timeline, or desktop peak
memory sweep was performed. Previous session raw data and experimental shader
patches remain unchanged.
