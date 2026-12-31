. ./env.sh; python3 $R/turns.py raw/ex1.jsonl t1,t3 1 128 "$CTL" "$(hot count count 5468)" "$(hot makespan makespan 5468)" "$(hot looped looped 5468)" > raw/ex1.txt 2>&1
