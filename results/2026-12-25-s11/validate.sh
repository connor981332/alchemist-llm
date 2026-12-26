#!/bin/bash
# bench_server.py with a needle, both orders, and the full context once.   validate.sh BIN CORPUS PROFILE OUTDIR [CHARS] [ORDER...]
BIN=$1; CORPUS=$2; PROFILE=$3; O=$4; CHARS=${5:-190000}; shift 5; A=$(cd "$(dirname "$0")/../.." && pwd); M=$(ls ~/.local/share/models/qwen4*/*00001*.gguf | head -1)
B="-c 262144 -b 8192 -ub 1024 -fa on -t 8 -np 1 -ctk q8_0 -ctv q8_0 -lm none --no-webui -lv 4 --jinja --spec-type draft-mtp --spec-draft-n-max 3 --port 18097"
export GGML_OP_OFFLOAD_MIN_BATCH=288 LLAMA_UBATCH_MAX=4096 LLAMA_ADMIT=2
for arm in "$@"; do
  if [ $arm = layers ]; then GGML_MOONSHOT_PLAN=4 "$BIN/llama-server" -m "$M" $B --fit on --fit-target 5376 > $O/validate-$arm.log 2>&1 &
  else LLAMA_HOT=$PROFILE LLAMA_HOT_MIB=1150 LLAMA_HOT_BALANCE=4096 "$BIN/llama-server" -m "$M" $B -ngl 99 --fit off -ncmoe 40 > $O/validate-$arm.log 2>&1 & fi
  p=$!; until curl -sf localhost:18097/health > /dev/null; do kill -0 $p || exit 1; sleep .5; done
  peak=0; ( while kill -0 $p 2>/dev/null; do cat /proc/$p/fdinfo/* 2>/dev/null | awk '/drm-client-id/{id=$2} /drm-resident-local0/{if(!(id in s)){s[id]=1;v+=$2}} END{print v/1024}'; sleep 1; done | sort -n | tail -1 > $O/peak-$arm.txt ) & w=$!
  python3 $A/scripts/bench_server.py --url http://localhost:18097 --file "$CORPUS" --chars $CHARS --needle --max-tokens 256 --effort off --temperature 0 --seed 1 --label $arm --json | tail -1 | sed "s/^/$arm /"
  kill $p; wait $p 2>/dev/null; wait $w; echo "$arm peak MiB $(cat $O/peak-$arm.txt)"; grep -ciE 'device.?lost|ENOMEM|failed to' $O/validate-$arm.log | sed "s/^/$arm error lines /"
done
