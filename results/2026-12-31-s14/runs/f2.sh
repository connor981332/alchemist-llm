. ./env.sh; rm -f raw/f2.jsonl raw/f3.jsonl
python3 $R/turns.py raw/f2.jsonl t3+,t4+ 2 256 "$CTLB" "$(bal split count 3280)" > raw/f2.txt 2>&1
python3 $R/turns.py raw/f3.jsonl t3+,t4+ 2 256 "$CTL" "$(bal splitA count 5468)" > raw/f3.txt 2>&1
