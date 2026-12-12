# Alchemist hardware notes (what matters for LLMs)

Measured on an **Arc A770 16 GB** (DG2, PCI ID 8086:56A0), i915 driver, Mesa 26.3.1, Resizable BAR
enabled, with a 13th-gen Core i9 (8 P-cores) and 64 GB DDR5.

| Property | Value / status | Why it matters |
|---|---|---|
| VRAM | 16 GB GDDR6, ~560 GB/s rated | Fits a ~15 GB model, or attention + part of a bigger MoE |
| Usable VRAM | ~14.3 GiB free with a desktop running | The desktop compositor uses ~1.5 GiB on the same card |
| XMX matrix units | FP16/BF16/INT8/INT4, exposed via `VK_KHR_cooperative_matrix` | Detected by llama.cpp's Vulkan backend (`matrix cores: KHR_coopmat`); how much matmul work uses it is not measured yet |
| FP4 (NVFP4/MXFP4) | No hardware support (`fp4: 0`) | NVFP4 tensors are emulated (~7% of Inkling decode time) |
| FP8 | No | |
| BF16, integer dot product | Yes | |
| Resizable BAR | Needed for good host<->GPU transfers | Check `rebar: 1` in llama.cpp's device log |

## Practical consequences
- Integer quants (Q4_K_M, IQ4_XS, IQ3_XXS, UD-*) run natively; avoid MXFP4/NVFP4-labelled files
  when a K/IQ alternative exists.
- MoE models larger than VRAM work via expert offload to system RAM (CPU runs those experts).
  System RAM bandwidth and P-core count then matter; 8 threads (one per P-core) beat 16 here.
- Decode speed on small, all-on-GPU models is limited by per-dispatch overhead, not bandwidth
  (finding 04).
