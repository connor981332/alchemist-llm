. ./env.sh; rm -f raw/f7*.jsonl; m() { echo "$(bal $1 count $2),LLAMA_HOT_MAX_TOKENS=47"; }
python3 $R/turns.py raw/f7a.jsonl short,code 2 128 "$CTL" "$(m splitA 5455)" > raw/f7a.txt 2>&1
python3 $R/turns.py raw/f7b.jsonl short,code,t3+ 2 128 "$CTLB" "$(m split 3280)" > raw/f7b.txt 2>&1
