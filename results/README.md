# Results

One folder per session and machine: `YYYY-MM[-DD]-<gpu>-<label>/` (`scripts/bench.sh` creates
`YYYY-MM-DD-<gpu>-<label>/` and fills it). Each folder should contain:
- `sysinfo.txt` — output of `scripts/sysinfo.sh`
- raw tool output (`llama-bench` tables, `bench_server.py` lines/JSON, perf logs)
- a short `NOTES.md` if anything needs explaining

## 2026-12-a770-session1
A770 16 GB, i915, Mesa 26.3.1, kernel 7.3.6, i9-13900K, 64 GB DDR5. llama.cpp b13132 (Qwen4 sweeps)
and b13171 (Inkling, SYCL comparison). Written up in `docs/findings/`.
- `qwen4-context-sweep-no-mtp.txt` — note: MTP was accidentally off in this run (relative comparison only)
- `qwen4-context-sweep-mtp.txt`
- `inkling-server-configs.txt` — empty answers here are reasoning hitting max_tokens=500, not failures
- `vulkan-vs-sycl-llama-bench.txt` — lines without a backend label are SYCL crashes
- `inkling-iq3xxs-vk-perf-logger.txt` — `GGML_VK_PERF_LOGGER` output

## 2026-12-12-a770-baseline-b13171
Same machine as session 1. Official prebuilt vs our fork build, both b13171 (`88405c1af`), on
Inkling IQ3_XXS (all-GPU) and Qwen4 Q4_K_XL (`-ncmoe 20`). See `NOTES.md` there and finding 07.
- `<build>-<model>-p<pass>.llama-bench.txt` — llama-bench pp512/tg128, `-r 2`
- `<build>-inkling-iq3xxs-server.server.{txt,jsonl}` — one short `bench_server.py` run per build
- `fork-test-backend-ops-summary.txt` — `test-backend-ops -b Vulkan0` summary (26350/26350 passed)

## 2026-12-12-a770-xmx-b13171
After the BIOS update. Fork (branch `xmx-investigation`, b13171) vs prebuilt recheck, coopmat on/off
A-B-B-A on Inkling and Qwen4, perf-logger profiles, Mesa shader assembly stats. See `NOTES.md` there
and finding 08.

## 2026-12-12-a770-phase1
Same session and build as above. Depth sweep (0-64K), `-ub` sweep, depth profiles, and the first
kernel-level benchmark (`scripts/kernel_bench.sh`) with coopmat on/off. See `NOTES.md` there and finding 09.

## 2026-12-12-a770-ub-service
Prebuilt b13171 with each service's exact arguments: `-ub 1024` vs `2048`, short and deep `bench_server.py`
runs, A-B-B-A, plus `llama-fit-params` placement for Qwen4. See `NOTES.md` there and finding 10.

## 2026-12-12-a770-phase2
Fork b13171: in-model bisection of the coopmat decode regression (temporary env switches, `debug-switches.patch`),
decode profiles, the fix (`fix.patch`) vs base, and a probe of the Intel "xe" flash attention path on the A770.
See `NOTES.md` there and finding 10.

## 2026-12-12-a770-phase3
Fork `alchemist`: xe flash attention with a q8_0 cache on discrete Alchemist (tests, perplexity, op profile,
llama-bench at 32K depth), the opt-in int8 XMX matmuls (tests, kernel sweep, spills), fork vs prebuilt at the
services' exact settings, and VRAM headroom. Fork commits in `fork-patches/`. See `NOTES.md` there and finding 11.

## 2026-12-12-a770-phase4
Fork `alchemist` at `bf8edb448`: the add+RMS-norm fusion on Intel (tests with and without fixed subgroup
size, Inkling/Qwen4 tg128 A-B-B-A) and a decode profile. See `NOTES.md` there and finding 12.

## 2026-12-12-a770-phase4-fusions
Fork `alchemist` rebased onto b13235: rebase check, decode profile and barrier analysis, four Inkling 2 decode
fusions (row clip, SITU, depth mix, short conv) each with a tg128 A-B-B-A, a barrier-removal experiment, and the xe
FA scratch reserved in the compute buffer (VRAM at load and during a 186K-token prompt, `--fit`, placement options).
Fork commits in `fork-patches/`. See `NOTES.md` there and finding 13.

## 2026-12-13-a770-phase4-fusions2
Fork `alchemist` on b13235: start profile, three Inkling decode fusions (loop controller, relative-position bias,
MUL_MAT_ID -> MUL for NVFP4) and SIMD16 for the rms_norm, depth mix and topk_moe shaders on Alchemist, each with a
tg128 A-B-B-A (Inkling and Qwen4) and perplexity where results change; the phase 5 measurement (barriers skipped per
layer evaluation, and the `gridsync/` microbenchmark). Fork commits in `fork-patches/`. See `NOTES.md` there and
finding 14.

## 2026-12-13-a770-moe-matvec
Fork `alchemist` on b13235: Inkling's new expert placement checked with `vram_probe.sh` (195K-token prompt) and
applied to the service (needle check); MoE and small mat-vec kernels: kernel-level reproduction, cause (shared-memory
occupancy, byte loads, workgroup heuristics), four fork commits each with a tg128/pp512 A-B-B-A on Inkling and Qwen4,
greedy-output and KL-divergence checks; the cumulative A-B-B-A; a flash-attention subgroup test. Fork commits in
`fork-patches/`. See `NOTES.md` there and finding 15.

## 2026-12-13-a770-fa-decode
Fork `alchemist` on b13235: one-token flash attention at 256-64K cells for Inkling and Qwen4 (kernel sweeps of row
split, KV splits and other tile parameters with ISA spill counts), the fork commit with a tg128/pp512 A-B-B-A at
short context and 16K depth, a 32K-depth profile; negative results for MoE load widths, the xe decode kernel and
Qwen4's q6_K output projection. See `NOTES.md` there and finding 16.

## 2026-12-13-a770-ceiling
Fork `alchemist` rebased onto b13253 (full test suite); decode ceiling: weight and K/V bytes per token by tensor type
(`scripts/decode_ceiling.py`), perf-logger profiles and tg64 at 0/16K/32K depth for Inkling and Qwen4, CPU DRAM read
bandwidth. See `NOTES.md` there and finding 17.

## 2026-12-13-a770-fa-longctx
Fork `alchemist` on b13253: one-token flash attention for Inkling with its relative-position bias at 1.5K-64K cells
(kernel sweeps, an ablation of the loop, the KV-cache layout), the 3-row tile commit and the dynamic-tap short-conv
fusion commit, each with a tg128/pp512 A-B-B-A at short context and depth; full suite. Fork commits in `fork-patches/`.
See `NOTES.md` there and finding 18.

## 2026-12-13-a770-stock-vs-fork
Official b13171 against the fork `fork-8ba597086`, same day: llama-bench at the benchmark settings (short and 16K
context) and both services at their exact settings (short and deep prompts); Qwen4 `--fit` placement in both builds.
The numbers behind the README's "Gains over stock llama.cpp". See `NOTES.md` there.

## 2026-12-13-a770-qwen4-mtp
Why the Qwen4 service doesn't gain from the fork: service runs (stock vs fork, with/without MTP, draft acceptance),
llama-bench at the service placement and a CPU-block sweep, scheduler timing per split, GPU frequency, and the root
experiments (minimum frequency, forcewake held); MTP small-batch shapes; draft-n-max sweep. The scheduler-timing and
keep-awake patches are kept as files. See `NOTES.md` there and finding 19.

## 2026-12-14-a770-inkling-fusions
Depth mix + next norm fusion (kept, fork commit in `fork-patches/`), the SIGMOID sink (rejected), depth-mix workgroup
sizes; A-B-B-A tg128/pp512 at short and 16K. See `NOTES.md` there and finding 19.

## 2026-12-14-a770-ceiling
Ceiling inputs after this session (perf-logger profiles and tg64 at 0/16K/32K, both models; `ceiling.sh`).

## 2026-12-14-a770-power-depthmix
Rebase onto b13269; Inkling's critical path: rotation-chain fusion (kept, +4.7% tg), depth mix over several workgroups
(rejected), tail values in registers (kept), graph_optimize window, MoE rows per workgroup (rejected); same-day stock vs
fork for Inkling; ceiling inputs on the final build (`ceiling/`); deploy needle checks. Fork commits in
`fork-patches/`. The power-knob measurements were prepared (`pm_ab.sh`) but not run. See `NOTES.md` and finding 20.

## 2026-12-14-a770-power-moe
Rebase onto b13298; GPU power knobs measured on both services (`pm/`: forcewake + 2400 MHz floor Qwen4 +25%, Inkling
+11%; floor alone +13%; idle power per state); NVFP4 mat-vec decoded with ALU ops (kept, +1.7% Inkling tg); rejected:
IQ3_XXS 16-bit index loads, one-subgroup MoE workgroups, q8_0 rows per workgroup, short-conv workgroup size; ceiling
inputs on the final build (`ceiling/`); deploy needle checks. Fork commit in `fork-patches/`. See `NOTES.md` and finding 21.
## 2026-12-15-a770-repack
Rebase onto b13312; standalone Vulkan harness measuring a repacked q8_0 / IQ3_XXS layout from VRAM (`repack/`, design
and verdict in `repack/DESIGN.md`: ~0.7 ms per token, not implemented); lean one-token q8_0 mat-vec (kept, +4.2%
Inkling tg, +3% Qwen4) and the KV Hadamard rotations as a fast transform (kept, +1.8% Inkling), A-B-B-A in `abba/`;
ceiling inputs (`ceiling/`); stock vs previous vs new fork (`stock-vs-fork/`); deploy needle checks with the GPU helper
installed. Fork commits in `fork-patches/`. See `NOTES.md` and finding 22.

[2026-12-15-a770-stream](2026-12-15-a770-stream/NOTES.md) — finding 23.
Vulkan stream sweep, Q5_K stages, power and native shader diagnostics, b13326
rebase check, both models' depth profiles and llama-bench controls.

## [2026-12-15-perfect](2026-12-15-perfect/NOTES.md)
[Finding 24](../docs/findings/24-perfect-draft.md) covers Qwen4 target verification, rollback,
acceptance traces, kernel controls and drafting budgets. See the [matched budgets](2026-12-15-perfect/budgets.csv).

## [2026-12-15-turns](2026-12-15-turns/NOTES.md)
[Finding 25](../docs/findings/25-coding-turns.md) covers the Qwen4 coding suite, serial and MTP
controls, incremental lookup, adaptive verification, teacher forcing and an edit protocol comparison.
See [requests](2026-12-15-turns/requests.csv) and [budgets](2026-12-15-turns/budgets.csv).

## [2026-12-15-agent](2026-12-15-agent/NOTES.md)
[Finding 26](../docs/findings/26-agent.md) measures Qwen4 edits through sandboxed tests.
See the [agent attempts](2026-12-15-agent/tasks.csv), [state and prefill probes](2026-12-15-agent/probes.csv)
and [independent replay](2026-12-15-agent/audit.txt).

## [2026-12-15-general](2026-12-15-general/NOTES.md)
[Finding 27](../docs/findings/27-general.md) compares verified tasks, retrieval, expert
thresholds and restored state. See [attempts](2026-12-15-general/aggregate.txt) and
[thresholds](2026-12-15-general/tables.txt).

## [2026-12-16-real](2026-12-16-real/NOTES.md)
[Finding 28](../docs/findings/28-realistic.md) runs Qwen4 agents on 21 held-out steps from real repositories.
See the [evaluation](2026-12-16-real/eval-report.txt), [identical-work replay](2026-12-16-real/replay-report.txt),
[persistent sessions](2026-12-16-real/sessions-report.txt) and [prefill kernels](2026-12-16-real/pp-ops.txt).

## 2026-12-17-decode

[Session 7](2026-12-17-decode/NOTES.md) covers 168 step runs, host and Vulkan traces,
draft-width replay, barriers, expert placement and the full-context device loss.
The [memory follow-up](2026-12-17-decode/memory/NOTES.md) tests a 4096 cap with extra fit headroom.

## 2026-12-17-s8

[Session 8](2026-12-17-s8/NOTES.md) includes 108 agent steps, two continuous
editing studies, shape-specific dispatch patches, split timing, replay and
an offline fit study. See [finding 30](../docs/findings/30-planner.md).

## Session 9 preliminary work

[Preliminary rebase and serial baseline](2026-12-18-s9-preliminary/NOTES.md), recorded before the planner experiment.

## 2026-12-18-s9

[Session 9 planner, batched transfers and validation](2026-12-18-s9/NOTES.md).

## 2026-12-23-s9-resume

[Upstream rebase attempt and continuation notes](2026-12-23-s9-resume/NOTES.md).

## 2026-12-23-s10

[Session 10: b13681 port, pinned offload, transfer batching and admission](2026-12-23-s10/NOTES.md).

## 2026-12-25-refresh

[Pre-Session 11 b13719 rebase, Vulkan suite and A770 comparison](2026-12-25-refresh/NOTES.md).

## 2026-12-25-s11

[Session 11: experts split between the GPU and the CPU, with overlap](2026-12-25-s11/NOTES.md).

## 2026-12-26-s12

[Session 12: the split experts made safe for daily use, and an agent evaluation](2026-12-26-s12/NOTES.md).

## 2026-12-30-refresh

[Pre-Session 13](2026-12-30-refresh/NOTES.md). Vulkan suite, local b13849 diff and installed versus candidate benchmarks. [Finding 36](../docs/findings/36-refresh.md).

## 2026-12-30-s13
Inkling's decode loss on b13849: three-arm baseline, profiles, IQ mat-vec kernels with and without MMVQ, SPIR-V optimizer on and off, KL,
service-like IQ4_XS turns, the three fixes and the b13850 refresh. See `NOTES.md` there and finding 37.

## 2026-12-30-s14-plan

[Session 14 preparation](2026-12-30-s14-plan/NOTES.md). b13852 release check, Vulkan log and local fork patch. [Finding 38](../docs/findings/38-session14-plan.md).

## 2026-12-31-s14

[Session 14](2026-12-31-s14/NOTES.md). Split experts for Inkling IQ4_XS at equal peak VRAM and 192K context: routing traces, placements, turns, parity, KL, patch. [Finding 39](../docs/findings/39-inkling-split-experts.md).

## 2026-12-31-s15-plan

[Session 14 timing audit and b13871 validation](2026-12-31-s15-plan/NOTES.md). [Finding 40](../docs/findings/40-session15-plan.md).

## 2026-12-31-s15

[Session 15](2026-12-31-s15/NOTES.md). Inkling split: automatic budget to 194K tokens, threshold, held-out turns, soak, agent comparison and its diagnostics, patch. [Finding 41](../docs/findings/41-inkling-split-agent.md).

## 2026-12-31-s16-plan

[Session 15 agent audit and b13880 release check](2026-12-31-s16-plan/NOTES.md). [Finding 42](../docs/findings/42-session16-plan.md).

## 2026-12-31-s16

[Session 16](2026-12-31-s16/NOTES.md). Inkling split against pinned layers on 51 fresh tasks in 50 repositories: frozen plan, tasks, scoring code, memory with graph arenas, two GPU hangs, patch. [Finding 43](../docs/findings/43-inkling-split-fresh-tasks.md).
