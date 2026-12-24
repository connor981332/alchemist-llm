#!/bin/bash
set -u
models=("$HOME"/.local/share/models/qwen4*/*00001*.gguf)
qwen=${models[0]}
root=${OUT:?}
mkdir -p "$root"
for trial in 1 2 3 4 5 6; do
  case $trial in
    1) label=b13442; bin=${BACKUP:?}/bin/llama-bench; mode=0;;
    2) label=b13465; bin=${RESEARCH:?}/bin/llama-bench; mode=0;;
    3) label=generic; bin=${PLANNER:?}/bin/llama-bench; mode=0;;
    4) label=planned; bin=${PLANNER:?}/bin/llama-bench; mode=1;;
    5) label=special; bin=${PLANNER:?}/bin/llama-bench; mode=2;;
    6) label=special; bin=${PLANNER:?}/bin/llama-bench; mode=2;;
  esac
  GGML_MOONSHOT_PLAN=$mode "$bin" -v -m "$qwen" -ngl 99 -ncmoe 20 -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 0 -n 128 -r 3 > "$root/$trial-$label.log" 2>&1 || exit 1
done
for trial in 7 8 9 10; do
  case $trial in
    7) label=planned; bin=${PLANNER:?}/bin/llama-bench; mode=1;;
    8) label=generic; bin=${PLANNER:?}/bin/llama-bench; mode=0;;
    9) label=b13465; bin=${RESEARCH:?}/bin/llama-bench; mode=0;;
    10) label=b13442; bin=${BACKUP:?}/bin/llama-bench; mode=0;;
  esac
  GGML_MOONSHOT_PLAN=$mode "$bin" -v -m "$qwen" -ngl 99 -ncmoe 20 -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 0 -n 128 -r 3 > "$root/$trial-$label.log" 2>&1 || exit 1
done
