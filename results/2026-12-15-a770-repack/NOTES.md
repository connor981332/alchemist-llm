# 2026-12-15: repacked weights measured, lean q8_0 mat-vec, Hadamard rotations as a fast transform, rebase onto b13312

Conclusions: [finding 22](../../docs/findings/22-lean-q8-matvec-fwht-and-repack-measure.md). Environment: `sysinfo.txt`.
Fork `alchemist` rebased onto b13312 (backup `alchemist-b13298-backup`), no conflicts; full suite 26673/26673 right
after the rebase (`build-rebase.log`, trimmed to the summary) and 26717/26717 on the final build
(`test-backend-ops-final.log.gz`). Machine Check count 0 after the builds. The GPU helper `llama-gpu-awake`
(forcewake + 2400 MHz floor, `FORCEWAKE=1`) was installed during the session; it acts only on llama-server, so the
llama-bench runs here are without it; the deploy needle checks ran with it.

## Files
- `repack/`: standalone Vulkan harness for task 1 (`repack.cpp`, shader variants `q8.comp` / `iq3.comp`, `build.sh`,
  `DESIGN.md` = the repack design and verdict). `repack-run*.txt` are its runs in order (run 1-5 layout variants,
  6-13 the lean kernel's iterations); `repack-qwen-narrow.txt` the lean kernel at Qwen4's narrow q8_0 shapes with
  64-1024-thread workgroups (`QWEN=1`); `freq.log` the GPU clock during runs.
- `abba/`, `abba-*.log`: llama-bench A-B-B-A on one binary (`ab.sh`, `-p 512 -n 128 -d 0,16384 -r 2`):
  `q8lean` = `GGML_VK_Q8_LEAN=0` (base) vs 1; `fwht` = `GGML_VK_ROT_FWHT=0` vs 1 (Inkling). Both switches were removed
  after the runs.
- `perf-fwht0.txt` / `perf-fwht1.txt`: Inkling perf logger without / with the fast transform (ROT kernels).
- `perf-inkling-d0.txt`, `profile-inkling-d0.txt`, `perf-qwen4-d0.txt`: profiles of the build with both changes.
- `ceiling/`: inputs of the ceiling table (`ceiling.sh`, final build) and `profile-*.txt` from
  `scripts/decode_ceiling.py profile --tg <measured tg64>`.
- `stock-vs-fork.sh`, `stock-vs-fork/`: stock b13171 vs the previous install `fork-66940d611` (b13298) vs this
  session's build, order S O N N O S, both models, `-p 512 -n 128 -d 0,16384 -r 2`. Also the rebase check.
- `fork-patches/`: the two fork commits (lean q8_0, fast Walsh-Hadamard transform).
- `deploy/`: install log (`fork-e22e09ea4`), service needle checks (`needle-*.txt`: each service's exact arguments,
  findings 01-21 as a 100K-char prompt with a hidden fact, helper running, `gpu_pm_sample.sh` line). Qwen4: 37.5K
  tokens at 284 t/s, generation 29.3 t/s (284/609 drafts accepted), needle found, 2,322 MHz, RC6 0%, 161 W. Inkling:
  36.6K tokens at 351 t/s, 19.9 t/s, found, 2,214 MHz, 169 W. min freq 2400 while serving, 300 after stop (the helper
  let go). Prompts differ from last session's 29K, so these aren't a comparison. Both services left stopped, as found.

## Key numbers
| change | Inkling tg128 | Inkling tg128 @16K | Qwen4 tg128 | Qwen4 tg128 @16K | pp512 |
|---|---|---|---|---|---|
| lean q8_0 mat-vec | 35.85 -> 37.37 (+4.2%) | 32.95 -> 33.70 (+2.3%) | 27.31 -> 28.14 (+3.0%) | 26.58 -> 27.85 (+4.8%) | level |
| Hadamard as fast transform | 36.95 -> 37.60 (+1.8%) | 33.39 -> 33.85 (+1.4%) | not measured: Qwen4's rotations are 64x64 MUL_MATs outside the fused kernel (54 dispatches in 189 graphs), untouched | | level |

Repack verdict (ms per Inkling token): dense q8_0 model 4.33, lean kernel 3.54-3.62, repacked 3.32, bandwidth 3.14;
IQ3_XXS 2.65 -> 2.23 repacked. ~0.7 ms in total, under the 1 ms bar: not implemented.
