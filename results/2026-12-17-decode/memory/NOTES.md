# Session 7 follow-up • adaptive memory

[Finding 29](../../../docs/findings/29-decode.md#adaptive-memory-follow-up) includes the tradeoff and recommendation. No production or driver changes. Services inactive at entry. No relevant package updates listed. Upstream moved to b13442. Backed up b13411 as alchemist-b13411-backup, rebased alchemist to 77a70aff4. Only ggml-vulkan change in range was ce8635e3e (shaderc optimization in debug builds). Full Vulkan0 passed 27426/27426 (backend.gz). Regression script from Session 6 with R=3 installed fork gave Inkling 38.17 vs 40.32 and Qwen4 26.22 vs 27.19 tg128 in two orders.

The memory comparison deliberately retains the original b13397 moonshot-ubatch binary, original model, 262144 context, MTP3 and token stream. The original log excerpt in incident.txt includes the Intel allocation error omitted by the first grep. Buffer sizes in buffers.txt come from shutdown logs (last pass per configuration). No failing configuration was relaunched.

## Reproduction

From here export W pointing to the prepared Session 6 workspace and TOKENS to its tok/all.json. Run with the same available memory (14659 MiB at preflight), no competing model servers and a fresh output directory. Fit changes placement with available memory. The residency watchdog in check.py is a sampled stop, not an allocation limit. Do not run with unrelated GPU workloads. The 8192 case came close to the desktop budget.

```bash
export PYTHONPATH="$PWD/../../2026-12-16-real"
python3 check.py "$W" 6400 8192 2048,16384,32768,262080 > headroom.jsonl
python3 check.py "$W" 5376 8192,4096,1024 2048,16384,32768,262080 > forward.jsonl
python3 check.py "$W" 5376 1024,4096,8192 262080,32768,16384,2048 > reverse.jsonl
python3 ../replay.py "$W" "$W/eval.jsonl.prompts.gz" replay.jsonl deployed explore deployed,bounded > replay.txt
gzip replay.jsonl
python3 verify.py
```

Use bounded.py with the same arguments as bench.py and inference name bounded to run tasks separately. The frozen bench.py and earlier results are unchanged. The deployment mode of probe.py now uses bounded for its research arm. Historical deployment.jsonl describes the original unsafe arm. Raw server logs and source prompts stay local.

Forward and reverse use independent servers, with four cold requests per process. Later requests may inherit high-water allocations. First content is timed from HTTP submission. The 262080 prompt leaves space for 16 generated tokens. Shorter requests generate 64. The test establishes capacity on repeated input, not long-range retrieval quality. Frequency, throttle fraction, CPU and GPU utilization, RSS and VRAM are in each row. Some intervals throttled. Results use a 4096 MiB desktop allowance against 16288 MiB physical capacity, not an imposed desktop load.
