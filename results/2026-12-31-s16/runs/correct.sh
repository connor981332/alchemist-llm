# correct.sh TAG: expert parity (3 processes at once) and distance from the CPU (one at a time). No timing here. Binaries: $SCRATCH/tpar, kl; LD_LIBRARY_PATH decides the build
. ${0%/*}/../env.sh; T=$1; cd $SCRATCH; export LD_LIBRARY_PATH=$BINS/bin-ink; M=$HOME/.local/share/models/inkling-2-mini/Inkling-2-Mini-UD-IQ4_XS.gguf; C=$IN/docs.txt; O=$SCRATCH/raw
B="LLAMA_HOT_BALANCE=2048 LLAMA_HOT_USE_NS=45000 LLAMA_HOT_DEVICE_NS=0"
env LLAMA_HOT_MAX_TOKENS=${MAX:-47} $B KS=1,1,4,8,2,1 REPS=18 ./tpar $M $C 3,20,21,22,7,25,37 0,270,700 > $O/parity-decode-$T.txt 2>&1 &
env LLAMA_HOT_MAX_TOKENS=${MAX:-47} $B KS=300,1,1000,2,512,1 REPS=6 ./tpar $M $C 7,21,37 0,270,700 > $O/parity-balanced-$T.txt 2>&1 &
env LLAMA_HOT_MAX_TOKENS=${MAX:-47} $B KS=50,1,150,47,280,48 REPS=6 ./tpar $M $C 7,21,37 0,270 > $O/parity-edges-$T.txt 2>&1 &
wait; tail -qn 40 $O/parity-*-$T.txt
