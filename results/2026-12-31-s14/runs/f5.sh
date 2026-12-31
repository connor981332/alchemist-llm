. ./env.sh; rm -f raw/f5*.txt; s() { echo "$(bal $1 count 3280),LLAMA_HOT_MAX_TOKENS=$2"; }
python3 $R/bench.py server raw/f5.txt 2 t3:200,t3:350,t3:500,t3:700 "$CTLB" "$(s m287 287)" "$(s m127 127)" "$(s m47 47)" > /dev/null
python3 -I - <<'P'
import json,collections
d=collections.defaultdict(list)
for l in open('raw/f5.txt'):
    if l[0]=='{': r=json.loads(l); d[r['prompt_tokens'],r['label'].split('-')[0]].append(r['prompt_tokens']/r['prompt_tps']*1000)
for k in sorted(d): print(*k,'prompt ms',*[round(x) for x in d[k]])
P
