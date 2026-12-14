#!/usr/bin/env bash
# A-B-B-A llama-bench with an env switch on one binary.
# Usage: ab.sh OUTDIR NAME "ENV_BASE" "ENV_NEW" model(inkling|qwen4) [extra llama-bench args...]
set -uo pipefail
out=$1; name=$2; envA=$3; envB=$4; m=$5; shift 5
bin=$HOME/Work/llama.cpp/build/bin
case $m in
  inkling) margs=(-m "$HOME/.local/share/models/inkling-2-mini/Inkling-2-Mini-UD-IQ3_XXS.gguf" -ngl 99 -fa 1) ;;
  qwen4) margs=(-m "$HOME/.local/share/models/qwen4-35b-a3b/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf" -ngl 99 -ncmoe 20 -fa 1) ;;
esac
extra=("$@"); [ ${#extra[@]} -eq 0 ] && extra=(-p 512 -n 128 -d 0,16384 -r 2)
mkdir -p "$out"
for arm in base new new base; do
  [ $arm = base ] && e=$envA || e=$envB
  echo "# $arm: $e" >> "$out/$name-$m-$arm.txt"
  env $e "$bin/llama-bench" "${margs[@]}" -ctk q8_0 -ctv q8_0 -t 8 "${extra[@]}" -o md 2>/dev/null | grep -E '^\| [a-z]' | grep -v '^| model' >> "$out/$name-$m-$arm.txt"
done
for arm in base new; do echo "== $arm"; grep -v '^#' "$out/$name-$m-$arm.txt" | awk -F'|' '{print $(NF-2), $(NF-1)}'; done
