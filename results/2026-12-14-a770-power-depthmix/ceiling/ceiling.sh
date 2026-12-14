#!/usr/bin/env bash
# Ceiling inputs: decode profiles (perf logger) and tg at 0/16K/32K depth, both models, final fork build.
set -u
cd "$HOME/Work/alchemist-llm"

O=results/2026-12-14-a770-power-depthmix/ceiling
B="$HOME/Work/llama.cpp/build/bin/llama-bench"
INK="$HOME/.local/share/models/inkling-2-mini/Inkling-2-Mini-UD-IQ3_XXS.gguf"
QW="$HOME/.local/share/models/qwen4-35b-a3b/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf"
scripts/sysinfo.sh > "$O/sysinfo.txt" 2>&1
for d in 0 16384 32768; do
  GGML_VK_PERF_LOGGER=1 "$B" -m "$INK" -ngl 99 -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 0 -n 8 -d $d -r 1 > "$O/perf-inkling-d$d.txt" 2>&1
  GGML_VK_PERF_LOGGER=1 "$B" -m "$QW" -ngl 99 -ncmoe 20 -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 0 -n 8 -d $d -r 1 > "$O/perf-qwen4-d$d.txt" 2>&1
done
for m in inkling qwen4; do
  if [ $m = inkling ]; then M=$INK; A="-ngl 99 -fa 1"; else M=$QW; A="-ngl 99 -ncmoe 20 -fa 1"; fi
  # shellcheck disable=SC2086
  "$B" -m "$M" $A -t 8 -ctk q8_0 -ctv q8_0 -p 0 -n 64 -d 0,16384,32768 -r 2 > "$O/tg-$m.llama-bench.txt" 2>&1
done
echo CEILING-DONE
