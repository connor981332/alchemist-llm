#!/bin/bash
set -euo pipefail
fork=$HOME/Work/llama.cpp/build/bin
../../scripts/sysinfo.sh >sysinfo.txt
for bin in llama-bench "$fork/llama-bench" "$fork/llama-bench" llama-bench; do
  for model in inkling qwen4; do
    args=()
    file=("$HOME"/.local/share/models/inkling*/*IQ3_XXS.gguf)
    if [[ $model == qwen4 ]]; then
      file=("$HOME"/.local/share/models/qwen4*/*00001*.gguf)
      args=(-ncmoe 20)
    fi
    "$bin" -m "$file" -ngl 99 "${args[@]}" -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 0 -n 128 -r 2
  done
done > abba.txt 2>&1
bash ../2026-12-15-perfect/ceiling.sh
