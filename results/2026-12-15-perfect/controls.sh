#!/bin/bash
set -eu
for mode in serial mtp; do
    if [[ $mode == serial ]]; then
        args=(--fit off -ngl 99 -ot 'blk\.12\.ffn_down.*=CPU,blk\.(1[3-9]|[23][0-9]|40)\.ffn_(up|down|gate_up|gate)_(ch|)exps=CPU')
    else
        args=(--spec-type draft-mtp --spec-draft-n-max 3)
    fi
    bash start.sh llama-server "${args[@]}" >/tmp/check-$mode.log24 2>&1 &
    pid=$!
    trap 'kill "$pid" 2>/dev/null || true' EXIT
    until grep -q "model loaded" /tmp/check-$mode.log24; do kill -0 "$pid"; sleep 1; done
    for repeat in 1 2; do
        python ../../scripts/bench_server.py --url http://localhost:18924 --file ../../scripts/bench_server.py --chars 1700 --effort off --seed 42 --temperature 0 --needle --max-tokens 96 --json --label "$mode-$repeat" |tail -1 >>check.jsonl
    done
    kill "$pid"
    wait "$pid" || true
    trap - EXIT
done
