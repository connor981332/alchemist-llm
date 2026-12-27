#!/bin/bash
# inkling-bound.sh BINDIR MODEL : decode against the number of layers with CPU experts, forward and reversed. The slope is what a split could save at most.
B=$1; M=$2; ot() { echo "blk\\.($1)\\.ffn_.*_exps\\.=CPU"; }
P='0|1|2|3|4|5|6|17|18|19|20|21|22|23'; run() { echo "$1: $("$B/llama-bench" -m "$M" -ngl 99 -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -lm none -p 0 -n 128 -r 3 -ot "$(ot "$2")" 2>/dev/null | grep tg128 | awk -F'|' '{print $(NF-1)}')"; }
A() { run "14 (production)" "$P"; }; C() { run "12, without the looped 6 and 17" '0|1|2|3|4|5|18|19|20|21|22|23'; }; D() { run "8" '0|1|2|3|20|21|22|23'; }; F() { run "6" '0|1|2|21|22|23'; }
A; C; D; F; F; D; C; A
