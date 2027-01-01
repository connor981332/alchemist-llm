# 42. Inkling throughput held up. Default quality is still open.

Close [Session 15](41-inkling-split-agent.md). It met its stated criteria for recommending
a reversible trial. Before switching the service, I recommend testing the default on fresh tasks.
That decision matters because a user may have one specific task to solve and no substitute for it.

[Recount from the archived logs](../../results/2026-12-31-s16-plan/audit.txt). The first pair
ran twice. Each arm solved the same steps in both repeats. The second pair was diagnostic only.

| Placement | Solved per run | Correct steps/hour | Visible passes failing hidden checks |
|---|---:|---:|---:|
| Pinned layers | 15/21 | 35.22 | 6/36 |
| Automatic split | 12/21 | 45.10 | 10/34 |
| Neighbour layers | 14/21 | 43.97 | 5/19 |
| Neighbour split | 15/21 | 64.11 | 4/19 |

The 1.28× primary result includes failures. The time on jointly solved steps also improved.
The guided harness ends the interaction after an edit passes visible tests. The last column measures
how often that stopping rule accepted an incorrect change. It cannot establish that the model
independently claimed success. The neighbour runs demonstrate sensitivity to placement. They cannot
rule out a loss for the exact automatic configuration that would run as a service.

The depth records peak at 11,910 MiB on the GPU, 282 MiB below the server ceiling. The driver
reported up to 17,292 MiB of resident system memory during that ladder. All 33 fixed checks
in the single-slot soak were stable. The agent sampler missed the loading peak. Use the faster
monitor during [Session 16](../session-16.md) and repeat the depth ladder after the port.

## Base release check

[Commands and raw evidence](../../results/2026-12-31-s16-plan/NOTES.md). llama-bench tokens/s in
execution order, three repetitions per cell, flash attention, q8_0 KV and eight threads. Qwen4
used 20 CPU MoE layers.

| Test | Installed | b13880 | b13880 | Installed |
|---|---:|---:|---:|---:|
| Inkling IQ3_XXS tg128 | 37.55 | 42.06 | 42.02 | 37.45 |
| Inkling IQ3_XXS pp512 | 444.69 | 486.48 | 485.54 | 444.88 |
| Qwen4 Q4_K_XL tg128 | 24.15 | 30.41 | 29.10 | 27.04 |
| Qwen4 Q4_K_XL pp512 | 215.20 | 306.32 | 288.12 | 250.55 |

Keep b13880 as the local base. All 29,485 Vulkan tests passed and generation beat installed
in both orders. Qwen4 timings were variable. No direct b13874 comparison or new split run.
