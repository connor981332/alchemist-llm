. ./env.sh; rm -f raw/f1.jsonl; python3 $R/turns.py raw/f1.jsonl short,code 2 128 "$CTLB" "$(bal split count 3280)" "$(bal serial count 3280),GGML_VK_HOT_SERIAL=1" > raw/f1.txt 2>&1
