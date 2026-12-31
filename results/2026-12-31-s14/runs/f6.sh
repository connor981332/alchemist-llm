. ./env.sh; rm -f raw/f6-full.txt; python3 $R/bench.py server raw/f6-full.txt 1 t5:461000:needle "$(bal split count 3280),LLAMA_HOT_MAX_TOKENS=47" "$CTLB"
