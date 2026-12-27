#!/bin/bash
# control.sh BINDIR LOGDIR : the non-coding prompts with whole layers against the split with the coding profile, after run.sh
cd "$(dirname "$0")"; export BIN=$1 LOGDIR=$2 LD_LIBRARY_PATH=$1; T=$2/profile-run; C=$(realpath ../../2026-12-25-s11/train.counts)
export GGML_OP_OFFLOAD_MIN_BATCH=288 LLAMA_UBATCH_MAX=4096 LLAMA_ADMIT=2 BASE='-c 262144 -b 8192 -ub 1024'
X="XARGS=-ngl 99 --fit off -ncmoe 40,LLAMA_HOT_MIB=auto,LLAMA_HOT_BALANCE=4096"
python3 -B "$T/coding.py" "$T/control.jsonl" other-heldout 192 2 3 "layers,GGML_MOONSHOT_PLAN=4,XARGS=--fit on --fit-target 5376" "code,LLAMA_HOT=$C,$X" "mixed,LLAMA_HOT=$PWD/mixed.counts,$X"
