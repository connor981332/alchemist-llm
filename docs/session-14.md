# Moonshot Session 14 prompt

Work autonomously on Project Moonshot Phase 4 in alchemist-llm. Follow AGENTS.md and read docs/roadmap.md first,
then docs/methodology.md, findings 03, 15, 34, 35, 37 and 38, and the
[Session 12](../results/2026-12-26-s12/NOTES.md) and [Session 13](../results/2026-12-30-s13/NOTES.md) archives.

**Can Inkling 2 Mini IQ4_XS finish real coding turns faster by splitting individual experts between CPU and
GPU at the same peak VRAM and 196,608-token context as whole-layer placement?** Aim for a working, tested
prototype and a measured decision this session. Finding 35's 22.4 → 30.2 tok/s used more VRAM. Finding 37's
42 tok/s was IQ3_XXS. Neither is the control.

**Remote operation.** The maintainer cannot unlock the encrypted disk remotely. Continue on the running
kernel. Defer OS and kernel changes, reboot, suspend, GPU resets and deliberate hang or device-loss tests until
the maintainer is home. Keep remote access and the desktop running. Do the normal upstream tag and package
checks, record sysinfo, and remeasure in this environment. Use local research builds and loopback servers.
Record which model services are active, stop competing model workloads for measurements and restore them on exit.
No deployment, fork publication or upstream submission. The Qwen4 service trial remains separate.

1. **Port and verify the existing split.** Keep local `moonshot-s12` (6939cff89 on b0544dd6c) intact.
   Create `moonshot-s14` from it and replay only the commits after b0544dd6c onto the validated
   `alchemist` base. Inspect conflicts in TOP_K, allocation, mat-vec selection and generated epilogues.
   Build every executable used. Run the full Vulkan0 suite and adapt Session 11's tpar.cpp and kl.cpp.
   Repeat a short paired Qwen4 check with Session 12's layers and split configurations, MTP3, 262144
   context, one fixed profile and identical prompts. Check parity, hits, peak memory, decode and one long
   prompt. Explain material changes from finding 35 before trusting the port. Do not chase exact old timings.

2. **Measure Inkling before choosing placement.** Start with [srv.sh](../results/2026-12-30-s13/srv.sh)
   and reproduce the 14 CPU expert layers (0–6 and 17–23), q8_0 KV, flash attention, batch and ubatch 2048,
   eight threads, one slot, greedy, effort `none`. Generate reproducible prompts if scratch inputs are missing.
   Compare the clean fork with the port's split disabled. Record actual tensor types, peak device and pinned
   memory, scratch, available headroom and CPU/GPU time. All 12 single-pass layers are already on the CPU.
   Physical layers 6–17 execute three times each. Record routing by layer and pass on separate training prompts.
   Count shared weight bytes once and each actual invocation once. Compare a static profile concentrated on
   6 and 17 with one ranked across layers by avoided CPU time per byte, including displaced GPU experts.
   Use held-out traces to choose a first budget. A hit-rate estimate alone cannot decide turn time.

3. **Implement the minimum correct split.** Inspect src/models/inkling2.cpp and build_moe_ffn in
   src/llama-graph.cpp. Support fused gate/up weights and SITU on the host with the model's two beta
   parameters, optional up clipping, routing bias, sigmoid selection, normalization and scaling as implemented
   by the reference. Verify the actual quantizations and strides. Reuse shared weights across loop passes,
   keep the feature opt-in and fall back safely for unsupported shapes. Start with single-token decode.
   Keep the existing prompt path where feasible. Test all-hit, all-miss and mixed routes, all three passes,
   short batches and the prefill/decode boundary. Compare expert outputs and logits/KL against the unsplit
   reference and its own batch variation. Inspect greedy differences. Run the full Vulkan suite and Qwen4
   regression checks again. Resolve unexplained divergence before timing.

4. **Compare at equal memory.** Set a common peak ceiling no higher than the measured whole-layer control
   and the safe desktop limit, whichever is lower. Account for all staging, KV, scratch and resident weights.
   Do not assume Qwen4's automatic budget fits Inkling. If needed, reduce residency in both arms and keep the
   original service configuration as a separate reference. Check projected allocations before increasing
   depth, monitor actual memory, and stop before exhausting headroom. If 192K cannot fit safely, bound the
   shortfall and run a smaller matched comparison, explicitly leaving full context unverified.

5. **Decide on coding turns.** Run repeated llama-bench tg128 and scripts/bench_server.py comparisons
   in both orders, logging off, identical inputs and output budgets. Include short prompts, 10K and 52–60K
   cold prompts, cached follow-ups and a near-full-context check if safe. Use a separate streaming probe for first-token latency if needed.
   Report prompt rate, time to first
   token, decode ms/token, end-to-end turn time, spread, peak memory and hits by pass. Compare serialized
   and overlapped execution at identical residency. If the split loses, isolate host compute, synchronization,
   copies or displaced experts and test the largest measured cost. Keep negative results. Advance only on a
   repeatable turn-time win without unexplained quality, memory or long-prompt regressions.

Finish the roadmap checklist and alchemist-llm PR workflow. Archive sanitized patches, raw results,
profiles, commands and reproducible inputs. State what was measured, what remains unverified and which
experiment comes next. Flag baseline measurements to repeat after the eventual kernel update.
