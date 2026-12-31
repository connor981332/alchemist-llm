# 40. Close Session 14 and test the agent next

[Session 14](39-inkling-split-experts.md) answered the placement question. The [recount](../../results/2026-12-31-s15-plan/recount.txt)
pairs the same 12 prompts by run order at each ceiling. The split won all 48 comparisons.
The low-ceiling split averaged 77.123 seconds, correcting the earlier 76.9. The largest per-turn
difference between repeats was 0.0774 seconds. Neither correction changes the rounded speedups.

| Ceiling | Whole layers, seconds | Split, seconds | Speedup | Measured peaks, layers / split |
|---|---:|---:|---:|---:|
| Lower | 103.903 | 77.123 | 1.35× | 11,959 / 11,961 MiB |
| Service placement | 90.322 | 74.591 | 1.21× | 14,144 / 14,136 MiB |

The one near-full run at the lower ceiling recovered the hidden line on both arms. The 63K cold
turn at the higher ceiling lost 0.81 seconds. That warrants tracking, but the lower ceiling is
the priority while the machine is remote. The Qwen4 rerun on the final split was one order only.

Three limits determine [Session 15](../session-15.md).

- The timing harness forced 128 tokens. Only two of the 48 paired text hashes matched. Different
  wording alone says nothing about correctness. Let hidden tests score the actual edits and count
  time spent on failures.
- The hand-picked placement bypassed reserve and scratch estimates. Test automatic sizing under
  12,192 MiB before an extended run. The 250 ms memory sampler can miss short peaks.
- Prompt and follow-up measurements used different thresholds from the 12-turn runs. Freeze one
  configuration before judging performance or quality. Keep the clock helper active for both arms.

## Release check

[Logs and reproduction](../../results/2026-12-31-s15-plan/NOTES.md). llama-bench tokens/s in run order,
three repetitions per cell, flash attention, q8_0 KV and eight threads. Qwen4 used 20 CPU MoE layers.

| Test | Installed | b13871 | b13871 | Installed |
|---|---:|---:|---:|---:|
| Inkling IQ3_XXS tg128 | 37.46 | 42.06 | 42.04 | 37.45 |
| Inkling IQ3_XXS pp512 | 444.83 | 486.46 | 485.82 | 444.74 |
| Qwen4 Q4_K_XL tg128 | 27.01 | 31.68 | 30.79 | 27.78 |
| Qwen4 Q4_K_XL pp512 | 254.03 | 296.45 | 315.16 | 317.10 |

Keep the local base on b13871. It passed 29,457 Vulkan tests and beat the installed build on
generation in both orders. Qwen4 prompt results varied. No direct b13852 comparison, IQ4_XS
service run or split port in this release check.
