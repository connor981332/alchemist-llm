#!/bin/bash
set -eu
for model in inkling qwen4; do
    args=()
    file="$HOME/.local/share/models/inkling-2-mini/Inkling-2-Mini-UD-IQ3_XXS.gguf"
    cpu=0
    if [[ $model == qwen4 ]]; then
        file="$HOME/.local/share/models/qwen4-35b-a3b/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf"
        args=(-ncmoe 20)
        cpu=3.70
    fi
    output=tg-$model.txt
    "$HOME/Work/llama.cpp/build/bin/llama-bench" -m "$file" -ngl 99 "${args[@]}" -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 0 -n 64 -d 0,16384,32768 -r 2 >"$output" 2>&1
    mapfile -t rates < <(awk '/tg64/ {print $(NF-3)}' "$output")
    depths=(0 16384 32768)
    for i in 0 1 2; do
        name=$model-d${depths[i]}
        python ../../scripts/decode_ceiling.py profile "../2026-12-15-a770-stream/perf-$name.txt" --tg "${rates[i]}" --cpu-ms "$cpu" >"ceiling-$name.txt"
    done
done
