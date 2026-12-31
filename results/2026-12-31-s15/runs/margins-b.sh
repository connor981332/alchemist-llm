# the replay of margins.py on the neighbour placements: how far do the probabilities move without a change of method?
. ${0%/*}/../env.sh; cd $SCRATCH
export ARM_LAYERS="layers=ink:0-9+15-23,XARGS=-lm none" ARM_SPLIT="$(trimmed split 47)"
python3 -B $R/agent/margins.py $SCRATCH/agent-raw/agent.jsonl.prompts.gz
