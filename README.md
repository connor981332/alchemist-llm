# alchemist-llm

Running local LLMs well on **Intel Arc Alchemist** GPUs (A770 / A750 / A580 / A380): measured
tuning, reusable configs, benchmarking tools, and research into the software stack.

Alchemist cards are cheap and the 16 GB A770 has a lot of VRAM per dollar, but they are now a
second-class target: Intel's own LLM toolkit (IPEX-LLM) was archived in January 2026, and current
driver and SYCL work focuses on newer Xe2/Xe3 GPUs. Our measurements say the A770 is held back
mostly by **software**, not hardware. This project documents what works today and works on
closing the gap.

> Status: early. One machine (A770 16 GB), two models, one long session of measurements.
> Results from other Alchemist cards are very welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

## What works today (A770 16 GB, llama.cpp Vulkan, Linux)

| Model | Setup | Context | Output | Prompt |
|---|---|---|---|---|
| Qwen4-35B-A3B (Unsloth UD-Q4_K_XL) | hybrid MoE offload (auto-fit), MTP x3, q8_0 KV | 256K | ~23-27 tok/s | ~200-285 tok/s |
| Inkling 2 Mini (Unsloth UD-IQ4_XS) | **looped-layer-aware** expert offload, q8_0 KV, `-ub 2048` | 192K | ~11-13.5 tok/s | ~270-325 tok/s |

Speeds are with our llama.cpp fork (branch `alchemist` of connor981332/llama.cpp, installed with
[`scripts/install-fork.sh`](scripts/install-fork.sh)); prompt speeds for 9K-81K-token prompts. The official
b13171 build gives ~170-255 (Qwen4) and ~140-290 tok/s (Inkling) on the same prompts (finding 11).

Ready-to-use configs are in [`configs/`](configs/); the reasoning and raw numbers are in
[`docs/findings/`](docs/findings/) and [`results/`](results/).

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
   wrappers in `~/.local/bin`).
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
