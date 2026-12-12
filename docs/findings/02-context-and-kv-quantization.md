# 02 — Context size and KV-cache quantization

## Context memory cost (llama.cpp `llama-fit-params --fit-print on`)
| Model | f16 KV per 128K | q8_0 KV per 128K |
|---|---|---|
| Qwen4-35B-A3B | ~3.2 GiB | ~1.6 GiB |
| Inkling 2 Mini | ~4.4 GiB | ~2.3 GiB |

Every GiB of KV cache pushes a GiB of weights out of VRAM, so context competes directly with speed.

## Qwen4 sweep (server, MTP on, ~13.4 GiB VRAM in all cases)
| Setting | Gen tok/s (9K / 58K prompt) | Prompt tok/s (9K / 58K) | Needle |
|---|---|---|---|
| 128K, f16 KV | 27.5 / 28.2 | 272 / 187 | found |
| **256K, q8_0 KV** | **25.4 / 26.8** | **259 / 177** | found |
| 384K, q8_0 KV | 20.0 / 19.8 | 236 / 166 | found |

Without MTP, 256K f16 KV was clearly worst (15.8 / 16.8 tok/s vs 20.8 / 20.4 for 256K q8_0).

**Conclusion:** `-ctk q8_0 -ctv q8_0` roughly halves context memory with no measurable quality loss in
our tests (needle found; MTP draft acceptance unchanged at ~52-60%). 256K q8_0 costs ~5-8% speed vs
128K f16 and triples usable conversation space in an agent that reserves 64K for output.

## Caveats
- Measured with up to ~60K tokens in context; speed at 150K+ will be lower for every setting.
- One needle test per setting is a sanity check, not a quality benchmark.
