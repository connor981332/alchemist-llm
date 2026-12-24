#!/bin/bash
set -euo pipefail
model=("$HOME"/.local/share/models/qwen4*/*00001*.gguf)
bin=${BIN:?}; out=${OUT:?}; profiler=${PROFILER:?}; mkdir -p "$out"
trials=(off0 on0 on3 off3 off3 on3 on0 off0)
for i in "${!trials[@]}"; do
 mode=${trials[$i]: -1}; preload=''
 [[ ${trials[$i]} == on* ]] && preload=$profiler
 GGML_MOONSHOT_PLAN="$mode" LD_PRELOAD="$preload" "$bin/llama-bench" -v -m "${model[0]}" -ngl 99 -ncmoe 20 -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 0 -n 128 -r 2 > "$out/$i-${trials[$i]}.log" 2>&1
done
