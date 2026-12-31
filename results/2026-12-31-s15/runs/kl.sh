# kl.sh TAG: distance of the whole model from the CPU, 2000 tokens. The reference has all the experts on the CPU, gpu uploads them, split is the placement of the session
. ${0%/*}/../env.sh; T=$1; cd $SCRATCH; export LD_LIBRARY_PATH=$BINS/bin-ink; M=$HOME/.local/share/models/inkling-2-mini/Inkling-2-Mini-UD-IQ4_XS.gguf; C=$IN/docs.txt; O=$SCRATCH/raw; K=${KS:-300,1,64,512,8,47,48,128}; REF=$SCRATCH/kl-ref.bin
[ -f $REF ] || GGML_OP_OFFLOAD_MIN_BATCH=1000000 ./kl $M $C 2000 $K $REF cpu > $O/kl-cpu-$T.txt 2>&1
GGML_OP_OFFLOAD_MIN_BATCH=1000000 ./kl $M $C 2000 300 $REF cpu-b300 > $O/kl-cpu300-$T.txt 2>&1 &
( ./kl $M $C 2000 $K $REF gpu > $O/kl-gpu-$T.txt 2>&1; ./kl $M $C 2000 300 $REF gpu-b300 > $O/kl-gpu300-$T.txt 2>&1 ) & wait
H="LLAMA_HOT=$SCRATCH/place/place-count-3280.txt LLAMA_HOT_MIB=3281 LLAMA_HOT_BALANCE=2048 LLAMA_HOT_USE_NS=45000 LLAMA_HOT_DEVICE_NS=0 LLAMA_HOT_MAX_TOKENS=${MAX:-47}"
( env $H ./kl $M $C 2000 $K $REF split > $O/kl-split-$T.txt 2>&1 ) & ( env $H ./kl $M $C 2000 300 $REF split-b300 > $O/kl-split300-$T.txt 2>&1 ) & wait
grep -h NLL $O/kl-*-$T.txt
