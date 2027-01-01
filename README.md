# Project Moonshot

Running local LLMs well on **Intel Arc Alchemist** GPUs (A770 / A750 / A580 / A380): measured
tuning, reusable configs, benchmarking tools, and research into the software stack.

Alchemist cards are cheap and the 16 GB A770 has a lot of VRAM per dollar, but they are now a
second-class target: Intel's own LLM toolkit (IPEX-LLM) was archived in January 2026, and current
driver and SYCL work focuses on newer Xe2/Xe3 GPUs. Our measurements say the A770 is held back
mostly by **software**, not hardware. This project documents what works today and works on
closing the gap.

> Status: active. One machine (A770 16 GB), two models, 31 findings. Our llama.cpp fork roughly doubles
> decode speed on one of them (see below). Results from other Alchemist cards are very welcome — see
> [CONTRIBUTING.md](CONTRIBUTING.md).

## [Project Moonshot research](docs/moonshot.md)

How fast could a 16 GB Arc A770 run a modern language model if we designed the
whole inference system for it? Our target is to halve the time for representative
coding turns. The production llama.cpp fork remains the reference.
[Session 8](docs/findings/30-planner.md) found that bounded adaptive batching
trailed the installed guided agent on correct steps per hour. [Session 9](docs/findings/31-expert-boundary-plan.md)
implemented an experimental Qwen4 cross-device plan and batched CPU expert inputs.
Short serial decode improved in noisy tests; a longer MTP request showed no
convincing end-to-end gain. Full-context and coding-task validation remain open.
[Session 10](docs/findings/32-pinned-offload.md) pinned the host experts, moved smaller prompts to the GPU and batched the CPU
transfers: a replay of coding-turn sizes fell from 171 to 157 s and a cold 262K-token prompt from 934 to 659 s. Not deployed.
[Session 11](docs/findings/34-split-experts.md) splits each layer's experts between the GPU and the CPU, which work at the same time: against
Session 10's configuration, Qwen4 decode took 24% less time with MTP and the replay ran 1.19× faster. A 52K-token prompt was 5% slower. A prototype.
[Session 12](docs/findings/35-split-daily-use.md) fixed that loss, made the memory budget automatic and tried to break it. Decode is 1.42× Session 10's configuration at 262K, and
an agent on 21 real steps got 1.23× as many correct steps per hour, with the same number solved. Ready for a trial, not deployed.
[Session 14](docs/findings/39-inkling-split-experts.md) did the same for Inkling IQ4_XS: at equal peak VRAM and 192K context, held-out coding turns run 1.21× to 1.35× as fast,
and 63K-token cold prompts are a tie. [Session 15](docs/findings/41-inkling-split-agent.md) ran the agent: 1.28× as many correct steps per hour, with 12 against 15 of 21 steps
solved. Nearby placements reversed that difference. On 51 fresh tasks
([Session 16](docs/findings/43-inkling-split-fresh-tasks.md)) it solved 27 against 26 and was 1.20× as fast on tasks both solved, but its server hung twice. The split remains experimental.

[Finding 23](docs/findings/23-a770-stream.md) measured sustained Vulkan reads
at 421 GB/s and Inkling’s Q5_K output at 408 GB/s. [Finding 24](docs/findings/24-perfect-draft.md) measured
76–78 tok/s on a short Qwen4 answer prefix with seven perfect proposals, versus 30–31 with MTP.
Replaying actual MTP acceptance lengths for free reached 35–37. [Finding 25](docs/findings/25-coding-turns.md)
measured synthetic coding turns. Selective copying helped cached file edits. Cold 32K prefill
dominated, and returning a small validated replacement saved more on a short edit.

[Finding 26](docs/findings/26-agent.md) measures edits through passing tests. Four short tasks
took 44 s with whole files and 15 s with validated replacements, automatic testing and a
different expert policy. A cold 60K task still took 203 s. No deployment change.

[Finding 27](docs/findings/27-general.md) compares stronger patch baselines. Ten short
tasks repeated twice improved 1.32× at equal completion. Reading callers and imports
beat directory exploration 1.48× on five synthetic repositories. A representative
2× remains open.

[Finding 28](docs/findings/28-realistic.md) runs agents on 21 held-out steps from real repositories
(Python, C, C++, Rust, JS/TS). Replaying identical requests, a research build with an adaptive
ubatch was 1.24× faster (prefill 1.55×, decode unchanged). The best agent and inference pairing
reached 1.59× correct steps per hour. The predeclared index combination regressed to 0.88×.
[Finding 29](docs/findings/29-decode.md) remeasured four pairings twice. Adaptive guided reached 1.55×, but the adaptive server lost the Vulkan device at full context. A smaller cap with more memory headroom passed both full-context retests. Production is unchanged.
Checkpoint restore is exact. No representative 2×; decode is now the larger half.

## What works today (A770 16 GB, llama.cpp Vulkan, Linux)

| Model | Setup | Context | Output | Prompt |
|---|---|---|---|---|
| Qwen4-35B-A3B (Unsloth UD-Q4_K_XL) | hybrid MoE offload (auto-fit), MTP x3, q8_0 KV | 256K | ~23 tok/s | ~290 tok/s (9K) / ~200 (62K) |
| Inkling 2 Mini (Unsloth UD-IQ4_XS) | **looped-layer-aware** expert offload, q8_0 KV, `-ub 2048` | 192K | ~19 tok/s (11K) / ~18 (81K) | ~375 tok/s (11K) / ~305 (81K) |

Measured 2026-12-13 with each service's exact settings and our llama.cpp fork (branch `alchemist` of
connor981332/llama.cpp, installed with [`scripts/install-fork.sh`](scripts/install-fork.sh)); `scripts/bench.sh
--server`, two runs each ([`results/2026-12-13-a770-stock-vs-fork/`](results/2026-12-13-a770-stock-vs-fork/)).
Ready-to-use configs are in [`configs/`](configs/); the reasoning and raw numbers are in
[`docs/findings/`](docs/findings/) and [`results/`](results/).

## Gains over stock llama.cpp

Official llama.cpp b13171 Vulkan release ("stock") against our fork, same day, same settings, runs ordered
stock-fork-fork-stock (means of the two runs each). The llama-bench rows were re-measured 2026-12-15 on the fork
rebased onto b13312 ([finding 22](docs/findings/22-lean-q8-matvec-fwht-and-repack-measure.md)); the service rows are
from 2026-12-13.

**Benchmark settings** (llama-bench, q8_0 KV, flash attention; Inkling UD-IQ3_XXS all on the GPU, Qwen4 UD-Q4_K_XL
with the experts of 20 layers on the CPU):

| | stock | fork | change |
|---|---|---|---|
| Inkling decode (tg128) | 16.2 tok/s | 37.6 | **+132% (2.32x)** |
| Inkling decode at 16K context | 15.1 | 33.9 | **+124%** |
| Inkling prompt (pp512) | 317 | 446 | +41% |
| Inkling prompt at 16K context | 197 | 367 | +86% |
| Qwen4 decode (tg128) | 24.1 | 28.0 | **+17%** |
| Qwen4 decode at 16K context | 21.4 | 27.6 | +29% |
| Qwen4 prompt (pp512; ±5-15% between runs) | ~295 | ~315 | ~+7% |
| Qwen4 prompt at 16K context | 185 | 251 | +36% |

**The services** (llama-server with the settings in the table above; prompts of llama.cpp source code):

| | stock | fork | change |
|---|---|---|---|
| Inkling, 11K-token prompt: prompt / generation | 282 / 12.2 tok/s | 375 / 19.1 | +33% / **+57%** |
| Inkling, 81K-token prompt: prompt / generation | 138 / 10.1 | 305 / 17.7 | **+120%** / **+75%** (10.5 -> 4.9 min) |
| Qwen4, 9K-token prompt: prompt / generation | 257 / 24.4 | 291 / 23.0 | +13% / none |
| Qwen4, 62K-token prompt: prompt / generation | 169 / 24.8 | 202 / 22.6 | +20% / none |

Qwen4's service generation did not gain, and [finding 19](docs/findings/19-qwen4-service-power-management.md)
found why: at 256K context `--fit` puts the experts of 28 of its 41 blocks on the CPU, so the GPU idles while the CPU
works, and the GPU's power management (i915/GuC) lowers its clock and pays a wake-up per round trip. The fork's faster
kernels make the GPU idle more, so the clock drops further and the gain is lost. Measured on the services
([finding 21](docs/findings/21-power-knobs-and-nvfp4-alu-decode.md)): holding the GPU awake (forcewake) with a 2400 MHz
clock floor takes Qwen4's service from 28.3 to 35.4 tok/s (+25%) and Inkling's from 20.0 to 22.3 (+11%), for +27-39 W
while generating; a floor alone gives Qwen4 +13% and costs nothing at idle. A root helper that holds them only while
llama-server works is in `scripts/llama-gpu-awake.sh` (installed on the maintainer's machine since 2026-12-15). MTP and its 4-token batches are not the cause.

### Where the gains came from
**Configuration (no code changes)** decides what runs and how much context fits:

| choice | effect | finding |
|---|---|---|
| Vulkan backend, not SYCL | Inkling decode 16.4 vs 6.5 tok/s, Qwen4 24.9 vs 15.7; SYCL's prompts crashed | [05](docs/findings/05-sycl-vs-vulkan.md) |
| Qwen4: MTP speculative decoding, 3 drafts | server generation 20.9 -> 28.4 tok/s (+36%) | [01](docs/findings/01-qwen4-hybrid-moe-tuning.md) |
| q8_0 KV cache | twice the context in the same VRAM, 5-8% slower | [02](docs/findings/02-context-and-kv-quantization.md) |
| Inkling: experts of the looped layers stay on the GPU | 14.1 vs 10.5 tok/s with `--n-cpu-moe` | [03](docs/findings/03-inkling-looped-layer-offload.md) |
| `-ub 2048` | Inkling prompts +8-14%; Qwen4 prompts +20-36% but generation -16% | [09](docs/findings/09-depth-batch-kernel-baseline.md), [10](docs/findings/10-ub-service-and-coopmat-decode.md) |

**Code changes in the fork** account for all of the stock-vs-fork gains above. Each was measured on its own
(one binary, a switch for the old behaviour, A-B-B-A runs, `test-backend-ops` first):

| change | Inkling decode | Qwen4 decode | finding |
|---|---|---|---|
| scalar shader for f32 matmuls next to coopmat on Alchemist | +9.9% | = | [10](docs/findings/10-ub-service-and-coopmat-decode.md) |
| XMX ("xe") flash attention for prompts on discrete Alchemist with a q8_0 cache | prompts +75% at 32K | prompts +47% at 32K | [11](docs/findings/11-xe-flash-attention-q8-and-int8-xmx.md) |
| add+RMS-norm fusion enabled on Intel (it was a ggml bug) | +3.2% | = | [12](docs/findings/12-decode-add-rms-fusion-and-dispatch-cost.md) |
| Inkling op fusions (row clip, SITU, depth mix, short conv; ports of upstream CUDA) | +15.8% | = | [13](docs/findings/13-inkling-decode-fusions-and-barriers.md) |
| three more fusions; SIMD16 for norm shaders (ANV picked SIMD32, 3x slower) | +27.7% | +8% | [14](docs/findings/14-inkling-fusions-simd16-and-megakernel-measure.md) |
| mat-vec kernels: lookup tables out of shared memory, NVFP4 word loads, workgroup sizes | +12.5% | +9.2% | [15](docs/findings/15-moe-matvec-occupancy-and-placement.md) |
| flash-attention decode: a tile that spilled registers, more KV splits | +6.8% (+11.7% at 16K) | +3-6% | [16](docs/findings/16-flash-attention-decode-spills.md) |
| long-context attention tile; dynamic-tap short conv fused | +1.6% (+1.8% more at 32K) | = | [18](docs/findings/18-fa-long-context-and-dynamic-short-conv.md) |
| depth mix + next norm fused; KV rotation chains fused | +0.5%, +4.7% | = | [19](docs/findings/19-qwen4-service-power-management.md), [20](docs/findings/20-inkling-rotation-fusion-and-critical-path.md) |
| NVFP4 mat-vec: values and scales decoded with ALU ops instead of shared-memory tables | +1.7% | = (no NVFP4) | [21](docs/findings/21-power-knobs-and-nvfp4-alu-decode.md) |
| lean one-token q8_0 mat-vec; KV Hadamard rotations as a fast transform | +4.2%, +1.8% | +3.0%, = | [22](docs/findings/22-lean-q8-matvec-fwht-and-repack-measure.md) |

Most of what was lost came from the driver and the code mismatching on Alchemist, not from weak hardware:
subgroup sizes (ANV picks SIMD8/16/32 per shader unless told), register spills, shared-memory tables that capped
occupancy, and thousands of small dependent dispatches per token. **There is still a lot of room:** decode runs at
27-30% of the card's memory-bandwidth limit on both models ([finding 17](docs/findings/17-decode-ceiling.md)). None
of the fork's patches are upstream yet; they collect in the roadmap's Upstream backlog.

## Key findings so far

1. **Use llama.cpp's Vulkan backend.** It beat the SYCL backend on every test (Inkling 16.4 vs 6.5 tok/s,
   Qwen4 24.9 vs 15.7), and SYCL's prebuilt binary crashed on prompt processing on Arch.
   [finding 05](docs/findings/05-sycl-vs-vulkan.md)
2. **Hybrid MoE offload works well** for models bigger than VRAM; let llama.cpp's `--fit` place experts.
   [finding 01](docs/findings/01-qwen4-hybrid-moe-tuning.md)
3. **Quantize the KV cache to q8_0** to double context almost for free (256K at ~the VRAM of 128K f16).
   [finding 02](docs/findings/02-context-and-kv-quantization.md)
4. **Looped models need custom placement.** Inkling's middle layers run 3x per token; keep those on
   the GPU and offload the single-pass layers' experts: 14.1 vs 10.5 tok/s. `--fit` doesn't know this yet.
   [finding 03](docs/findings/03-inkling-looped-layer-offload.md)
5. **Decode is dispatch-overhead bound.** ~5,200 GPU dispatches per Inkling token; 71% of GPU time
   is tiny ops averaging ~11 us. File size barely changes speed.
   [finding 04](docs/findings/04-decode-dispatch-overhead.md)
6. **XMX is used only for some quant types, and slowly.** Coopmat runs IQ1/IQ2/IQ3_XXS, NVFP4, BF16 and F16 matmuls on XMX
   (+41% Inkling prompt speed) but at 3-5 TFLOPS of a ~138 TFLOPS peak; K-quants and Q8_0 use int8 dot products
   on the vector units instead, and flash attention never uses XMX. [finding 08](docs/findings/08-xmx-coopmat-usage.md)
7. **A self-built llama.cpp matches the official release** (same commit, within noise), so patches can
   be measured against our fork. [finding 07](docs/findings/07-self-built-baseline.md)
8. **At agent-sized contexts, attention dominates.** Prompt speed halves by 32K tokens of context; flash
   attention is then 57-71% of GPU time. [finding 09](docs/findings/09-depth-batch-kernel-baseline.md)
9. **Coopmat's decode slowdown on Alchemist comes from its f32 matmuls.** Using the scalar shader for just
   those gives +9.9% Inkling decode with coopmat's prompt gain kept (patch in our llama.cpp fork). In the real
   Qwen4 service, `-ub 2048` speeds prompts 20-36% but costs 16% generation, because `--fit` then moves more
   experts to the CPU. Forcing Intel's existing "xe" flash attention path on for the A770 speeds prompts at 32K
   context by +41-140% (f16 KV only so far). [finding 10](docs/findings/10-ub-service-and-coopmat-decode.md)
10. **XMX flash attention works on the A770 with the services' q8_0 cache.** In the fork, Intel's "xe" flash
   attention path runs prompts on discrete Alchemist (K/V dequantized to f16 first): prompts at the services'
   exact settings +93% (Inkling, 81K tokens) and +19% (Qwen4, 62K), all tests pass, perplexity unchanged. int8
   XMX matmuls, ported from the AMD shader, are correct but half the speed of today's DP4A path (register
   spills at SIMD8). [finding 11](docs/findings/11-xe-flash-attention-q8-and-int8-xmx.md)
11. **An Intel-disabled decode fusion was a ggml bug, not a driver bug.** The add+RMS-norm fusion assumed a
   fixed subgroup size; ANV picks SIMD8/16/32 per shader. Requiring the size fixes it: Inkling decode +3.2%.
   Small ops still cost ~9 µs each, mostly waiting on the previous dispatch.
   [finding 12](docs/findings/12-decode-add-rms-fusion-and-dispatch-cost.md)
12. **Inkling decode +15.8% from four fused op chains** (row clip, SITU, depth mix, short conv; Vulkan ports of
   upstream's CUDA fusions). What they save is pipeline barriers on the critical path: 93% of decode barriers guard
   real dependencies, ~8 µs each. With every barrier dropped (timing only) decode would be ~1.9x faster.
   [finding 13](docs/findings/13-inkling-decode-fusions-and-barriers.md)
13. **Inkling decode another +27.7%, Qwen4 +8%; the biggest part was a subgroup size.** Three more fusions (loop
   controller, relative-position bias, MoE router weights for NVFP4) gave +9.5%. Then: ANV compiles the RMS-norm
   shaders for SIMD32 unless told otherwise, 3x slower than SIMD16 for one row; requiring 16 gave Inkling decode +14.7%
   and prompts +13.6%. A decode megakernel would gain less than fixing the MoE mat-vec kernels, which read
   expert weights at 52-155 GB/s of the card's ~560. (llama-bench; the table above isn't re-measured yet.)
   [finding 14](docs/findings/14-inkling-fusions-simd16-and-megakernel-measure.md)
14. **Inkling decode another +12.5%, Qwen4 +9.2%, from mat-vec kernels.** The IQ2 formats' lookup tables, copied to
   shared memory per workgroup, capped occupancy (IQ2_S experts 2.6x faster read from the buffer); NVFP4 was read a byte
   at a time; Qwen4's small q8_0 and q6_K products ran one subgroup per workgroup. Inkling's service now also puts
   layers 6 and 17's experts on the CPU and fits the VRAM budget at 195K tokens. (llama-bench; the table above isn't
   re-measured yet.) [finding 15](docs/findings/15-moe-matvec-occupancy-and-placement.md)
15. **Inkling decode another +6.8% (+11.7% at 16K context), Qwen4 +3-6%, from flash attention.** The decode
   attention tile put four query rows in one thread; ANV compiled it with 251 register spills, so a 256-cell call
   took 92 µs instead of 20. Long-context attention is still ~110 GB/s and compute-bound (18% of an Inkling token at
   32K). (llama-bench.) [finding 16](docs/findings/16-flash-attention-decode-spills.md)
16. **Decode runs at 27-30% of the memory-bandwidth ceiling on both models.** Inkling reads ~3.4 GB per token (122
   tok/s at 408 GB/s, measured 33); half the gap is ~1,480 small dispatches (~14 ms of a 30 ms token), half is weight
   mat-vecs at 186 GB/s on average. A table to update each session. (llama-bench, perf logger.)
   [finding 17](docs/findings/17-decode-ceiling.md)
17. **Long-context decode attention +18% at 32K cells (3-row tile), and the last Inkling short conv fused: Inkling
   decode +1.6% (+1.8% more at 32K).** Earlier kernel benchmarks had missed Inkling's attention bias. (llama-bench.)
   [finding 18](docs/findings/18-fa-long-context-and-dynamic-short-conv.md)

## Repository layout

```
docs/
  software-landscape.md   llama.cpp, Vulkan, SYCL, Level Zero, IPEX-LLM, OpenVINO: what each is
  hardware.md             Alchemist facts that matter for LLMs
  methodology.md          how to benchmark so results are comparable
  roadmap.md              goal, phases, current state and next session; read first
  findings/               one write-up per finding, with numbers and caveats
configs/                  systemd user units, server settings, helper script, OpenCode provider
scripts/                  benchmark harness, kernel benchmark, fork build/test, profiling, GGUF inspection, system info, updater
results/                  raw benchmark output, one folder per session/machine
```

## Quick start (Linux, systemd)

1. Install llama.cpp's official Vulkan build: `scripts/llama-update` (installs to `~/.local/opt/llama.cpp`,
   wrappers in `~/.local/bin`). For the gains above, then build and install our fork:
   `git clone -b alchemist https://github.com/connor981332/llama.cpp ~/Work/llama.cpp && scripts/install-fork.sh`
   (points the same `current` link at the fork; running `llama-update` again switches back to the official build).
2. Download a model (see the findings for which file and why).
3. Copy a settings file and unit, edit `MODEL=`:
   ```bash
   mkdir -p ~/.config/llama-server ~/.config/systemd/user
   cp configs/llama-server/qwen4.env.example ~/.config/llama-server/qwen4.env
   cp configs/systemd/llama-qwen4.service ~/.config/systemd/user/
   install -m755 configs/bin/llama-model ~/.local/bin/llama-model && ln -s llama-model ~/.local/bin/qwen4
   systemctl --user daemon-reload && qwen4 start
   ```
4. Point any OpenAI-compatible client at `http://127.0.0.1:8080/v1` (OpenCode example in `configs/opencode/`;
   drop its `apiKey` line if you didn't set up keys).

## License

MIT (see [LICENSE](LICENSE)) — the same license as llama.cpp, so code can move upstream freely.
