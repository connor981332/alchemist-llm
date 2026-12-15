# Project Moonshot — A770 streaming and output projection, 2026-12-15

[Finding 23](../../docs/findings/23-a770-stream.md). The previous install is
fork-e22e09ea4 (b13312). Fetched upstream tags, saved alchemist-b13312-backup,
rebased 28 patches onto b13326 without conflicts (1390232b5). Only upstream change
under ggml/src/ggml-vulkan in that interval was 1c67757a4, circular PAD wrap_around
when padding exceeds size (#33624). No projection or memory path changes there.
No installation. No package upgrades indicated by the local pacman database for
the tracked components. No system changes. Both model services already stopped.
Desktop present. Helper active, only targets llama-server, floor 300 MHz, max 2400.

## Reproduction from the repository root

Use the fork checkout at the revision above. Run scripts/build-llama.sh --test.
With other GPU workloads stopped, cd here and run:

```sh
bash build.sh >build.txt
bash abba.sh
bash ceiling.sh
python3 summary.py >summary.txt
```

- sysinfo.txt records the installed version. environment.txt has package versions,
  helper state, active llama units, min/max MHz, i915 events, perf_stream_paranoid
  and Vulkan limits. No VK_KHR_performance_query advertised or DRAM bytes in those events.
- abba/ contains the installed vs rebuilt tg128 runs. ceiling.sh runs run.sh
  before collecting per-depth traces and uninstrumented tg64. No server change.
- build/ is disposable. stream.cpp reuses finding 22's Vulkan setup and timestamps.
  stage.py makes the two intermediate shaders from the fork. build.txt counts static
  OpLoad instructions after optimization, including non-weight loads.
- runN.txt columns are variant, workgroup size, useful bytes per dispatch, then
  eleven GPU times in microseconds per dispatch and check status. Each sample covers
  16 dispatches alternating copies, with compute barriers. Before timing, check
  both copies then warm up twice with 16 dispatches each. Check both again at end.
  pmN.txt has eleven lines per row in order (MHz, throttle, PL1, thermal, RC6 ms
  cumulative, sampled after the fence). Last line and power.txt are whole process
  samples including CPU reference generation and uploads.
- summary.py pools samples and uses only the final eight projections per model trace
  (excluding warmup and depth fill). profile-* uses finding 17 accounting with Qwen4's 3.7 ms CPU lower bound.

Runs 1–3 used the short warmup above. For runs 4–6, SOAK=1 restricts
the stream sweep, adds BLOCK and raises warmup to 96 batches. The small
matrix uses 512 dispatches per batch there. Extra PM columns are PL2,
PL4, PROCHOT, RATL, VR TDC and VR thermal alert. In this session we ran
the long warmups separately after the model benchmarks with
`RUNS="4 5 6" bash run.sh`. The original three runs preceded the addition
of BLOCK and SOAK. Both paths are in the final source.

- tests.txt is the sanitized build/test tail. end.txt records active llama units
  and kernel Machine Check count. bytes-* repeats finding 17's GGUF accounting
  (same arguments as results/2026-12-13-a770-ceiling/NOTES.md). Use these GPU
  totals plus profile-* attention bytes for the roadmap. Profile totals alone
  miss weights such as the loop controllers.
- failed-block.txt and failed-pm.txt record the initial BLOCK validation failure.
  The host folded partials with XOR but compared to an additive CPU reference.
  Fixed that selection and reran all long tests. The fourth power.txt entry
  is the aborted run. No failed samples included.
- python3 energy.py >energy.txt runs a separate diagnostic. After OK the
  columns are wall ns, hwmon energy delta in microjoules and mean W, including
  warmup, host work and fences. For native.txt use
  `grep -E '^SIMD.*shader:|load.ugm.*bti\[0\]' build/intel.log`. Order is
  4/256, LINEAR, BLOCK, order, unpack, full. Each pipeline compiled once.
- no-mmvq.txt repeats the ceiling.sh Inkling depth-zero profile with
  GGML_VK_DISABLE_MMVQ=1. This affects other operations too.
