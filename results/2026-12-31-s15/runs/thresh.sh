# LLAMA_HOT_MAX_TOKENS at a fixed placement (the automatic budget pinned to its value), calibration text only
. ${0%/*}/../env.sh; cd $SCRATCH; O=$SCRATCH/raw
python3 $R/thresh.py $O/thresh.jsonl ${ORDERS:-2} 16,47,48,52,127,128,132,287,288,292,600 "$(auto max47 47 3205)" "$(auto max127 127 3205)" "$(auto max287 287 3205)" > $O/thresh.txt 2>&1
