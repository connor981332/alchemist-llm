# Session 8 on the A770, December 17–18

[Finding 30](../../docs/findings/30-planner.md). Production b13312 stayed installed.
Fetched upstream tags, backed up b13442 as alchemist-b13442-backup and rebased
30 commits to b13450 (f291f85b6). No ggml-vulkan commits in that range.
Local pacman upgrade list showed no relevant packages. Model services inactive
on entry. Environment in sysinfo.txt. All tests used Vulkan0.

1. Build test-backend-ops, llama-bench and llama-server in the fork's Release Vulkan build.
   Run test-backend-ops -b Vulkan0 (backend.gz), then W=/tmp R=3 bash
   ../2026-12-16-real/regress.sh installed fork. An isolated build compiled during
   backend testing. Compilation finished before tg measurements.
2. Extract git archive f291f85b6 in /tmp/s8src. Apply narrow.patch with git apply.
   Configure there with cmake -G Ninja -B build -DGGML_VULKAN=ON -DCMAKE_BUILD_TYPE=Release
   -DLLAMA_BUILD_SERVER=OFF and build test-backend-ops and llama-bench with -j6.
   Archive builds report unknown revision. From this directory run bash kernels.sh,
   python3 splits.py and bash isolated.sh. The first script runs both suites before
   timings. Host traces retain the last 32 complete intervals at 20 CPU layers.
   Device runs retain 16 intervals after warmup, each with 20 pairs plus 40 large
   projections and 15 singles plus 15 small projections. Logger timings are intrusive.
3. Use a fresh Session 6 W with its prepared tasks, dependencies and b13397 ubatch build.
   Set REPOS to a directory with requests (psf/requests v2.32.3, 0e322af)
   and packaging (pypa/packaging 24.2, d8e3b31). Export both variables.
   System Python must import requests from src with its dependencies installed.
   Run bash matrix.sh, python3 report.py eval.jsonl.gz and
   python3 retrieval.py "$W/session8.jsonl". Each cell uses a fresh server,
   temperature zero, seed 42 and the frozen patch agent. Test code runs in bwrap.
   Median and nearest-rank p90 include tools and failed attempts. Independent
   scoring and server startup are outside wall time. Cache totals sum reused
   positions across requests, including repeated prefixes. Retrieval columns
   end with successful reads before first edit and first target action (one-based).
4. Enable LLAMA_BUILD_SERVER with LLAMA_BUILD_UI=OFF in the archive build and build
   llama-server. Export BIN=/tmp/s8src/build/bin/llama-server. Run python3 replay8.py "$W",
   then PYTHONPATH=../2026-12-16-real python3 ../2026-12-17-decode/replay.py "$W"
   "$W/s8-replay.gz" adaptive.jsonl deployed explore deployed,bounded (one command).
   Each comparison forces the first three outputs from each new task in both orders.
   The dispatch comparison uses fixed ubatch, MTP3 and fit target 5376. Replay
   measures the serving mix, which can bypass single-row dispatch during verification.
5. Run bash follow.sh and python3 retrieval.py "$W/long8b.jsonl". Initial development
   checks accidentally reused a later Session object. Discarded both runs and repeated
   with the relevant setup beside each assertion. Private prompts, diffs, source and
   tool text stay local. Scripts require fresh output paths.
6. Run python3 planner.py for the offline fit study on the Session 7 memory archive.
7. For the sustained run use bash maintain.sh from a checkout containing
   the initial 7d0bdbc snapshot. Only scripts, docs, README and the eight
   filtered traces are supplied. The disposable implementation is never
   installed. maint.txt reports one row per step after the summaries with
   inference, zero-based step, correctness, reported success, seconds, peak
   MiB and maximum cached plus fresh prompt count. All timing summaries are
   produced by report.py. The transfer subtotal in the separate follow-up
   files covers all rows there.
8. Run bash wide.sh last on the same temporary source. It applies wide.patch
   over narrow.patch to test 256 threads × 2 rows only for 260×8192.
   The wide subdirectory uses narrow as the enabled-arm name.
9. Both model units remained inactive. The final kernel journal had zero Machine Check matches.
