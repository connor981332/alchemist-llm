S=$PWD; . ./env.sh; R11=$R/../2026-12-25-s11
( export BIN=$S/bin-ink LD_LIBRARY_PATH=$S/bin-ink LLAMA_UBATCH_MAX=4096 LLAMA_ADMIT=2 BASE='-c 262144 -b 8192 -ub 1024'; P=$R11/train.counts; rm -f raw/qwen-final.jsonl; python3 -B $R11/coding.py raw/qwen-final.jsonl heldout 96 1 3 "layers,GGML_MOONSHOT_PLAN=4,XARGS=--fit on --fit-target 5376" "split,LLAMA_HOT=$P,LLAMA_HOT_MIB=auto,LLAMA_HOT_BALANCE=4096,XARGS=-ngl 99 --fit off -ncmoe 40" > raw/qwen-final.txt 2>&1 ); tail -3 raw/qwen-final.txt
cat > greedy.py <<'P'
import sys; sys.path.insert(0, sys.argv[1]); from ink import *
a = parse(sys.argv[3]); out = {}
with server(a, '-greedy') as s:
    for p in json.load(open(IN + '/heldout.json'))[:8]: out[p['name']] = chat([dict(role='user', content=p['prompt'])], 256, cache_prompt=False)['text']
json.dump(out, open(sys.argv[2], 'w'), indent=1)
P
for x in "ctl $CTLB" "split $(bal split count 3280)"; do python3 greedy.py $R raw/greedy-${x%% *}.json "${x#* }"; done
python3 -I - <<'P'
import json
a,b=(json.load(open(f'raw/greedy-{x}.json')) for x in('ctl','split'))
for k in a:
    n=next((i for i,(x,y) in enumerate(zip(a[k],b[k])) if x!=y),min(len(a[k]),len(b[k]))); print(k,'first difference at',n,'of',len(a[k]),len(b[k]),'|',repr(a[k][n-30:n+50]),'|',repr(b[k][n-30:n+50]))
P
