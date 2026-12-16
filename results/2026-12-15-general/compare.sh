set -eu
old=/tmp/ms27/old/build/bin/llama-bench
new=$HOME/Work/llama.cpp/build/bin/llama-bench
for bin in "$old" "$new" "$new" "$old"; do
 "$bin" -m "$HOME"/.local/share/models/inkling*/*IQ3_XXS.gguf -ngl 99 -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 0 -n 128 -r 3
done >backup.txt 2>&1
