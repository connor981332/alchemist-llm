# everything that needs the card alone before the agent runs, one server at a time: refusals, split-off against the clean fork, Qwen4, held-out turns in both orders, depth ladder of both default arms
. ${0%/*}/../env.sh; D=$R/runs; O=$SCRATCH/raw; cd $SCRATCH; say() { echo "$1 $(date +%T) helper $(systemctl is-active llama-gpu-awake) available $(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo) MiB"; }
say start
while pgrep -x llama-server >/dev/null; do sleep 2; done      # the refusals and Qwen4 ran before this
python3 $R/turns.py $O/disabled.jsonl short,code,t3+ 2 128 "$CTLB" "${OFF/controlB=/split-off=}" > $O/disabled.txt 2>&1; say disabled
python3 $R/turns.py $O/heldout.jsonl short,code,t3+ 2 128 "${OFF/controlB=/layers=}" "$(auto split 47)" > $O/heldout.txt 2>&1; say heldout
GEN=300 python3 $R/mem.py $O/mem-depth.jsonl 2500,160000,300000,478000 "$(auto split),GGML_VK_ALLOC_LOG=1" > $O/mem-depth.txt 2>&1; say "ladder split"
(export ARENAS=on; . $R/env.sh; GEN=120 python3 $R/mem.py $O/mem-arenas.jsonl 2500,160000 "$(auto split-arenas),GGML_VK_ALLOC_LOG=1" > $O/mem-arenas.txt 2>&1); say "ladder split with arenas"
GEN=300 python3 $R/mem.py $O/mem-depth-layers.jsonl 2500,478000 "${OFF/controlB=/layers=},GGML_VK_ALLOC_LOG=1" > $O/mem-depth-layers.txt 2>&1; say "ladder layers"
