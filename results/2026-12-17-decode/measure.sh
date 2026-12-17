#!/bin/bash
set -euo pipefail
export PYTHONPATH=$PWD/../2026-12-16-real
export TOKENS=${TOKENS:-$W/tok/all.json}
B=${B:-/tmp/ms29-instrument/build/bin}
export BIN=$B/llama-server
for v in base double; do
    if [[ $v == double ]]; then export MS29_DOUBLE=1; fi
    "$B/test-backend-ops" -b Vulkan0 2>&1 | gzip -c > "backend-$v.gz"
    zcat "backend-$v.gz" | tail -6
done
unset MS29_DOUBLE
python3 probe.py "$W" profile > profile.jsonl
python3 probe.py "$W" width > width.jsonl
for model in qwen4 inkling; do
    file=("$HOME"/.local/share/models/inkling*/*IQ3_XXS.gguf)
    extra=()
    if [[ $model == qwen4 ]]; then
        file=("$HOME"/.local/share/models/qwen4*/*00001*.gguf)
        extra=(-ncmoe 20)
    fi
    for run in base1 double1 double2 base2; do
        unset MS29_DOUBLE
        [[ $run == double* ]] && export MS29_DOUBLE=1
        depth=2048,16384,32768
        [[ $run == *2 ]] && depth=32768,16384,2048
        "$B/llama-bench" -m "$file" -ngl 99 "${extra[@]}" -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 0 -n 64 -d "$depth" -r 3 > "$model-$run.txt" 2>&1
    done
done
for i in 20 24 28 32 32 28 24 20; do
    llama-cli --list-devices 2>&1 | grep Vulkan0
    "$B/llama-bench" -m "$HOME"/.local/share/models/qwen4*/*00001*.gguf -ngl 99 -ncmoe "$i" -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 0 -n 64 -d 2048,16384,32768 -r 2
done > placement.txt 2>&1
python3 probe.py "$W" deployment > deployment.jsonl
