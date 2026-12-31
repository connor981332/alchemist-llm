# the same replay: "layers" = pinned layers with ubatch 512, "split" = the reference with every expert computed on the CPU, prompts too
. ${0%/*}/../env.sh; cd $SCRATCH
export ARM_LAYERS="layers=ink:0-8+15-23,XARGS=-lm none -ub 512" ARM_SPLIT="cpu=ink:0-23,GGML_OP_OFFLOAD_MIN_BATCH=1000000,XARGS=-lm none"
python3 -B $R/agent/margins.py $SCRATCH/agent-raw/agent.jsonl.prompts.gz
