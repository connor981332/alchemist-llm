# 36. Restore Inkling decode before extending expert placement

Keep the working fork at b13728. The b13849 candidate passed all 29,397 Vulkan0 tests after a
descriptor-count fix. Inkling 2 Mini IQ3_XXS generated 9.1% fewer tokens per second than the installed
fork in the same session. Processing a 512-token prompt improved 9.8%. Qwen4 generation improved in
both orders, though its installed numbers varied. [Commands, logs and patch](../../results/2026-12-30-refresh/NOTES.md).

llama-bench tokens/s in execution order, three repetitions per cell, q8_0 KV, flash attention, eight
threads. Installed is e22e09ea4 on b13312. Candidate is a2b88f658 on b13849.

| Model and test | Installed | Candidate | Candidate | Installed |
|---|---:|---:|---:|---:|
| Inkling IQ3_XXS tg128 | 37.49 | 34.10 | 34.11 | 37.57 |
| Inkling IQ3_XXS pp512 | 444.86 | 488.58 | 488.14 | 444.68 |
| Qwen4 Q4_K_XL, 20 CPU MoE layers, tg128 | 25.64 | 30.68 | 29.78 | 28.20 |
| Qwen4 Q4_K_XL, 20 CPU MoE layers, pp512 | 309.56 | 299.03 | 311.74 | 320.57 |

The installed comparison includes many revisions. There was no direct b13728 comparison here.
The port dropped the NVFP4 folded-scale fusion when upstream replaced hand matmul fusions with
epilogues. That is a lead to test, not an established cause. See the [Session 13 prompt](../session-13.md).

No service, agent, IQ4_XS or split-expert performance measured here. Finding 35's IQ4_XS placement
sweep changed how much memory was available to weights. Once the baseline is stable, compare a split
against whole layers at equal peak VRAM and full service context.
