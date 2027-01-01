# Qwen4 MTP3 split against whole layers on held-out coding prompts, one order: does the port still work
. ${0%/*}/../env.sh; cd $SCRATCH; R11=$R/../2026-12-25-s11; export BIN=$BINS/bin-ink LD_LIBRARY_PATH=$BINS/bin-ink LLAMA_UBATCH_MAX=4096 LLAMA_ADMIT=2 BASE='-c 262144 -b 8192 -ub 1024'; P=$R11/train.counts; rm -f raw/qwen.jsonl
python3 -B $R11/coding.py raw/qwen.jsonl heldout 96 1 3 "layers,GGML_MOONSHOT_PLAN=4,XARGS=--fit on --fit-target 5376" "split,LLAMA_HOT=$P,LLAMA_HOT_MIB=auto,LLAMA_HOT_BALANCE=4096,XARGS=-ngl 99 --fit off -ncmoe 40" > raw/qwen.txt 2>&1; tail -4 raw/qwen.txt
