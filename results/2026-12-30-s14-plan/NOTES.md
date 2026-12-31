# Release check before Session 14

Started December 30 local time. No llama-server was running. Desktop active. Running kernel
7.3.6-17, installed 7.3.10-6, linux-omarchy and headers 7.3.11-2 available. Kernel changes
and reboot deferred by the maintainer. Repeat measurements after the eventual update.

Backed up e511f7318 as alchemist-b13850-backup. Local b13852 port efdb27839.
The only upstream ggml-vulkan commit since b13850 was 328e4c927 (#35859), Intel Xe2
mat-vec optimization. It also changes column chunking and IQ3_S specialization on Intel.
Keep upstream constants for chunking and threads per block. Move the fork's IQ grid constants
to 6 and 7 and NVFP4 ALU selection to 5. The other commit, 9bee00577, affects OpenVINO.

Reproduce from the fork root with the native Release Vulkan build and installed e22e09ea4.

```sh
cmake --build build --target llama-server llama-bench test-backend-ops
build/bin/test-backend-ops -b Vulkan0 -j 12
bash ../alchemist-llm/results/2026-12-25-refresh/bench.sh "$PWD/build/bin"
```

The compressed diff is the cumulative local fork patch against refs/tags/b13852.
bench.txt uses old for installed and new for the candidate. Three repetitions per row.
