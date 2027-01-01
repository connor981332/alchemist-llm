# the arms of agent/PLAN.md, after env.sh
placement() { echo "$1=ink:split,LLAMA_HOT=$R/agent/auto-$2.txt,LLAMA_HOT_MIB=3205,$SPLIT,LLAMA_HOT_MAX_TOKENS=47,${NOAR}XARGS=-lm none"; }
cpu() { echo "$1=ink:$2,${NOAR}XARGS=-lm none"; }
export ARM_LAYERS="$(cpu layers 0-8+15-23)" ARM_SPLIT="$(auto split 47)" ARM_LAYERS_B="$(cpu layers-b 0-9+15-23)" ARM_SPLIT_B="$(placement split-b 20)" ARM_LAYERS_C="$(cpu layers-c 0-8+14-23)" ARM_SPLIT_C="$(placement split-c 40)"
