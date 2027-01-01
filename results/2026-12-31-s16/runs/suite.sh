# suite.sh BUILD OUTDIR: the whole test-backend-ops -b Vulkan0 in six processes, by operation (ops.txt: every operation the suite has)
. ${0%/*}/../env.sh; cd $SCRATCH; mkdir -p $2; cp -n suite-ink/ops.txt $2/; export LD_LIBRARY_PATH=$BINS/bin-$1
t() { $BINS/bin-$1/test-backend-ops test -b Vulkan0 -o "$3" > $2/part-$4.txt 2>&1; }
for o in FLASH_ATTN_EXT MUL_MAT CONV_2D; do t $1 $2 $o $o & done
for i in 0 1 2; do t $1 $2 "$(grep -vxE 'FLASH_ATTN_EXT|MUL_MAT|CONV_2D' $2/ops.txt | awk -v i=$i 'NR%3==i' | paste -sd,)" rest$i & done; wait
grep -h 'tests passed' $2/part-*.txt | awk '{split($1,a,"/"); x+=a[1]; y+=a[2]} END{print x "/" y " passed"}'; grep -h 'FAIL' $2/part-*.txt | head
