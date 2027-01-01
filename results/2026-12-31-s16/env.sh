# SCRATCH: work directory with bin-clean, bin-ink and in/ (output of mkinputs.py)
R=$HOME/Work/alchemist-llm/results/2026-12-31-s16
export BINS=$SCRATCH LOGDIR=$SCRATCH/log IN=$SCRATCH/in PYTHONDONTWRITEBYTECODE=1 CEILING=12192
# b13880's graph arenas (#31156) keep the full compute buffer: pinned layers then peak at 12,278 MiB, over the ceiling. Off in every arm, ARENAS=on for the exception
NOAR=LLAMA_GRAPH_ARENAS_DISABLE=1, ; [ "${ARENAS:-off}" = on ] && NOAR=
SPLIT="LLAMA_HOT_BALANCE=2048,LLAMA_HOT_USE_NS=45000,LLAMA_HOT_DEVICE_NS=0,LLAMA_HOT_THREADS=8"
CTLB="controlB=clean:0-8+15-23,${NOAR}XARGS=-lm none"          # clean fork
OFF="controlB=ink:0-8+15-23,${NOAR}XARGS=-lm none"             # the split's binary, split off
# auto NAME MAX_TOKENS: the budget chooses itself, default reserve and scratch
auto() { echo "$1=ink:split,LLAMA_HOT=${PROFILE:-$R/../2026-12-31-s15/profile/train.counts},LLAMA_HOT_MIB=${3:-auto},$SPLIT,LLAMA_HOT_MAX_TOKENS=${2:-47},${NOAR}XARGS=-lm none"; }
# placed NAME MAX_TOKENS MIB: Session 14's explicit placement with the default reserve and scratch
placed() { echo "$1=ink:split,LLAMA_HOT=$SCRATCH/place/place-count-3280.txt,LLAMA_HOT_MIB=${3:-3281},$SPLIT,LLAMA_HOT_MAX_TOKENS=${2:-47},${NOAR}XARGS=-lm none"; }
# trimmed NAME MAX_TOKENS: an explicit placement that fits the default limit (trim.py, 20 experts fewer)
trimmed() { echo "$1=ink:split,LLAMA_HOT=$SCRATCH/place/place-count-trim.txt,LLAMA_HOT_MIB=3205,$SPLIT,LLAMA_HOT_MAX_TOKENS=${2:-47},${NOAR}XARGS=-lm none"; }
