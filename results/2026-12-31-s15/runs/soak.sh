# soak.sh MAX_TOKENS [SECONDS]: more than an hour of mixed load on the frozen configuration
. ${0%/*}/../env.sh; cd $SCRATCH; journalctl -k -b 0 | wc -l > raw/kernel-before.txt
python3 $R/soak.py raw/soak.jsonl ${2:-3900} "$(auto split $1),GGML_VK_ALLOC_LOG=1" > raw/soak.txt 2>&1
journalctl -k -b 0 | tail -n +$(($(cat raw/kernel-before.txt)+1)) | sed 's/^[A-Z][a-z]* *[0-9]* [0-9:]* [^ ]* //' > raw/kernel-during-soak.txt
