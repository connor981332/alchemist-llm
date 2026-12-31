#!/usr/bin/env bash
# srv.sh ARM=BIN ... : Inkling IQ4_XS with the service's settings on localhost, three coding turns per start
cd $SCRATCH
for a in "$@"; do n=${a%%=*}; b=${a#*=}
 $b/llama-server --model $HOME/.local/share/models/inkling-2-mini/Inkling-2-Mini-UD-IQ4_XS.gguf --host 127.0.0.1 --port 8099 --ctx-size 196608 --fit off -ngl 99 --override-tensor 'blk.(0|1|2|3|4|5|6|17|18|19|20|21|22|23).ffn_.*_exps.=CPU' --flash-attn on -ctk q8_0 -ctv q8_0 --batch-size 2048 --ubatch-size 2048 --threads 8 --parallel 1 --jinja > raw/server-$n.log 2>&1 & p=$!
 for i in $(seq 90); do curl -s -m 2 localhost:8099/health | grep -q ok && break; kill -0 $p || break; sleep 1; done
 python3 -I $HOME/Work/alchemist-llm/scripts/bench_server.py --url http://127.0.0.1:8099 --file raw/t1.txt --effort none --temperature 0 --max-tokens 32 >/dev/null  # warm-up, compiles shaders
 for t in 1 2 3; do python3 -I $HOME/Work/alchemist-llm/scripts/bench_server.py --url http://127.0.0.1:8099 --file raw/t$t.txt --effort none --temperature 0 --max-tokens 256 --label $n-t$t --json | tail -1; done
 kill $p; wait $p 2>/dev/null
done | tee -a raw/server.jsonl
