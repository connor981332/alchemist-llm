# 06 — Platform notes

## No FP4
Alchemist has no FP4 hardware; llama.cpp reports `fp4: 0`. Integer quants are unaffected. NVFP4-only
builds (e.g. some "16 GB" Inkling repacks) still run via emulation, slower. Unsloth's UD files keep some
original NVFP4 expert tensors (~7% of Inkling decode time).

## i915 vs xe
DG2 runs on i915. The xe driver lists DG2 behind force-probe:
`i915.force_probe=!56a0 xe.force_probe=56a0` (unsupported; display risk if it's your only GPU).
Not tested. Expected impact on llama.cpp decode: small.

## Omarchy's local-model panel ignores i915 GPUs
Omarchy's local AI engine (0.22.0) treats i915 GPUs as "no GPU", has no Qwen4 recipe, and pins an older
llama.cpp container. Hence a self-managed llama.cpp service instead.

## Ollama
An old manual Ollama install (0.17.4) silently ran CPU-only despite `OLLAMA_VULKAN=1`; the packaged
0.40.x detects the A770 via Vulkan. If Ollama seems slow, check its log for `library=cpu`.

## Agent output limits and reasoning models
OpenCode reserves `limit.output` tokens of the context for each reply and passes it as the max tokens.
With Qwen4 at reasoning effort `high`, a 32K cap was consumed entirely by reasoning and the task ended
without writing anything. Use 64K, and/or lower reasoning effort for routine steps. If a custom model
has no `limit.output`, OpenCode falls back to 32,000.

## Serving to the LAN
`--host 0.0.0.0` plus `LLAMA_ARG_API_KEY_FILE` (one key per client device, one per line, `#` comments
allowed) and a firewall rule limited to the local subnet. `/health` stays unauthenticated.
