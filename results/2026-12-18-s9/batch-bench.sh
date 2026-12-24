#!/bin/bash
set -euo pipefail
model=("$HOME"/.local/share/models/qwen4*/*00001*.gguf)
bin=${BIN:?}; out=${OUT:?}; mkdir -p "$out"
modes=(0 1 3 3 1 0)
for i in "${!modes[@]}"; do
 mode=${modes[$i]}
 GGML_MOONSHOT_PLAN="$mode" "$bin/llama-bench" -v -m "${model[0]}" -ngl 99 -ncmoe 20 -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 0 -n 128 -r 3 > "$out/$i-$mode.log" 2>&1
done
