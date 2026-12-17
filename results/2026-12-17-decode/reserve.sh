#!/bin/bash
set -eu
for n in 26 27 28 28 27 26; do
    llama-cli --list-devices 2>&1 | grep Vulkan0
    /tmp/ms29-instrument/build/bin/llama-bench -m "$HOME"/.local/share/models/qwen4*/*00001*.gguf -ngl 99 -ncmoe "$n" -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 0 -n 64 -d 2048,16384,32768 -r 2
done
