# Repacked GPU layout for q8_0 / IQ3_XXS weights: design and measured value (not implemented)

## What was measured (standalone, `repack.cpp`, VRAM-resident, 256 dependent calls per variant)
Inkling's real shapes, weights in device-local memory, each call on a different copy (q8_0: >= 256 MB of copies;
IQ3_XXS: 8 random experts of 128 per call), barrier between calls as in the model. Every variant checked against a CPU
reference (max relative error 0). Per-token totals use Inkling's call counts (q8_0: 86 x 1024x2304, 72 x 3072x2304,
43 x 2304x3072, 33 x 384x2304; IQ3_XXS: 29 calls of 8 experts 2304x2304). The model's own times are the perf
logger's per-call times x 0.879 (the logger's serialization, finding 17); the harness reproduces them for the real
dequant shader (m = 1024: 15.1 vs 14.9 us; m = 384: 9.5 vs 9.4).

| dense q8_0, ms per token | |
|---|---|
| model today (dequant shader for m <= 1024, MMVQ above) | 4.33 |
| llama.cpp's dequant shader for all shapes (harness) | 5.0-6.9 by rows per workgroup |
| lean kernel, original 34-byte blocks (kept: `mul_mat_vec_q8_0_lean.comp`) | 3.54-3.62 |
| repacked (int8 values 16-byte aligned per row, fp16 scales apart), best of 8/16/32 values per thread | 3.32 |
| bandwidth ceiling for these bytes (uvec4 loads, no math) | 3.14 |

| IQ3_XXS MUL_MAT_ID, us per call (ms per token) | |
|---|---|
| model today (logger x 0.879) | ~91 (2.65) |
| replica of llama.cpp's kernel (16 threads per block, byte loads) | 98 (2.85) |
| same structure as the repacked kernel (32 values per thread) on the original 98-byte blocks | 89 (2.59) |
| repacked (64 index bytes / 32 sign bytes / fp16 scale in three arrays), 32 values per thread | 77 (2.23) |
| bandwidth ceiling (repacked loads only) | 58 (1.68) |
| grid from its buffer instead of shared memory | 122-129 (slower) |
| no grid lookup at all (timing only) | 106-112 (slower) |

## Verdict
- q8_0: the layout is worth ~0.27 ms per token beyond a lean kernel on today's blocks; the lean kernel takes ~0.7 of the
  ~1.0 ms that the repacked kernel would gain. IQ3_XXS: ~0.4 ms per token (91 -> 77 us per call). Together ~0.7 ms,
  below the ~1 ms bar for a change that touches every consumer of both types. Not implemented this session.
- IQ3_XXS is not bound by its grid lookups the way NVFP4 was: removing them makes the kernel slower, and reading the
  grid from its buffer too (the shared-memory fill and its barrier seem to space the workgroups' loads out usefully).

## The design, if it is revisited (e.g. once other costs are gone and 0.7 ms is ~4% of a token)
- **Same bytes, no second copy.** Per tensor: q8_0 = `[m*k int8 values][m*k/32 fp16 scales]` (nblk*34 bytes, exactly
  the original size); IQ3_XXS = `[nblk*64 index bytes][nblk*32 sign/scale bytes][nblk fp16 scales]` (nblk*98 bytes).
  Each array contiguous per row, so rows and experts stay addressable by offset.
- **Where:** a Vulkan "repacked weights" buffer type offered through `ggml_backend_dev_get_extra_bufts`, as the CPU
  backend does (CPU_REPACK). llama.cpp's loader only places a tensor there when `supports_op` for its consumers says
  yes. Today llama-model.cpp appends a GPU's extra buffer types *after* its default one, so the loader would need to
  prefer it (small loader change), or the backend keeps one buffer type and repacks in place in `set_tensor`.
- **Upload:** `set_tensor` repacks on the CPU when the write covers the whole tensor (the mmap path does,
  llama-model-loader.cpp: `ggml_backend_tensor_set(cur, data, 0, n_size)`). The direct-I/O / no-mmap path uploads in
  chunks (`ggml_backend_tensor_set_async` per buffer-sized piece): it would need a staging copy of the tensor or a GPU
  repack pass in place; `get_tensor` must un-repack.
- **Consumers to teach the layout:** one-token mat-vec (dequant shader, MMVQ), MUL_MAT_ID mat-vec, mul_mm / mul_mmq
  (prompts; coopmat and int8 paths), the to-f16 dequant used before large matmuls, get_rows (token embeddings), and
  cpy to f32. The KV cache (q8_0) is not a weight and keeps the block layout, so every q8_0 shader exists in both
  layouts and the pipeline is chosen by the tensor's buffer type.
- **Risk:** prompts. mul_mm loads 16-byte tiles already; a layout change there must be re-tuned and checked at pp512
  and 16K depth.
