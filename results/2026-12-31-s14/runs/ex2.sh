. ./env.sh; b() { echo "$(hot $1 count 5468),LLAMA_HOT_BALANCE=2048,LLAMA_HOT_USE_NS=45000,LLAMA_HOT_DEVICE_NS=$2"; }
rm -f raw/ex2.jsonl; python3 $R/turns.py raw/ex2.jsonl t3 1 16 "$CTL" "$(hot nobal count 5468)" "$(b d0 0)" "$(b d10 10000)" "$(b d20 20000)" "$(b d40 40000)" > raw/ex2.txt 2>&1
