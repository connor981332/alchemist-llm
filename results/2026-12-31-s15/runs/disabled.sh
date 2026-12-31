# after the depth ladder: explicit placements, then the disabled path of the split's binary against the clean fork
. ${0%/*}/../env.sh; cd $SCRATCH; O=$SCRATCH/raw
{ python3 $R/refuse.py "$(placed explicit-3280-in-3205 47 3205)"; python3 $R/mem.py $O/mem-explicit.jsonl 2500,28000 "$(trimmed explicit),GGML_VK_ALLOC_LOG=1"; } > $O/mem-explicit.txt 2>&1
python3 $R/turns.py $O/disabled.jsonl short,code,t3+ 2 128 "$CTLB" "${OFF/controlB=/split-off=}" > $O/disabled.txt 2>&1
