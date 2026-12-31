#!/usr/bin/env bash
# suite.sh BIN OUT REFERENCE_LOG: the full Vulkan0 suite in shards that run together; every op of the reference log is covered
b=$1; o=$2; S=$SCRATCH/raw
ops=$(sed 's/\x1b\[[0-9;]*m//g' "$3" | grep -oE "^ +[A-Za-z][A-Za-z0-9_]*\(" | tr -d " (" | sort -u)
mm=$(grep '^MUL_MAT' <<<"$ops" | paste -sd,); rest=$(grep -vE '^MUL_MAT|^FLASH_ATTN_EXT$' <<<"$ops" | paste -sd,)
t=$(date +%s); i=0
for s in FLASH_ATTN_EXT "$mm" "$rest"; do i=$((i+1)); ( "$b/test-backend-ops" -b Vulkan0 -j 4 -o "$s" > $S/$o-$i.txt 2>&1; echo "shard $i rc=$? $(( $(date +%s)-t ))s" ) & done; wait
sed 's/\x1b\[[0-9;]*m//g' $S/$o-?.txt | grep -E 'tests passed|FAIL'
