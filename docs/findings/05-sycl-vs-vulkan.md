# 05 — SYCL vs Vulkan

Same llama.cpp build (b13171), same models, back to back. SYCL: official prebuilt
`ubuntu-sycl-fp16-x64`, oneAPI 2026.2 runtime from Intel pip wheels (`intel-sycl-rt`, `mkl`,
`onemkl-sycl-blas`, `onednn`, `intel-cmplr-lib-rt`, `intel-openmp`), Arch `level-zero-loader` 1.34 and
`intel-compute-runtime` 26.40.

| Test (llama-bench) | Vulkan | SYCL |
|---|---|---|
| Inkling IQ3_XXS all-GPU, tg | **16.4** | 6.5 |
| Inkling IQ3_XXS all-GPU, pp512 | **312** | crash |
| Qwen4 Q4, `-ncmoe 20`, tg | **24.9** | 15.7 |
| Qwen4 Q4, `-ncmoe 20`, pp512 | **276** | crash |

## The crash
Every prompt-processing run aborted with a libstdc++ assertion
(`stl_vector.h: Assertion '__n < this->size()' failed`) from GCC 16 headers. Arch builds packages with
`_GLIBCXX_ASSERTIONS`, while the llama.cpp binary is built on Ubuntu with Intel's compiler, so the
failing code is most likely in an Arch-built component (compute runtime or Level Zero loader). Not
confirmed. Toggling `GGML_SYCL_ENABLE_DNN`, `GGML_SYCL_FA_ONEDNN`, `GGML_SYCL_ENABLE_MKL_FA`,
`GGML_SYCL_FA_DPAS`, `GGML_SYCL_DISABLE_GRAPH`, `GGML_SYCL_DISABLE_OPT` and flash attention did not help.

## Conclusion
Vulkan for Alchemist. Revisit SYCL only with a self-built backend against the distro's libraries,
and only if decode speed changes; SYCL MTP was also reported to give no speedup (llama.cpp #23533).
