#!/bin/bash
# kl.sh KL_BINARY MODEL CORPUS PROFILE TMPDIR : KL from CPU experts for ordinary GPU execution and the split, larger batches (640) and small ones.  EXTRA="NAME ENV=V ..." adds an arm
K=$1; M=$2; C=$3; P=$4; T=$5
for set in "1900 640" "640 1,4,64,200"; do set -- $set; r=$T/kl-ref.bin; rm -f $r; echo "tokens $1 batches $2"
  run() { n=$1; shift; env "$@" $K $M $C $N $B $r $n; }; N=$1; B=$2
  run cpu   GGML_OP_OFFLOAD_MIN_BATCH=1000000
  run gpu   GGML_OP_OFFLOAD_MIN_BATCH=1
  run split GGML_OP_OFFLOAD_MIN_BATCH=288 LLAMA_HOT=$P LLAMA_HOT_MIB=1150 LLAMA_HOT_BALANCE=4096
  [ -n "$EXTRA" ] && run $EXTRA
done; rm -f $r
