export BINS=$SCRATCH LOGDIR=$SCRATCH/log IN=$SCRATCH/in PYTHONDONTWRITEBYTECODE=1 CEILING=14659
hot() { echo "$1=ink:split,LLAMA_HOT=$SCRATCH/place/place-$2-$3.txt,LLAMA_HOT_MIB=$(($3+1)),LLAMA_HOT_RESERVE_MIB=0,LLAMA_HOT_SCRATCH_MIB=0,XARGS=-lm none --fit-target 0$4"; }
CTL="control=clean:0-6+17-23,XARGS=-lm none"; R=$HOME/Work/alchemist-llm/results/2026-12-31-s14
bal() { echo "$(hot $1 $2 $3),LLAMA_HOT_BALANCE=2048,LLAMA_HOT_USE_NS=${4:-45000},LLAMA_HOT_DEVICE_NS=${5:-0},LLAMA_HOT_THREADS=${6:-8}"; }
CTLB="controlB=clean:0-8+15-23,XARGS=-lm none"
