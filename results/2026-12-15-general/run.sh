#!/bin/bash
set -euo pipefail
work=/tmp/ms27
mode=$1
[[ $mode == *cpu* ]] && export GGML_OP_OFFLOAD_MIN_BATCH=128
[[ $mode == *wide* ]] && export GGML_OP_OFFLOAD_MIN_BATCH=512
[[ $mode == *host* ]] && export GGML_OP_OFFLOAD_MIN_BATCH=2048
shift
bin=llama-server
args=(--spec-type draft-mtp --spec-draft-n-max 3)
place=(--fit off -ngl 99 -ot 'blk\.12\.ffn_down.*=CPU,blk\.(1[3-9]|[23][0-9]|40)\.ffn_(up|down|gate_up|gate)_(ch|)exps=CPU')
case "$mode" in
  prefill*|tail*|stock*|profile*) bin=$work/src/build/bin/llama-server; args+=("${place[@]}");;
esac
[[ $mode == *serial* ]] && args=("${place[@]}")
[[ $mode == tail* ]] && export TAIL128=1
[[ $mode == profile* ]] && export GGML_VK_PERF_LOGGER=1
[[ $mode == stockZero ]] && args+=(--ctx-checkpoints 0)
[[ $mode == stockOne ]] && args+=(--ctx-checkpoints 1)
if [[ -n ${THREADS:-} ]]; then args+=(-t "$THREADS" -tb "$THREADS"); fi
if [[ -n ${UB:-} ]]; then args+=(-ub "$UB"); fi
if [[ -n ${CAP:-} ]]; then args+=(--ctx-checkpoints "$CAP"); fi
launch=()
if [[ -n ${PIN:-} ]]; then launch=(taskset -c "$PIN"); fi
"${launch[@]}" bash ../2026-12-15-perfect/start.sh "$bin" "${args[@]}" >"$work/server.log" 2>&1 &
pid=$!
echo "$pid" >"$work/pid"
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
until grep -q 'model loaded' "$work/server.log"; do kill -0 "$pid"; sleep 1; done
sleep 2
grep -E 'model buffer size|KV buffer size|compute buffer size' "$work/server.log" >>"$mode.buffers" || :
case "$mode" in
 needle*) for n in 31000 207000; do python ../../scripts/bench_server.py --url http://localhost:18924 --file "$work/corpus" --chars "$n" --effort off --seed 42 --temperature 0 --needle --max-tokens 96 --json --label "$mode" |tail -1 >>check.jsonl; done;;
 agent*) python evaluate.py "$mode" "$@";;
 *) python phase.py "$mode" "$@";;
esac
if [[ $mode == profile* ]]; then
 grep -E 'Vulkan Timings:| x .* us = |Total time:|^MS26 ' "$work/server.log" | gzip >"$mode.gz"
else
 python ../../scripts/bench_server.py --url http://localhost:18924 --file ../../scripts/bench_server.py --chars 1700 --effort off --seed 42 --temperature 0 --needle --max-tokens 96 --json --label "$mode" |tail -1 >>check.jsonl
fi
