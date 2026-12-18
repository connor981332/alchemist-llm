# Session 9 preliminary rebase and baseline

Session 9 is **not complete**: the requested execution planner has not been
implemented or tested. This archive preserves the preparatory work only.

Fetched upstream tags through b13465. Preserved the prior research tip as
`alchemist-b13450-backup` and rebased the research `alchemist` branch onto
b13465; its resulting tip is `d6d660faf`. Production remains b13312. The only
upstream ggml-vulkan commit between b13450 and b13465 was `0222d559a`, disabling
shader compiler IR consistency checks. The native Release Vulkan build passed
27,432/27,432 cases in `test-backend-ops -b Vulkan0`; its complete streamed
output was not saved. Build and test: `scripts/build-llama.sh --test`.

With both model services inactive and the GPU helper active, ran
`W=/tmp R=3 bash results/2026-12-16-real/regress.sh installed fork` in forward
and reverse order. Raw filtered results are in `regression.txt`. Inkling tg128
averaged 38.15 installed and 40.28 research tok/s. Qwen4 with 20 CPU expert
layers averaged 25.89 and 25.97 tok/s, respectively; individual three-repeat
standard deviations ranged from 1.03 to 2.22 tok/s, so this does not resolve
the prior regression. The b13442 backup comparison, MTP, prompt processing,
server replay, thermals and coding workloads were not measured. System details
are in `sysinfo.txt`; no services were stopped. The kernel journal contained
zero Machine Check matches at the check.

The current runtime reuses a compatible allocated graph and scheduler splits
in `llama_context::process_ubatch`. The scheduler also has an existing
cross-split input prefetch path and synchronizes where buffer reuse or copies
require it. These observations are source inspection, not a timing breakdown.
Vulkan's backend graph-plan interface is unimplemented. Measure actual recurring
costs and dependencies before designing a replacement.

Next: compare b13442, b13450 and b13465 on matched Qwen4 configurations; record
full benchmark and backend logs. Then implement the opt-in executable CPU/GPU
Qwen4 region, equivalent and specialized paths, fallback and invalidation;
validate against the generic path and measure A/B/C as specified in the Session 9
request. Preserve production and existing experimental branches. The Session 8
manual memory bounds remain in force.
