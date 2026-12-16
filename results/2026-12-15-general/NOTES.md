# Moonshot 5 • generalization

See [finding 27](../../docs/findings/27-general.md). Synthetic source and conversations only.
Run from a **new empty sibling** with copies of the scripts and freeze file. Paths below
assume the archived sibling sessions are available, the two local model trees and binaries
match session 4, port 18924 and GPU are free, and /tmp/ms27 does not exist. Logs append.
Use bash and Python 3 with Arch bubblewrap, prlimit and the system Python SQLite module.

## Provenance

Started on clean master and alchemist with untracked results/ left intact. Fetched upstream
tags, backed up b13345 as alchemist-b13345-backup, rebased the 28 local commits onto
b13359 (568655766). No upstream changes under ggml/src/ggml-vulkan in b13345..b13359.
No relevant updates in pacman -Qu against local package databases. No system changes.
Model services inactive at start. Production e22e09ea4 supplied all agent runs and needles.
Research timers use a separate archive of that commit. Desktop activity uncontrolled.

Run these steps individually, checking both backend logs for full passes before benchmarking
their respective builds. The old build uses a git archive so reports unknown version.
The b13338 backup is 901d3e0c7. The local build is Release with Vulkan enabled.
The two compilations overlapped the first correctness run, not the timed comparisons.

```bash
set -eo pipefail
f=$HOME/Work/llama.cpp
cmake --build "$f/build" -j16 --target llama-server llama-bench test-backend-ops
"$f/build/bin/test-backend-ops" -b Vulkan0 2>&1 | gzip > backend.gz
mkdir -m700 /tmp/ms27
mkdir /tmp/ms27/old
git -C "$f" archive alchemist-b13338-backup | tar xf - -C /tmp/ms27/old
cmake -S /tmp/ms27/old -B /tmp/ms27/old/build -G Ninja -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DLLAMA_BUILD_UI=OFF
cmake --build /tmp/ms27/old/build -j12 --target llama-bench
bash build.sh
bash ../2026-12-15-turns/maintain.sh
bash ../2026-12-15-perfect/bytes.sh
pacman -Q mesa vulkan-intel vulkan-icd-loader vulkan-headers shaderc linux-omarchy >>sysinfo.txt
bash compare.sh
python fixtures.py >preflight
python chain.py >chaincheck
for s in series research extra chain controls reverse additional policy-test; do bash "$s.sh"; done
python replay.py >replay.txt
python report.py >report.txt
python aggregate.py >aggregate.txt
python tables.py >tables.txt
python metrics.py >metrics.txt
python routing.py >routing.txt
python gpu.py >gpu.txt
```

## Reading the data

- freeze pins session 4 before fixture design. evaluate.py adapts its task driver to inject
  new inputs and record both reported and independently tested outcomes. The generation
  loop, fast prompt, grammar, eight-step cap, tools and sampling stay pinned. client.py
  changes only the private scratch directory. Patch is unconstrained exact replacement
  with explicit test and done. Manual uses grammar and explicit test, auto uses automatic
  testing without grammar, fast combines both. File uses guided whole-file edits and
  explicit test. Controls were added after seeing early patch errors. No tuning on these
  tasks. Synthetic Python including embedded SQL. Test files are immutable. Creation is
  restricted to the requested paths. Tests run read-only in ephemeral namespaces with
  no network, resource and wall limits. They check behavior, not source equivalence.
  The test interpreter shares a process with the solution inside the sandbox, so this
  checks cooperative patches, not adversarial submissions.
- tasks.jsonl stores actions and diffs. Trial time includes fixture construction, indexing,
  serialization, every request, retries and validations, excluding model startup, warmup
  and offline replay. rep 3 reuses the preceding request history. All other tasks start
  cold, subsequent steps reuse cached prefixes. Chain carries successful edited files
  between requirements, regenerates the chat and keeps earlier assertions. All steps
  passed. The three chains vary names and rates, not algorithms. replay.txt groups by
  reported, public and private pass. Failure costs are included, with no assumed successful
  rerun. Results repeat deterministic cases and are not population estimates.
- requests.gz contains JSONL with complete prompts and generated IDs, timing, logs and
  samples as in [session 4](../2026-12-15-agent/NOTES.md). check.jsonl records bench_server
  controls. The two longer needles use repeated fixture source. Buffers are server allocation
  logs. report.txt tasks columns after mode, arm, workload and repetition are attempts,
  verified completions, passing trees, reports, total, p50, nearest-rank p90 and seconds
  per completion, requests, generated IDs, evaluated prompt tokens, prompt seconds and
  tool errors. Resource rows show median actual MHz, PL1/PL2/thermal flagged samples,
  peak RSS and local resident MiB, render percent and CPU cores from sampled deltas.
  Sampling every ~100 ms misses peaks and undercounts short requests.
- index.jsonl gives method, files, build and selection seconds, paths. persistent.jsonl
  adds newly parsed content count before times and cache bytes before paths. Exact uses
  literal path or symbol matches plus public tests. Graph follows imports. Callers adds
  reverse edges before following imports. Span returns selected definitions and marks the
  underlying file read, so omitted imports can be overwritten. Inventory includes every
  symbol. List starts with paths only. All permit progressive search and reads.
- Phase rows after mode, depth and request show prompt tokens evaluated, prompt ms, IDs
  generated, requested upload GB and ms for upload calls, target, draft, split preparation,
  CPU splits with and without routed matmuls, Vulkan submissions with and without them,
  checkpoint save and restore. Events include generation. Durations nest. CPU splits
  include surrounding work and Vulkan submissions can wait. TRACE27 enables split
  records. MS26 upload ranges are inclusive and can contain padding. metrics.txt gives
  prompt equality against the first corresponding probe, wall seconds, requested GB per
  wall second and the resource columns above. This is not PCIe throughput. tables.txt
  selects prompt ms by nominal extension length. Each append includes prior answer IDs,
  so actual evaluated size may differ. Cold is 2048 unless noted. R reverses threshold
  order, not the append sequence. profilehost.gz is a separate perturbed run, gpu.py
  groups logger times within prompt boundaries.
- routing.txt gives mode, step, upload calls, tensors, min/median/max distinct indices
  per uploaded tensor and requested GB. These are unions across ranges in one request.
  Policy tests use 512 with four threads or efficiency cores and 2048 on the standard
  or performance profile. On this reference CPU the performance pin selects even CPUs
  0 through 14 and efficiency selects 16 through 23. Verify topology before porting.

Shutdown checks found no active model units, no remaining llama-server, helper active
and zero Machine Check lines in the current boot kernel log. Installed server unchanged.
