# 37. Inkling's lost decode was a shader choice

[Reproduction and raw data](../../results/2026-12-30-s13/NOTES.md). The local fork moves to b13850 (`e511f7318`). **Not deployed or published.**
Follows [finding 36](36-refresh.md), which held the refresh back.

Inkling 2 Mini IQ3_XXS now generates 42.0 tok/s on current upstream, against 41.5 on the b13728 fork, 37.5 installed and 34.1 before the fix.
Prompts keep their gain, Qwen4 is unchanged, and all 29,457 Vulkan tests pass.

llama-bench tok/s, three repetitions, first and second order, q8_0 KV, flash attention. "Before" and "installed" ran earlier in the same session.

| | Installed b13312 | Fork b13728 | b13849 before | **b13850 fixed** |
|---|---:|---:|---:|---:|
| Inkling IQ3_XXS tg128 | 37.52 / 37.48 | 41.50 / 41.53 | 34.10 / 34.14 | **42.02 / 42.03** |
| Inkling IQ3_XXS pp512 | 444.8 / 444.8 | 470.9 / 469.0 | 488.1 / 488.2 | **485.2 / 484.9** |
| Qwen4 Q4_K_XL, 20 CPU MoE layers, tg128 | 28.04 / 28.20 | 30.29 / 30.11 | 30.41 / 30.98 | **31.16 / 30.86** |

That is 29.3 → 23.8 ms per Inkling token. Qwen4's pp512 swings by up to ±50 in three repetitions, so it was repeated with 36 samples per arm: medians average 309.4 on b13850 and 309.3 on b13728.

## The causes

The rebase was to blame: b13728, measured again, still gave 41.5. Three things, one at a time:

| Change | tg128 |
|---|---:|
| Candidate | 34.1 |
| IQ types back on the dequant shader | 41.2 |
| Router-weight MUL fused again | 41.2 |
| spirv-opt off | **42.0** |

**1. New integer shaders for the IQ types (nearly everything).** Upstream #34121 added MMVQ shaders for IQ2, IQ3 and IQ4_NL. Intel's rule picks MMVQ for any type it doesn't list, so
Inkling's experts left the shaders that finding 15 tuned. In the model, `iq2_s` went from 1.57 to 4.80 ms per token and `iq3_xxs` from 2.63 to 3.78. The likely reason is finding 15's:
the new shaders keep their lookup tables in shared memory, which limits how many threads run. That was not tested separately.

MMVQ isn't always worse. Microseconds, MMVQ → dequant, 2304 × 2304 (MoE: 8 experts):

| | 1 token | 2 | 4 | 8 |
|---|---:|---:|---:|---:|
| MoE `iq2_s` | 139 → **76** | 276 → **139** | 495 → **268** | 968 → **516** |
| MoE `iq4_nl` | 256 → **121** | 391 → **223** | 893 → **403** | 1678 → **802** |
| MoE `iq2_xs` | 82 → **69** | 140 → 131 | 265 → 248 | 508 → 486 |
| MoE `iq3_s` | **99** → 111 | **154** → 196 | **282** → 371 | **539** → 729 |
| Dense `iq2_s` | 30 → **14** | 34 → **20** | **42** → 97 | **107** → 410 |
| Dense `iq4_nl` | 30 → **15** | 32 → **16** | **39** → 55 | **51** → 565 |
| Dense `iq3_s` | 30 → **18** | **18** → 40 | **23** → 353 | **62** → 417 |

So on Alchemist `iq2_s` and `iq4_nl` use the dequant shader for MoE always and for up to two dense columns, and the other IQ2 and IQ3 types for one token only. One token of MoE `iq3_s` loses 12% by that rule;
no model here uses it.

**2. The lost fusion: real, but worth nothing by itself.** This was the suspect of finding 36. Upstream #35040 replaced hand-written fusions with generated ones, which the fork keeps off, so 44 `MUL`s per token
came back. Allowing just that one generated fusion restores b13728's 1,596 dispatches, but its kernel took 81 µs instead of the old 73, which ate the gain. All generated fusions together remain a loss (2,356 dispatches).

**3. The SPIR-V optimizer.** Without it, that kernel drops to 76 µs and the token's GPU time by 3%. Inkling decodes 1.6% faster and reads prompts about 0.5% slower. On b13728 the same switch *loses* 0.5%,
so check it again after large shader changes. The reason inside the Intel compiler is not known.

## Is the output still right?

- 29,457/29,457 Vulkan tests, 60 of them new: these IQ types at K = 2048, where the choice happens, and the folded-scale fusion for NVFP4 and FP8.
- KL from b13728 at one token per batch, 3 × 512 tokens of code: **0.0010** for the fixed build. b13728 itself is 0.0017 and 0.0028 away at batches of 4 and 512. The fixed build at 4 and 512: 0.0037 ± 0.0020 and 0.0020.
- Greedy text agrees for 440 characters, including the whole function, then differs in a line break and the wording of the explanation.

KL and greedy text were checked on the b13849 version. b13850 adds one upstream `TOP_K` commit and passed the full suite and the timings.

## With the service's settings

IQ4_XS, 14 CPU expert layers, 192K context, helper running, reasoning effort none, greedy, 256 tokens. tok/s in both orders, b13849 version:

| Prompt | | Installed | b13728 | Fixed |
|---|---|---:|---:|---:|
| 207 tokens | generation | 23.6 / 23.9 | 23.4 / 26.1 | **25.9 / 26.0** |
| 3,430 tokens | generation | 22.7 / 22.7 | 23.9 / 24.2 | **24.4 / 24.6** |
| | prompt | 357 / 357 | 306 / 342 | **374 / 374** |
| 10,110 tokens | generation | 21.9 / 22.0 | 23.0 / 23.6 | **23.2 / 23.7** |
| | prompt | 387 / 386 | 330 / 337 | **400 / 404** |

Against the installed build: generation +6 to +10%, prompts of 3K and more +3 to +5%. The b13728 fork was 4 to 15% *slower* than the installed build on these prompts, which pp512 on the IQ3_XXS model had hidden. The refresh removes that; which change did it was not isolated.

## Limits

One machine, one kernel and Mesa version. The rule for `iq2_xxs` and `iq3_xxs` at several tokens rests on one kernel run at 4 tokens. No agent run, no long context beyond 10K. Split experts were not touched: `moonshot-s12` is still on b13728.
