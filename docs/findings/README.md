# Project Moonshot findings

Each file is one finding: what we tried, the numbers, what we concluded, and caveats.
Raw output lives in `results/`. Numbers are from an A770 16 GB unless stated.

| # | Finding | Status |
|---|---|---|
| 01 | [Qwen4-35B-A3B hybrid MoE tuning](01-qwen4-hybrid-moe-tuning.md) | in use |
| 02 | [Context size and KV-cache quantization](02-context-and-kv-quantization.md) | in use |
| 03 | [Inkling 2 Mini: looped-layer-aware expert offload](03-inkling-looped-layer-offload.md) | in use; upstream candidate |
| 04 | [Decode is dispatch-overhead bound](04-decode-dispatch-overhead.md) | open research |
| 05 | [SYCL vs Vulkan](05-sycl-vs-vulkan.md) | concluded (Vulkan) |
| 06 | [Platform notes: FP4, drivers, Omarchy, agent output limits](06-platform-notes.md) | reference |
| 07 | [Self-built llama.cpp matches the official prebuilt](07-self-built-baseline.md) | concluded (use the fork as baseline) |
| 08 | [XMX (cooperative matrix): used for some quant types, at ~3% of peak](08-xmx-coopmat-usage.md) | concluded; leads to roadmap phases 2-3 |
| 09 | [At agent-sized contexts, attention dominates prompt processing](09-depth-batch-kernel-baseline.md) | concluded; sets phase 3 order |
| 10 | [Coopmat f32 matmuls cause the Inkling decode regression; `-ub 2048` is a trade-off for Qwen4](10-ub-service-and-coopmat-decode.md) | fix in the fork (upstream deferred); xe FA probe led phase 3 |
| 11 | [XMX flash attention for the q8_0 cache: prompts +47-75% at 32K; int8 XMX matmuls lose to DP4A](11-xe-flash-attention-q8-and-int8-xmx.md) | concluded; fork deployed to the services |
| 12 | [Decode: add+RMS-norm fusion fixed for Intel (+3.2% Inkling); small ops cost ~9 µs each](12-decode-add-rms-fusion-and-dispatch-cost.md) | phase 4 started |
| 13 | [Inkling decode +15.8% from four fusions; the cost is barriers on the critical path; xe FA scratch now planned for](13-inkling-decode-fusions-and-barriers.md) | phase 4 continues; placement recommendation open |
| 14 | [Inkling decode +27.7%: three more fusions and SIMD16 reductions on ANV; megakernel measured, MoE mat-vecs are the bigger target](14-inkling-fusions-simd16-and-megakernel-measure.md) | phase 4 continues; phase 5 deferred in favour of MoE mat-vec bandwidth |
| 15 | [Mat-vec kernels on Alchemist: shared-memory tables cap occupancy, MMVQ starves small products (Inkling decode +12.5%, Qwen4 +9.2%); Inkling placement applied](15-moe-matvec-occupancy-and-placement.md) | phase 4 continues; MoE kernels still below bandwidth |
| 16 | [Flash-attention decode spilled registers on Alchemist (Inkling decode +6.8%, +11.7% at 16K); long-context attention still compute-bound](16-flash-attention-decode-spills.md) | phase 4 continues; next: a long-context decode attention kernel |
| 17 | [Decode ceiling: both models at 27-30% of the bandwidth limit; half the gap is small dispatches, half is mat-vecs below bandwidth](17-decode-ceiling.md) | reference table, update each session |
| 18 | [Long-context decode attention: a 3-row tile (+1.8% at 32K); the dynamic-tap short conv fused (+1.6%)](18-fa-long-context-and-dynamic-short-conv.md) | phase 4 continues; next: dispatch count and MoE mat-vecs |
| 19 | [The Qwen4 service: GPU power management eats the fork's gain (+20% with the GPU held awake); depth mix + norm fused (+0.5% Inkling)](19-qwen4-service-power-management.md) | phase 4 continues; power-management option open for the maintainer |
| 20 | [Inkling's critical path: the KV rotation chains fused (+4.7% decode); the depth mix stays in one workgroup; MoE rows per workgroup no help](20-inkling-rotation-fusion-and-critical-path.md) | phase 4 continues; power knobs unmeasured (needs the maintainer's root helper) |
| 21 | [GPU power knobs on both services (forcewake + 2400 MHz floor: Qwen4 +25%, Inkling +11%); NVFP4 decoded with ALU ops (+1.7% Inkling)](21-power-knobs-and-nvfp4-alu-decode.md) | phase 4 continues; helper ready for the maintainer to install |
| 22 | [Dense q8_0 mat-vec rewritten lean (+4.2% Inkling, +3% Qwen4); Hadamard rotations as a fast transform (+1.8% Inkling); repacked weights measured, not worth it yet](22-lean-q8-matvec-fwht-and-repack-measure.md) | phase 4 continues; next: Qwen4's narrow q8_0 mat-vecs, dispatch count |
| 23 | [Sustained A770 reads reach 421 GB/s, Inkling Q5_K reaches 408](23-a770-stream.md) | next is Qwen4 perfect-draft verification |
| 24 | [Qwen4 perfect drafts and the eight-row boundary](24-perfect-draft.md) | seven perfect proposals reached 76–78 tok/s on a short answer prefix. Test real edit reuse next |
| 25 | [Coding turns, selective copying and validated replacements](25-coding-turns.md) | cached 32K edit 4.47 to 3.33 s. Prioritize prompt reuse and smaller edits |
| 26 | [Completed coding tasks, prompt checkpoints and CPU expert execution](26-agent.md) | 2.95× on four short edits, 1.65× with guided protocol fixed. Cold 60K still 203 s |
| 27 | [Generalization, imports and expert crossover](27-general.md) | 1.32× against a strong short patch baseline, 1.48× indexing versus exploration. Restored continuations diverged |
| 28 | [Real repositories: inference 1.24×, no representative 2×](28-realistic.md) | replay of identical work 1.24×, best agent pairing 1.59×, primary 0.88×. Checkpoints exact; divergence is batch cuts. Decode is now the larger half |
| 29 | [Decode and correct coding throughput](29-decode.md) | 1.55× adaptive guided, four drafts save 0.16% on replay, adaptive full-context device loss resolved in two configuration retests |
| 30 | [Plan a complete Qwen4 block](30-planner.md) | bounded guidance 1.42× on previous tasks, behind installed guidance. Isolated wins did not carry through to decode |
| 31 | [Plan Qwen4 expert boundaries and batch Vulkan reads](31-expert-boundary-plan.md) | experimental; short decode gains with parity checks, long request gain not established |
| 32 | [Pin the host experts and send smaller prompts to the GPU](32-pinned-offload.md) | coding-turn shapes -8.6%, cold 262K prompt -29%. Inkling regression fixed on b13681. Not deployed |
| 33 | [A770 release check before Session 11](33-refresh.md) | b13719 passed 28,911 tests. Serial tg128 improved versus installed b13312 on both models |
| 34 | [Split a layer's experts between the GPU and the CPU](34-split-experts.md) | Qwen4 decode -24% with MTP3, replay 1.19× at equal VRAM. Overlap alone about 8%. A 52K prompt 5% slower. Prototype |
| 35 | [Can the split experts be used every day?](35-split-daily-use.md) | Long-prompt loss fixed, automatic memory budget, 65 min soak. Decode 1.42× at 262K, agent 1.23× correct steps per hour at the same number solved. Ready for a trial, not deployed |
| 36 | [Release check before Session 13](36-refresh.md) | Hold b13849. All 29,397 tests passed, Inkling tg128 −9.1% vs installed despite pp512 +9.8% |
| 37 | [Inkling's lost decode was a shader choice](37-iq-shader-choice.md) | b13850 fork: Inkling tg128 34.1 → 42.0 (b13728 41.5, installed 37.5), prompts kept, Qwen4 equal. New IQ integer shaders were picked where they are slower. 29,457 tests. Not deployed |
| 38 | [Inkling is ready for a placement experiment](38-session14-plan.md) | b13852 passed 29,457 Vulkan tests. Inkling IQ3_XXS tg128 42.0 vs 37.4 installed. IQ4_XS at full context still open |
| 39 | [Splitting Inkling's experts](39-inkling-split-experts.md) | IQ4_XS at 192K and equal peak VRAM: coding turns 1.35× (≤ 11,961 MiB) and 1.21× (≤ 14,144), cached follow-ups 1.24-1.45×, 63K cold prompts a tie. 29,460 tests. No agent run yet, not deployed |
| 40 | [Close Session 14 and test the agent next](40-session15-plan.md) | Recount confirms 1.35× and 1.21×. Fixed-length timing leaves task success open. Base b13871 passed 29,457 tests |
| 41 | [The Inkling split on real coding steps](41-inkling-split-agent.md) | 35.2 → 45.1 correct steps per hour (1.28×, about 1.2× for equal work), 12 vs 15 of 21 solved, not tied to the method in neighbour placements. Automatic budget ≤ 11,910 MiB at 194K, 66 min soak. Trial recommended, not deployed |
| 42 | [Inkling throughput held up. Default quality is still open.](42-session16-plan.md) | Recount confirms 1.28× correct steps per hour. The default split solved three fewer steps. Test fresh tasks before switching services |
| 43 | [Same quality on fresh tasks, but the split hung twice](43-inkling-split-fresh-tasks.md) | 27 vs 26 of 51 solved (+2.0 points, -9.6 to +13.9), 1.20× on tasks both solved. Two GPU hangs in 16 split servers, one with a wrong answer. Stay experimental, fix the hang first |
