. ./env.sh; rm -f raw/f4*.txt
python3 $R/bench.py llama raw/f4-llama.txt 2 3 "$CTLB" "$(bal split count 3280)" "$CTL" "$(bal splitA count 5468)"
python3 $R/bench.py server raw/f4-server.txt 2 t1,t2,t3 "$CTLB" "$(bal split count 3280)"
python3 $R/bench.py server raw/f4-full.txt 1 t5:490000:needle "$(bal split count 3280)" "$CTLB"
