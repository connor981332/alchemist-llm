#!/bin/bash
set -euo pipefail
B=${B:-/tmp/s8src/build/bin}
unset S8_NARROW S8_TRACE GGML_VK_PERF_LOGGER
for mode in control narrow; do
    if [[ $mode == narrow ]]; then export S8_NARROW=1; fi
    "$B/test-backend-ops" -b Vulkan0 2>&1 | gzip > "$mode.gz"
    zcat "$mode.gz" | tail -6
done
model=("$HOME"/.local/share/models/qwen4*/*00001*.gguf)
args=("$B/llama-bench" -m "$model" -ngl 99 -ncmoe 20 -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 0)
for run in control1 narrow1 narrow2 control2; do
    unset S8_NARROW
    if [[ $run == narrow* ]]; then export S8_NARROW=1; fi
    d=2048,16384,32768
    if [[ $run == *2 ]]; then d=32768,16384,2048; fi
    "${args[@]}" -n 64 -d "$d" -r 3 2>&1 | grep -E 'tg64|build:' > "$run.txt"
    S8_TRACE=1 "${args[@]}" -n 32 -d 2048 -r 1 2>&1 | grep '^S8 ' | gzip > "$run-host.gz"
    GGML_VK_PERF_LOGGER=1 "${args[@]}" -n 16 -d 2048 -r 1 2>&1 | grep -E '^MUL_MAT_VEC q8_0 m=(260|64) n=1 ' | gzip > "$run-device.gz"
done
