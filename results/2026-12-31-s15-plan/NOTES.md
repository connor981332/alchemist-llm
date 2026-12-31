# Before Session 15

Run `python3 recount.py` here to reproduce recount.txt from Session 14's archived f7a and f7b data.
Only s0–s5 and f0–f5 count. Exclude t3 and t3-next in f7b. The ratios divide mean total wall times.
Matching short hashes identify identical text for this audit only. They do not measure quality.

No active llama-server at the start. Desktop running, kernel 7.3.6-17. Kernel and header updates
to 7.3.11-2 deferred until the maintainer returns. No deployment, publication of fork branches or reboot.

Preserved efdb27839 as alchemist-b13852-backup. Rebased the local fork onto b13871 as 2fd5e202a.
The only ggml-vulkan change since b13852 was 621e704f5 (#34984), MoE cache lookup, fill and book ops.
The short-convolution patch now retains the cache-fill dependency handling and uses 64-bit write masks.
The cumulative patch against refs/tags/b13871 is compressed here. Session 14's split remains on b13852.

Reproduce from the fork root with the native Release Vulkan build. Old is installed e22e09ea4.
New is 2fd5e202a. See suite.gz and bench.txt.

```sh
cmake --build build --target llama-server llama-bench test-backend-ops
build/bin/test-backend-ops -b Vulkan0 -j 12
bash ../alchemist-llm/results/2026-12-25-refresh/bench.sh "$PWD/build/bin"
```
