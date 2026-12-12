# The software landscape for LLMs on Intel Arc Alchemist (December 2026)

How the pieces fit, from the model file down to the hardware:

```
 client (OpenCode, curl, ...)  --OpenAI API-->  llama-server
                                                   |
                                     llama.cpp  (model formats, tokenizer, sampling, server)
                                                   |
                                     ggml       (tensor library, compute graph)
                                       |-- Vulkan backend --> Mesa ANV (Vulkan driver) --\
                                       |-- SYCL backend   --> oneAPI DPC++ --> Level Zero  >--> kernel driver (i915 / xe) --> GPU
                                       |-- OpenVINO backend --> OpenVINO runtime -------/
                                       `-- CPU backend (experts offloaded to system RAM run here)
```

## llama.cpp / ggml
The inference engine. Loads GGUF model files, runs the model, serves an OpenAI-compatible API.
Built on **ggml**, a tensor library with swappable backends. Very active community project; new
architectures (Qwen4, Inkling 2) usually land within days. Prebuilt Vulkan, SYCL and OpenVINO
Linux builds ship with every release.

## Vulkan (llama.cpp's Vulkan backend + Mesa ANV)
Vulkan is a cross-vendor graphics/compute API. llama.cpp's Vulkan backend is a set of compute
shaders (GLSL compiled to SPIR-V) that run on any vendor's GPU. On Linux, Intel GPUs run them
through Mesa's open-source **ANV** driver.
- Maintained mostly by two people (GitHub `0cc4m` and `jeffbolznv`, the latter at NVIDIA); tuned
  mainly on NVIDIA/AMD.
- **Fastest option on the A770 in our tests.**
- Reports `matrix cores: KHR_coopmat` on Alchemist (b13171): it detects the driver's
  `VK_KHR_cooperative_matrix`. How much of the matrix work actually runs on the XMX units, and how
  fast, is not measured yet (see roadmap item 1).

## SYCL (llama.cpp's SYCL backend + oneAPI + Level Zero)
SYCL is a Khronos C++ standard for heterogeneous programming; Intel's implementation (DPC++) is part
of **oneAPI**. It talks to the GPU through **Level Zero**, Intel's low-level GPU interface (roughly
analogous to CUDA's driver API).
- llama.cpp's SYCL backend is maintained (two code owners, one apparently from Intel; ~100 commits
  Oct-Dec 2026). Recent tuning targets Battlemage (B570/B580/B70).
- On our A770 it was 1.6-2.5x slower than Vulkan at decode and crashed on prompt processing
  (see finding 05).
- Needs the oneAPI runtime (available as Intel pip wheels) plus the distro's Level Zero loader and
  Intel compute runtime.

## IPEX-LLM (archived)
Intel's own LLM toolkit, built on the Intel Extension for PyTorch (IPEX), plus Intel-patched builds
of llama.cpp and Ollama. It was the recommended path for Arc for a while.
- **Archived January 28, 2026.** IPEX itself was archived too; Intel now points to upstream PyTorch
  ("XPU" device) instead. Its parent project BigDL was sunset in 2026.

## OpenVINO
Intel's maintained inference toolkit. llama.cpp ships an OpenVINO backend build. Not yet tested here.

## PyTorch XPU / vLLM on Intel
Upstream PyTorch now supports Intel GPUs directly. Server-oriented; not a practical path for
quantized GGUF models on a 16 GB card. Not tested here.

## Kernel drivers: i915 vs xe
Alchemist (DG2) is driven by **i915**. The newer **xe** driver lists DG2 but only behind
`force_probe` (unsupported). Intel's xe focus is Xe2 and later. Because llama.cpp submits work in
large batches, the kernel driver is unlikely to be the decode bottleneck; untested.

## Sources
- llama.cpp SYCL docs: https://github.com/ggml-org/llama.cpp/blob/master/docs/backend/SYCL.md
- IPEX-LLM (archived): https://github.com/intel/ipex-llm
- Phoronix on Intel sunsetting BigDL / IPEX-LLM: https://phoronix.com/news/intel-ending-bigdl
