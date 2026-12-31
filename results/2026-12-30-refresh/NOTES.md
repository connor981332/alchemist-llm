# Pre-Session 13 release check

December 30 local time. No llama-server running. The desktop remained active. The running kernel
was 7.3.6-17. The package database showed linux-omarchy and headers 7.3.10-6 → 7.3.11-2.
Repeat the baseline after updating and rebooting.

Local fork backup alchemist-b13728-backup at b0544dd6c. Rebased onto b13849.
Upstream replaced hand matmul fusions with epilogues. Kept the new pipeline setup and the
Inkling matchers, dropped the obsolete hand-fusion patch e6ed82d (including its extra NVFP4
test case), and adjusted Xe HPG detection, shader IDs and prefill scratch selection.
The split research branch stayed at 6939cff89. No deployment or fork publication.

Upstream Vulkan changes from b13728 to b13849

- ec7af13de vulkan: add tile reuse flash attention shader for Intel Xe2 (#36067)
- 0d80acad2 vulkan: add missing ops for BF16 activations (#36041)
- c3c7c8e76 vulkan : fix quantize_q8_1 for subgroup sizes below 8 (#35980)
- 68ce80193 vulkan : use 2 rows for multi-column K-quant MMVQ on Intel Xe2 Mesa (#35836)
- 9c19a8afd vulkan: run ARGMAX as TOP_K with k = 1 (#35992)
- dd7095401 vulkan: split xe1 architecture enum and clean up xe path selection logic (#35529)
- 09213d699 vulkan: process multiple GATED_DELTA_NET columns per subgroup on Xe2 (#35987)
- c8805075f vulkan: add support for fp8 kv lightning indexer (#35945)
- fcce4079c vulkan: allocate host buffers per device (#35935)
- 99d0274ab vulkan: fix a race on the matmul tile selectors (#35902)
- 1a364a11f vulkan: widen packed IQ fields before variable shifts (#35595)
- 650531dc0 vulkan : check shaderc support for extensions used by the shaders (#35264)
- 34a4ddc9b vulkan: Replace hand fusions with epilogue for MUL_MAT (#35040)
- ed888499d vulkan: more rows for q8_0 dequant mat-vec on GCN when n > 1 (#34721)
- a7309679f vulkan: implement mmvq for iq2_xxs, iq2_xs, iq2_s, iq3_xxs, iq3_s and iq4_nl (#34121)

The first suite attempt on fabf5b2ce aborted in ggml-vulkan-common.h at the descriptor
count assertion during MUL_MAT. The lean q8_0 pipeline still requested five bindings.
a2b88f658 uses the shared mat-vec count (four). Reproduce from the fork root with a
Release Vulkan build and the installed b13312 fork as the old arm.

```sh
cmake --build build --target llama-server llama-bench test-backend-ops
build/bin/test-backend-ops -b Vulkan0 -j 12
bash ../alchemist-llm/results/2026-12-25-refresh/bench.sh "$PWD/build/bin"
```

- suite.gz contains the complete rerun, 29,397/29,397 passed.
- alchemist-on-b13849.diff.gz is the cumulative local ggml and test diff against b13849.
- bench.txt uses old for e22e09ea4 and new for a2b88f658. Both arms ran twice with three repetitions per run.
