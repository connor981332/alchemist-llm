#!/usr/bin/env bash
# Inkling and Qwen4: stock b13171, previous install fork-66940d611 (b13298), this session's build; order S O N N O S.
set -u
O=$(dirname "$0")/stock-vs-fork; mkdir -p "$O"
INK="$HOME/.local/share/models/inkling-2-mini/Inkling-2-Mini-UD-IQ3_XXS.gguf"
QW="$HOME/.local/share/models/qwen4-35b-a3b/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf"
declare -A BIN=([stock]="$HOME/.local/opt/llama.cpp/b13171/llama-bench" [old]="$HOME/.local/opt/llama.cpp/fork-66940d611/llama-bench" [new]="$HOME/Work/llama.cpp/build/bin/llama-bench")
i=0
for arm in stock old new new old stock; do
  i=$((i+1))
  "${BIN[$arm]}" -m "$INK" -ngl 99 -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 512 -n 128 -d 0,16384 -r 2 > "$O/$i-$arm-inkling.txt" 2>&1
  "${BIN[$arm]}" -m "$QW" -ngl 99 -ncmoe 20 -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 512 -n 128 -d 0,16384 -r 2 > "$O/$i-$arm-qwen4.txt" 2>&1
done
echo SVF-DONE
