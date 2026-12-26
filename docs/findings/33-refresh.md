# 33. A770 release check before Session 11

Keep b13719 as the local fork base. All 28,911 Vulkan0 tests passed. Serial generation was faster in both orders
against the installed b13312 fork. [Raw results and resolved INT8 patch](../../results/2026-12-25-refresh/NOTES.md).

Mean tokens/s across two llama-bench runs per build, three repetitions each, installed → rebased → rebased → installed.
Both used flash attention, q8_0 KV and eight CPU threads. Qwen4 used 20 CPU MoE layers.

| Model | Test | Installed e22e09ea4 | Rebased 71fe491ed | Change |
|---|---|---:|---:|---:|
| Inkling 2 Mini IQ3_XXS | tg128 | 37.48 | 41.50 | +10.7% |
| Inkling 2 Mini IQ3_XXS | pp512 | 444.67 | 471.09 | +5.9% |
| Qwen4 Q4_K_XL | tg128 | 27.71 | 30.14 | +8.8% |
| Qwen4 Q4_K_XL | pp512 | 309.54 | 306.55 | −1.0% |

Qwen4 prompt runs spanned 293.07–326.01 installed and 304.02–309.07 rebased. The direction reversed with order,
so a prompt regression is unresolved. These comparisons include all intervening fork changes. No direct b13681
comparison, MTP, server quality, agent evaluation, Xe2 hardware or experimental INT8 testing in this refresh.
The [Session 11 prompt](../session-11.md) covers restoring the separate research control.
