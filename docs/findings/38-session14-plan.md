# 38. Inkling is ready for a placement experiment

[Session 13](37-iq-shader-choice.md) isolated the largest loss. The shader choice alone brought
IQ3_XXS tg128 from 34.1 to 41.2 tok/s. Adding the router fusion barely changed that result.
The proposed shared-memory explanation remains untested. Reopening the fusion work can wait.

The [service measurements](../../results/2026-12-30-s13/raw/server.jsonl) answer a narrower
question. With IQ4_XS and 10,110 prompt tokens, fixed b13849 generated 23.2 and 23.7 tok/s,
versus 21.9 and 22.0 installed. The b13728 runs were 23.0 and 23.6. The strongest evidence
at that depth versus b13728 is in prompt processing (400 and 404 versus 330 and 337 tok/s).
The test configured 196,608 context and never filled it. Neither agent throughput nor the split
was measured. The Session 12 layer sweep changed VRAM usage.

## Release check

[Full logs and local diff](../../results/2026-12-30-s14-plan/NOTES.md). All 29,457 Vulkan0 tests
passed on b13852. Each cell shows llama-bench tokens/s over three repetitions, in execution order.
Flash attention, q8_0 KV and eight threads throughout. Qwen4 used 20 CPU MoE layers.

| Test | Installed | b13852 | b13852 | Installed |
|---|---:|---:|---:|---:|
| Inkling IQ3_XXS tg128 | 37.44 | 41.99 | 42.02 | 37.45 |
| Inkling IQ3_XXS pp512 | 444.62 | 486.16 | 485.41 | 444.71 |
| Qwen4 Q4_K_XL tg128 | 26.40 | 30.52 | 30.46 | 28.64 |
| Qwen4 Q4_K_XL pp512 | 266.03 | 314.50 | 295.36 | 326.91 |

Keep b13852 locally. Both models beat installed on tg128 in both orders. Qwen4 pp512 reversed
direction. No direct b13850 comparison, split benchmark or service run in this refresh.

[Session 14](../session-14.md) should measure whether CPU misses can overlap GPU work enough to
improve coding turns at equal peak VRAM. Count all three passes through layers 6–17 when pricing
expert use, but charge shared weights once. Recheck the baseline after the deferred kernel update.
