#!/usr/bin/env bash
set -euo pipefail
old="$HOME/.local/opt/llama.cpp/current"
new="${1:-$HOME/Work/llama.cpp/build/bin}"
for model in inkling qwen4; do
    extra=()
    if [[ $model == inkling ]]; then
        weights=("$HOME"/.local/share/models/inkling*/*IQ3_XXS.gguf)
    else
        weights=("$HOME"/.local/share/models/qwen4*/*00001*.gguf)
        extra=(-ncmoe 20)
    fi
    for arm in old new new old; do
        echo "$model $arm"
        "${!arm}/llama-bench" -m "${weights[0]}" -ngl 99 "${extra[@]}" -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 512 -n 128 -r 3
    done
done
