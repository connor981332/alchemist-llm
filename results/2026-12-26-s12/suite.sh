#!/bin/bash
# suite.sh BINDIR OUTDIR FULL_LOG.gz : the full Vulkan0 suite in parallel parts by exact op name. The ops and the expected total come from an unsplit log.
B=$1; O=$2; mkdir -p "$O"; rm -f "$O"/part-*.txt; clean() { sed 's/\x1b\[[0-9;]*m//g'; }
zcat "$3" | clean | grep -oE '^ +[A-Za-z_0-9]+\(' | tr -d ' (' | sort | uniq -c | sort -rn | awk '{print $2}' > "$O/ops.txt"
big="FLASH_ATTN_EXT MUL_MAT CONV_2D"
for o in $big; do "$B/test-backend-ops" -b Vulkan0 -j 4 -o "$o" > "$O/part-$o.txt" 2>&1 & done
for k in 0 1 2; do "$B/test-backend-ops" -b Vulkan0 -j 4 -o "$(grep -vxE "${big// /|}" "$O/ops.txt" | awk -v k=$k 'NR%3==k' | paste -sd,)" > "$O/part-rest$k.txt" 2>&1 & done
wait
echo "passed $(cat "$O"/part-*.txt | grep -oE '[0-9]+/[0-9]+ tests passed' | awk -F'[/ ]' '{a+=$1;b+=$2}END{print a"/"b}') expected $(zcat "$3" | clean | grep -oE '[0-9]+/[0-9]+ tests passed')"
cat "$O"/part-*.txt | clean | grep -E ': FAIL' | head
