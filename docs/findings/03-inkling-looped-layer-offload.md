# 03 — Inkling 2 Mini: looped-layer-aware expert offload

**Model:** Inkling 2 Mini (Thinking Machines, 26.2B total / 3.4B active, 128 experts, 8 active).
24 layers; **layers 6-17 run three times per token** with shared weights (48 layer applications,
~5.4B effective active params). GGUF metadata: `inkling2_loop.loop.start = 6`, `loop.end = 18`,
`loop.count = 3` (read with `scripts/gguf_meta.py`). Files: Unsloth `Mainline_Support` GGUFs (the
root files need Unsloth's llama.cpp fork); needs llama.cpp >= b12611.

## The problem
`--n-cpu-moe N` offloads the experts of layers `0..N-1`. Past N=6 it reaches the looped layers,
whose experts then run on the CPU three times per token. llama.cpp's auto-fit uses the same
ordering.

## The fix
Offload only the single-pass layers' experts, keep looped layers on the GPU:
```
--fit off -ngl 99 --override-tensor 'blk\.(0|1|2|3|4|5|18|19|20|21|22|23)\.ffn_.*_exps\.=CPU'
```

| IQ4_XS, llama-bench | pp512 | tg128 |
|---|---|---|
| `--n-cpu-moe 4` | 311 | 15.4 |
| `--n-cpu-moe 8` | 257 | 14.3 |
| `--n-cpu-moe 16` | 176 | 10.5 |
| `--n-cpu-moe 24` | 148 | 6.5 |
| experts of layers 0-3, 20-23 on CPU | 274 | 14.7 |
| **experts of layers 0-5, 18-23 on CPU** | **246** | **14.1** |

This frees ~7 GB of VRAM for context at a ~14% speed cost vs all-on-GPU.
With this layout the IQ4_XS and Q3_K_XL files use nearly the same VRAM (7.7 vs 7.5 GB), so the
higher-quality IQ4_XS wins.

## Chosen server config
IQ4_XS, 192K context, q8_0 KV, `-ub 1024` (13.2 GiB VRAM). 256K fits only with `-ub 512`
(prompt ~15-25% slower, same generation speed).

| Inkling server config | Gen tok/s (short / 70K) | Prompt tok/s (short / 70K) |
|---|---|---|
| IQ4_XS 192K q8_0 ub1024 | 12.8 / 11.1 | 258 / 142 |
| IQ4_XS 256K q8_0 ub512 | 12.9 / 11.1 | 196 / 121 |
| IQ3_XXS all-GPU 64K q8_0 | 14.8 / — | 234 / — |

Needle at ~70K tokens: found (when given enough max_tokens; Inkling reasons even at effort `none`).

## Upstream opportunity
Teach llama.cpp's `--fit` / `--n-cpu-moe` to account for per-layer reuse (loop count) when choosing
which experts to offload.

## Notes
- Reasoning effort values: `none, minimal, low, medium, high (default), xhigh, max`; `off` is an error.
- Recommended sampling: temperature 1.0, top-p 1.0, top-k 0, min-p 0.
- Speculative decoding (DSpark drafter) is not in mainline llama.cpp yet (PR #32218; ~1.1-1.2x reported).
