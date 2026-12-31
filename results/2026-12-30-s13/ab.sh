#!/usr/bin/env bash
# ab.sh OUT "extra llama-bench args" NAME=BIN[,ENV=V] ... : given order then reversed, Inkling IQ3_XXS
cd $SCRATCH; out=$1; ex=$2; shift 2; o=("$@"); for((i=$#-1;i>=0;i--));do o+=("${@:i+1:1}");done
for a in "${o[@]}"; do n=${a%%=*}; r=${a#*=}; b=${r%%,*}; e=${r#"$b"}; e=${e#,}
echo "$n $(env ${e:-A=1} $b/llama-bench -m $HOME/.local/share/models/inkling-2-mini/Inkling-2-Mini-UD-IQ3_XXS.gguf -ngl 99 -fa 1 -t 8 -ctk q8_0 -ctv q8_0 $ex 2>&1 | grep -E 'pp[0-9]+|tg[0-9]+' | awk -F'|' '{printf "%s %s; ",$(NF-2),$(NF-1)}' | tr -s ' ')"; done | tee raw/$out.txt
