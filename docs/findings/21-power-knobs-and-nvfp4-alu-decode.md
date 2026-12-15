# 21. GPU power knobs measured on both services (+25% Qwen4, +11% Inkling held awake); NVFP4 decoded with ALU ops (+1.7%)

Session 2026-12-14 (evening), raw output in [`results/2026-12-14-a770-power-moe/`](../../results/2026-12-14-a770-power-moe/).
Fork `alchemist` rebased onto b13298 (three upstream ggml-vulkan commits, none on Intel; no conflicts; Inkling decode
level with the b13269 build: 35.53 vs 35.63 tok/s), Mesa ANV, i915, A770 16 GB. Full test suite 26602/26602.

## Short answer
- **The power knobs, measured (task from findings 19/20).** Qwen4 service with its exact arguments (MTP on, 256K, q8_0
  KV; experts of 28 blocks on the CPU), 735-token greedy generations, each state A-B-B-A against `default`:

  | state | Qwen4 tok/s | change | W generating | W idle |
  |---|---|---|---|---|
  | default | 28.3 | | 93 | 38 |
  | `slpc_ignore_eff_freq=1` | 28.2 | 0% | 91 | not measured |
  | `slpc_power_profile` power_saving | 17.6 | **-38%** | 64 | not measured |
  | min frequency 1800 MHz | 30.1 | +6% | 99 | 38 |
  | min frequency 2400 MHz | 32.0 | +13% | 120 | 38 |
  | forcewake held | 32.8 | +16% | 116 | 69 |
  | forcewake + 2400 MHz | **35.4** | **+25%** | 132 | 87 |

  Draft acceptance was identical in every run (479/768), so the differences are speed, not speculation.
  Inkling's service (IQ4_XS, 14 CPU expert layers) also gains: 20.0 -> 20.4 (floor 2400) -> **22.3 tok/s** (+11%,
  forcewake + 2400), 116 -> 143 W while generating.
- **Recommendation:** forcewake + a 2400 MHz floor, **only while llama-server is working**. It's the only option that
  keeps the whole gain (+25% Qwen4, +11% Inkling). Energy per generated token rises ~13% (3.3 -> 3.7 J). Held at idle it
  would cost +49 W, which the helper avoids by releasing after 2 s without work. The cheap variant is a 2400 MHz floor
  alone: +13% on Qwen4, no idle cost at all (the GPU still enters RC6 at idle with the floor set), +27 W while
  generating. `slpc_ignore_eff_freq` does nothing here; never use the power_saving profile for this workload.
  Helper: `scripts/llama-gpu-awake.sh` + `configs/systemd/llama-gpu-awake.service`, not installed (see "Installing").
- **NVFP4 mat-vec (task 2): kept, Inkling decode +1.7%** (tg128 35.17 -> 35.78, also +1.7% at 16K, prompts level; fork
  `66940d611`). The kernel looked up every E2M1 value and UE4M3 scale in shared-memory tables, and each of the 4,608
  workgroups of a decode MUL_MAT_ID filled the 256-entry scale table behind a barrier. Placed in fp16 bits, an E2M1
  nibble reads as 2^-14 times its value and a UE4M3 byte as 2^-8 times its value, subnormals included. That is exact
  where fp16 denormals are kept, and ANV can't flush them (`shaderDenormFlushToZeroFloat16 = false`); checked
  exhaustively for all 16 nibbles and 256 scale bytes. Per call 73 -> 58 µs from L2; in the model the NVFP4 experts
  went from 3.64 to 3.17 ms per token (144 -> 166 GB/s).
- **Rejected (task 2):**
  - IQ3_XXS grid indices read as 16-bit words instead of bytes: per call level (80.1 vs 79.7 µs).
  - One-subgroup workgroups for the MoE mat-vecs, now that NVFP4 has no table: slower for all three formats (NVFP4 73 vs
    58 µs, IQ3_XXS 100 vs 80, IQ2_S 254 vs 78).
  - Dense q8_0 rows per workgroup: 4 rows -2.0% tg, 1 row +0.15% (noise); 2 stays.
- **Rejected (task 3), short conv workgroup size:** 32-thread workgroups make the fused short conv 20% faster per call in
  the serialized profile (8.57 -> 6.90 µs) but tg128 is 0.2% slower (35.75 -> 35.67). With ops overlapping, more small
  workgroups compete with the neighbouring ops on the critical path. Another case of "judge by the token, not the
  logger".
- **Not done:** the repacked layout (task 2's main idea), the rest of task 3 (Q's rotation, MoE routing) and task 4.
  See "What it means".

## Method
- **Power:**
  - `scripts/gpu-pm-knobs.sh` (root, run by the maintainer) applied one state at a time from a control file;
    `results/2026-12-14-a770-power-depthmix/pm_ab.sh` drove a llama-server on port 8090 with the service's arguments;
  - each state got 2 generations between `default` states;
  - `scripts/gpu_pm_sample.sh` recorded the mean clock, RC6 share and board power (hwmon energy) per run;
  - idle power: 20 s per state with no server running.
  - Every knob was verified in sysfs before measuring and restored afterwards: min 300, ignore_eff 0, profile base.
- **Kernels:** `test-backend-ops perf --test-file` on Inkling's one-token MUL_MAT_ID ops (exported in finding 15),
  then llama-bench A-B-B-A with an env switch on one binary (`ab.sh`), switches removed afterwards. NVFP4 tests: all
  MUL_MAT and MUL_MAT_ID NVFP4 cases, then the full suite.

## Installing the helper (maintainer)
What runs as root: a bash loop that reads `/proc/<pid>/stat` of `llama-server` processes every 0.25 s. While they use
more than half a core it writes `rps_min_freq_mhz` (2400) and holds `i915_forcewake_user` open. After 2 s without
work it restores the floor and closes the file. On stop it restores both. Nothing else is written.
```
sudo install -m 0755 scripts/llama-gpu-awake.sh /usr/local/sbin/llama-gpu-awake
sudo install -m 0644 configs/systemd/llama-gpu-awake.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now llama-gpu-awake
```
Off: `sudo systemctl disable --now llama-gpu-awake`. Floor only: set `FORCEWAKE=0` in the unit's `Environment=`.
If the helper is killed with SIGKILL the floor stays at 2400 until reset. That costs nothing at idle, and
`echo 300 | sudo tee /sys/class/drm/card1/gt/gt0/rps_min_freq_mhz` resets it.

## What it means
- **Power management is the biggest lever left for the Qwen4 service:** +25% with no code. Every placement with CPU
  experts pays it, so judge kernel changes at the service placement with the helper running.
- **Table lookups in shared memory are expensive on Alchemist** (again, after finding 15's IQ grids): the NVFP4 decode
  was bound by them, not by DRAM. The MoE mat-vecs still run at 159-177 GB/s. What's left is the memory side: IQ3_XXS
  (98-byte blocks) and q8_0 (34-byte blocks) can only use 16-bit loads. The repacked layout (qs 16-byte aligned, scales
  apart) changes every consumer of the tensor type, and VRAM has no room for a second copy, so it's a project of its own.
- **Small latency-bound ops:** making one faster in isolation only pays if it shortens the critical path. Per-call
  logger gains don't carry over (short conv, as with the SIGMOID move in finding 19).
