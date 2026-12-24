# Session 9 continuation: upstream check

Resumed December 23 local time after the Session 9 implementation and experiments
on December 18. `git fetch upstream --tags` found b13679 after b13465. Created
`alchemist-b13465-backup` at `d6d660faf`. The first rebase attempt was aborted
on conflicts; a second attempt in an isolated worktree produced the candidate
`d9ca12a94`, preserved in the fork branch `moonshot-b13679-integration` and in
`candidate.patch.gz` against b13679. Upstream's Xe flash-attention enablement
replaced the corresponding older fork patch. Legacy depth-mix tests were kept
separate from upstream's new OUT_PROD graph tests. The candidate does **not**
include the Session 9 planner branch `moonshot-s9-planner` (`a8ed8b872`), which
remains based on b13465. Production was not changed.

The first candidate failed the full suite during runtime shader compilation:
upstream's BF16 selector and the fork's IQ grid constants both used ID 3.
The candidate moves the fork's IQ and NVFP4 constants and preserves the BF16
selector; `backend-failed.gz` records the failure. After this fix the complete
Vulkan suite passed **28646/28646**, both with default settings and with
`GGML_VK_ALCHEMIST_CODEGEN=1` (`backend-passed.gz`, `backend-codegen.gz`).
The candidate was built with CMake Release, Vulkan enabled, tests enabled and
UI disabled, using `cmake --build build --target llama-bench test-backend-ops
-j 6`. These operation tests do not establish complete model quality.

Reversed tg128, three repetitions per cell: b13465 Inkling 40.28/40.26 tok/s,
b13679 candidate 26.49/26.55; installed b13312 38.08/38.13, candidate
26.53/26.52. The candidate is about 34% slower than b13465, so `alchemist`
remains at b13465. The Qwen4 results varied from 15 to 27 tok/s across runs
and have high within-cell spread; they do not establish a reliable change.
The recorded system had 8 GiB swap in use and background desktop/Steam
processes. Two-second GPU samples across the first comparison ranged from
600–2400 MHz and 54–68°C, including loading and idle; see the raw comparisons
and `clock-temperature.txt`.

A separate reversed Inkling comparison of the candidate with its existing
opt-in generated epilogues off/on/on/off gave 26.53/30.94/30.53/26.52 tok/s.
The option recovered part of the regression but was still about 24% below the
b13465 mean. It is not enabled by default and was not deployed.

An intrusive 16-token Vulkan logger trace reports 1,637 dispatches/token on
b13465, 4,036 on the candidate with code generation off, and 2,782 with it on.
The old `DEPTH_MIX`, `LOOP_CTRL` and `SHORT_CONV` fused labels were absent on
the candidate; SITU remained in the off trace and OUT_PROD appeared. The logger
serializes work and its times are not uninstrumented performance. The changed
upstream Inkling graph and missing old fusion coverage are a plausible
explanation, not an isolated causal proof. See `profile-summary.txt`,
`profile-codegen-summary.txt` and the compressed traces.

Upstream commits relevant to the project between b13465 and b13679 include:

- `0e2d1bcc0`: capture and reuse Vulkan command buffers (#34011).
- `66ec94166`: fused Vulkan MoE expert kernels (#33745).
- `06a0bf671`: enable Xe flash-attention prefill on discrete Alchemist (#34423).
- `cbe12fcef`: change Inkling depth mix to OUT_PROD (#35255).
- `cf23f7b4b`: avoid redundant Inkling sliding-window attention copies (#35177).
- `a2f6dc2ca`: fix Vulkan copy synchronization (#35202).
- `7ce5c6d4c`: preserve view ordering around epilogues (#35448).
- `bdcde33a5`: grow flash-attention scratch in larger steps (#34871).
- `1415ad311`: density gate for `MUL_MAT_VEC_ID` (#27332).
- `107750a25`: small-K Vulkan matmul path (#35102).
- `d5a02350c`: align unused flash-attention shared arrays (#35717).
- `869eb9625`: faster short-row Vulkan `GET_ROWS` (#34419).
- `20ec61bb6`: FP8 KV Vulkan flash attention (#35377).
- `1467ed50f`: narrow-N Vulkan matmul tiles (#34507).
- `c000059b9`: avoid shared compute buffers with tensor split (#34863).

The complete b13679 change set is bundled in the candidate measurements above;
the listed upstream commits were not isolated individually. In particular,
command-buffer reuse changes the baseline relevant to the Session 9 planner;
re-evaluate before extrapolating its results or expanding the experiment.
Port and validate the depth-mix, loop-controller and short-convolution fusions
for the new graph, isolate the regression, then repeat both model comparisons
and full correctness checks before promoting a rebase. The older commits remain
in the backup and research branches.

The local package database listed no relevant updates. No model service was
stopped; the GPU helper remained active. The final kernel journal check found
zero Machine Check matches. `sysinfo.txt` records the resumed environment.

Session handoff: [project PR #24](https://github.com/connor981332/alchemist-llm/pull/24).
