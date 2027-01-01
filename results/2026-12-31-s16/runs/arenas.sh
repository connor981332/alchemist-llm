# the reproducer for the planning of reused graphs: fixed build without arenas (reference), fixed, and the plain replay before the fix (bin-ink0)
. ${0%/*}/../env.sh; cd $SCRATCH; rm -f raw/arenas.jsonl; A=$(auto x); A=${A#x=}
python3 $R/arenas.py raw/arenas.jsonl "noarenas=$A,LLAMA_GRAPH_ARENAS_DISABLE=1" "fixed=$A" "replay=${A/ink:/ink0:}" > raw/arenas.txt 2>&1; cat raw/arenas.txt
