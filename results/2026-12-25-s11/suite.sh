#!/bin/bash
# suite.sh BINDIR OUTDIR EXPECTED : the full Vulkan0 suite in parallel shards of exact op names (from a full log); the total must be EXPECTED
B=$1; O=$2; mkdir -p $O
zcat ~/Work/alchemist-llm/results/2026-12-25-refresh/suite.gz | sed 's/\x1b\[[0-9;]*m//g' | grep -oE '^ +[A-Za-z_0-9]+\(' | tr -d ' (' | sort | uniq -c | sort -rn | awk '{print $2}' > $O/ops.txt
big="FLASH_ATTN_EXT MUL_MAT CONV_2D"
i=0; for o in $big; do $B/test-backend-ops -b Vulkan0 -j 4 -o "$o" > $O/suite-$o.txt 2>&1 & done
grep -vxE "$(echo $big | tr ' ' '|')" $O/ops.txt > $O/rest.txt
for k in 0 1; do $B/test-backend-ops -b Vulkan0 -j 4 -o "$(awk -v k=$k 'NR%2==k' $O/rest.txt | paste -sd,)" > $O/suite-rest$k.txt 2>&1 & done
wait
cat $O/suite-*.txt | sed 's/\x1b\[[0-9;]*m//g' | grep -E 'tests passed' ; echo "total $(cat $O/suite-*.txt | grep -oE '[0-9]+/[0-9]+ tests passed' | awk -F'[/ ]' '{a+=$1;b+=$2}END{print a"/"b}') expected $3"
cat $O/suite-*.txt | sed 's/\x1b\[[0-9;]*m//g' | grep -E ': FAIL|not supported.*FAIL' | head
