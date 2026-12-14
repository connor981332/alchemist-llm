#!/usr/bin/env bash
# One llama-server, several power-management states in turn (set through gpu-pm-knobs.sh's control file).
# Usage: pm_ab.sh OUTDIR LABEL BINDIR CTL "STATE STATE ..." -- llama-server args
# Each state: wait until applied, 3 greedy `gen` runs (bench_server.py), sampled with gpu_pm_sample.sh.
set -uo pipefail
repo=$HOME/Work/alchemist-llm
out=$1; label=$2; bindir=$3; ctl=$4; states=$5; shift 5; [ "$1" = -- ] && shift
effort=${EFFORT:-off}; maxtok=${MAXTOK:-800}; reps=${REPS:-3}; port=8090
mkdir -p "$out"; f=$out/$label.txt; j=$out/$label.jsonl; log=$out/$label.server.log
corpus=$(mktemp); find "$HOME/Work/llama.cpp/src" -name '*.cpp' -o -name '*.h' | LC_ALL=C sort | xargs cat > "$corpus"
scrub() { sed -e "s|$HOME|\$HOME|g" -e "s|$(hostname)|HOST|g" -e "s|\b$(id -un)\b|USER|g"; }
echo "# $label $(date -u +%FT%TZ) bindir $bindir" | scrub > "$f"
echo "# llama-server $*" | scrub >> "$f"
"$bindir/llama-server" --host 127.0.0.1 --port $port "$@" > "$log.raw" 2>&1 &
spid=$!
for i in $(seq 300); do curl -sf http://127.0.0.1:$port/health >/dev/null && break; sleep 1; done
echo "# build $(curl -sf http://127.0.0.1:$port/props | python3 -c 'import json,sys; print(json.load(sys.stdin).get("build_info"))')" >> "$f"
grep -E 'offload|CPU_Mapped|n_cpu_moe|override' "$log.raw" | head -3 | scrub >> "$f"
for st in $states; do
  echo "$st" > "$ctl"
  for i in $(seq 50); do [ "$(cat "$ctl.applied" 2>/dev/null)" = "$st" ] && break; sleep 0.2; done
  [ "$(cat "$ctl.applied" 2>/dev/null)" = "$st" ] || { echo "state $st not applied (helper running?)" | tee -a "$f"; break; }
  sleep 2
  echo "== state $st" | tee -a "$f"
  for r in $(seq "$reps"); do
    GPU_PM_STATE_FILE=$ctl.applied "$repo/scripts/gpu_pm_sample.sh" -o "$f" -- \
      python3 "$repo/scripts/bench_server.py" --url http://127.0.0.1:$port --file "$corpus" --chars 6000 \
      --max-tokens "$maxtok" --effort "$effort" --temperature 0 --seed 1 \
      --key-file "$HOME/.config/llama-server/api-keys" --label "$label-$st" --json > "$out/.r.txt" 2>&1
    grep -v '^{' "$out/.r.txt" | grep -E 'prompt|draft' | tee -a "$f"; grep '^{' "$out/.r.txt" >> "$j" || true
  done
done
echo default > "$ctl"
kill $spid; wait $spid 2>/dev/null
scrub < "$log.raw" > "$log"; rm -f "$log.raw" "$corpus" "$out/.r.txt"
