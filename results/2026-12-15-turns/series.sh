#!/bin/bash
set -euo pipefail
work=/tmp/ms25
export TURN_CONTROL=$work/control
bin=$work/src/build/bin/llama-server
place=(--fit off -ngl 99 -ot 'blk\.12\.ffn_down.*=CPU,blk\.(1[3-9]|[23][0-9]|40)\.ffn_(up|down|gate_up|gate)_(ch|)exps=CPU')
mode=$1
shift
args=("${place[@]}")
case $mode in
 serial) bin=llama-server;;
 mtp|protocol) bin=llama-server; args=(--spec-type draft-mtp --spec-draft-n-max 3);;
 hybrid|pair|gate) export RS7=1; args=(--spec-type draft-mtp --spec-draft-n-max 7);;
 span|forced|lookup) export RS7=1; args+=(--spec-type ngram-simple --spec-ngram-simple-size-n 3 --spec-ngram-simple-size-m 7);;
 map) export RS7=1; args+=(--spec-type ngram-map-k --spec-ngram-map-k-size-n 3 --spec-ngram-map-k-size-m 7);;
 *) exit 2;;
esac
bash ../2026-12-15-perfect/start.sh "$bin" "${args[@]}" >"$work/server.log" 2>&1 &
pid=$!
echo "$pid" >"$work/pid"
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
until grep -q 'model loaded' "$work/server.log"; do kill -0 "$pid"; sleep 1; done
sleep 1
python run.py "$mode" "$@"
if [[ $mode == serial || $mode == mtp ]]; then
 python ../../scripts/bench_server.py --url http://localhost:18924 --file ../../scripts/bench_server.py --chars 1700 --effort off --seed 42 --temperature 0 --needle --max-tokens 96 --json --label "$mode" |tail -1 >>check.jsonl
fi
