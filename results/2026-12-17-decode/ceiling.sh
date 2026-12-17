#!/bin/bash
set -euo pipefail
for m in inkling qwen4; do
  f=("$HOME"/.local/share/models/inkling*/*IQ3_XXS.gguf); args=(); cpu=0
  if [[ $m == qwen4 ]]; then
    f=("$HOME"/.local/share/models/qwen4*/*00001*.gguf); args=(-ncmoe 20); cpu=3.7
  fi
  for d in 2048 16384 32768; do
    tg=$(awk -v d="d$d" '$0 ~ ("tg64 @ " d " ") {s+=$(NF-3);n++}END{print s/n}' "$m"-base?.txt)
    GGML_VK_PERF_LOGGER=1 /tmp/ms29-instrument/build/bin/llama-bench -m "$f" -ngl 99 "${args[@]}" -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 0 -n 8 -d "$d" -r 1 > /tmp/ms29-perf 2>&1
    gzip -cn /tmp/ms29-perf > "perf-$m-$d.gz"
    python3 ../../scripts/decode_ceiling.py profile /tmp/ms29-perf --tg "$tg" --cpu-ms "$cpu" > "ceiling-$m-$d.txt"
  done
done
