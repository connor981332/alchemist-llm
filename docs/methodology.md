# Benchmark methodology

Numbers are only useful if they can be compared. Every result in `results/` should follow this.

## Record the environment
Run `scripts/sysinfo.sh` and keep its output with the results. At minimum: GPU, kernel driver
(i915/xe), Mesa version, kernel, llama.cpp build number, CPU, RAM.

## Two levels of benchmark
1. **Kernel level: `llama-bench`** — repeatable, isolates the backend.
   `llama-bench -m MODEL -ngl 99 [-ncmoe N | -ot REGEX] -fa 1 -t 8 -p 512 -n 128 -r 2`
   Reports `pp512` (prompt tok/s) and `tg128` (generation tok/s) with variance.
2. **Server level: `scripts/bench_server.py`** against a running `llama-server` with the real settings
   (context size, KV type, MTP). Use a short (~9K token) and a deep (~60-70K token, `--needle`) prompt.
   This catches effects llama-bench misses: speculative decoding, context depth, real batch sizes.

## Rules
- Change one variable at a time; run the baseline in the same session (thermal state, driver, build).
- Stop other GPU users (including other model servers). The desktop compositor is fine; note it.
- Send an explicit `reasoning_effort` (Qwen4: `off`; Inkling: `none` — Inkling rejects `off`), or
  reasoning length will dominate timings.
- Report tokens per second from the server's own `timings`, not wall clock.
- Check output quality on any change that could affect it (KV quantization, new kernels): the needle
  test, and `test-backend-ops` from llama.cpp for kernel work.
- When a test crashes or misbehaves, record that as a result too.

## Harness
`scripts/bench.sh` does both levels in one command and writes `results/<session>/` with `sysinfo.txt`:
```bash
scripts/bench.sh -b prebuilt|fork|DIR -m MODEL -l LABEL -a "-ngl 99 -fa 1" \
    [--server "-ngl 99 -fa on -c 16384" --runs short,deep --effort none] [-s SESSION]
```
Reuse `-s SESSION` to put a baseline and a patch side by side, and alternate them (A-B-B-A).
`scripts/build-llama.sh [--test]` builds a llama.cpp checkout (default `~/Work/llama.cpp`) and runs
`test-backend-ops -b Vulkan0`. A self-built fork matches the official release (finding 07), but compare
a patch against the fork built from its parent commit, not against prebuilt numbers.

## Kernel level: model-shaped op benchmarks
For kernel work, `scripts/kernel_bench.sh -m MODEL -l LABEL` exports the exact ops of a model's prompt and
decode graphs (`test-export-graph-ops`, CPU only) and times them on the GPU (`test-backend-ops perf
--test-file`); `scripts/kernel_bench_summary.py A.kernel.txt [B.kernel.txt]` prints TFLOPS per op and
compares two runs. Seconds instead of minutes per iteration. Caveat: MUL_MAT_ID tokens are routed to experts
uniformly at random, while real routing is skewed, so in-model times can be higher (finding 09). Confirm
any kernel win with llama-bench.

## Depth
Agent prompts sit on top of 10-60K tokens of context. `llama-bench -d 16384,32768,65536` measures pp/tg
after that much context (filled once per test and cached across repetitions). Use the services' KV type
(`-ctk q8_0 -ctv q8_0`).

## Profiling
`GGML_VK_PERF_LOGGER=1 llama-bench ... -p 0 -n 16 -r 1 > perf.txt 2>&1`, then
`scripts/vk_profile_summary.py perf.txt` (decode: dispatch overhead). For prompt processing use
`-p 512 -n 0 [-d N]` and `scripts/vk_profile_classes.py perf.txt [--blocks N]` (time share and TFLOPS per
op class; N = graph splits per batch when experts are on the CPU). The logger inflates absolute times; use
proportions and dispatch counts.
