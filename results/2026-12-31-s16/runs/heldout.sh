# heldout.sh MAX_TOKENS: pinned layers against the automatic budget, one binary, held-out turns and 10K/63K cold and cached, both orders
. ${0%/*}/../env.sh; cd $SCRATCH; O=$SCRATCH/raw; A=${OFF/controlB=/layers=}; B=$(auto split $1)
python3 $R/turns.py $O/heldout.jsonl short,code,t3+ 2 128 "$A" "$B" > $O/heldout.txt 2>&1
python3 $R/turns.py $O/heldout63k.jsonl t4+ 2 128 "$A" "$B" > $O/heldout63k.txt 2>&1
