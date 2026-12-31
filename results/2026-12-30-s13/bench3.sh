#!/usr/bin/env bash
# three-arm variant of results/2026-12-25-refresh/bench.sh: bench3.sh MODEL(inkling|qwen4) REPS NAME=BINDIR... (run in the given order, then reversed)
set -euo pipefail
model=$1; reps=$2; shift 2
extra=()
if [[ $model == inkling ]]; then w=("$HOME"/.local/share/models/inkling*/*IQ3_XXS.gguf)
else w=("$HOME"/.local/share/models/qwen4*/*00001*.gguf); extra=(-ncmoe 20); fi
arms=("$@"); order=("${arms[@]}")
for ((i=${#arms[@]}-1;i>=0;i--)); do order+=("${arms[i]}"); done
for a in "${order[@]}"; do
  t=$(date +%s); echo "## $model ${a%%=*}"
  "${a#*=}/llama-bench" -m "${w[0]}" -ngl 99 "${extra[@]}" -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 512 -n 128 -r "$reps" 2>&1 | grep -E 'pp512|tg128|build:|error|abort'
  echo "took $(( $(date +%s)-t ))s"
done
