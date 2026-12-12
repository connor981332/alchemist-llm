# 01 — Qwen4-35B-A3B: hybrid MoE tuning

**Model:** Qwen4-35B-A3B (35B total, 3B active; hybrid Gated DeltaNet + sparse attention), Unsloth
`UD-Q4_K_XL` (24.7 GB main file + 11.5 GB n-gram "engram" table kept in system RAM). llama.cpp
architecture `qwen4exp` (experimental).

## Result
- The model doesn't fit in 16 GB, so attention/shared weights stay on the GPU (`-ngl 99`) and some
  layers' experts run from system RAM on the CPU.
- **Let auto-fit place experts** (`--fit on --fit-target 1024`, no `-ngl`/`-ot`/`--n-cpu-moe`): it adapts
  to the context size. Manual `--n-cpu-moe` below 18 did not fit with 128K context.
- **MTP speculative decoding**, 3 draft tokens: `--spec-type draft-mtp --spec-draft-n-max 3`.
- **Threads = P-cores** (8). 16 threads was slower.

| Configuration (128K ctx, server) | Generation |
|---|---|
| no MTP | 20.9 tok/s |
| MTP, 2 drafts | 26.1 tok/s |
| MTP, 3 drafts | 28.4 tok/s |

llama-bench, Q4 file, varying experts in RAM (no MTP): `--n-cpu-moe 32` pp 215 / tg 18.0;
`24` pp 261 / tg 22.2; `18` pp 305 / tg 23.8. Baseline for comparison: qwen3-coder 30B-A3B Q4_K_M
with `-ncmoe 12`: pp ~465 / tg ~35.

## Caveats
- Generation slows as the conversation grows (log of a long session: average ~23 tok/s by 25K generated
  tokens, dips to ~16).
- Requesting more VRAM than available produced one Vulkan `ErrorDeviceLost`; no kernel GPU reset, card
  stayed healthy.
- Default reasoning effort is `high`, which is very token-hungry (see finding 06 on output limits).
