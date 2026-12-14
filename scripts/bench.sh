#!/usr/bin/env bash
# One benchmark run for one model, written to a dated results folder (see docs/methodology.md).
#
# Usage: scripts/bench.sh -m MODEL -l LABEL [options] [-- extra llama-bench args]
#   -m MODEL        GGUF file (first shard for split models)
#   -l LABEL        run label, used in file names, e.g. "prebuilt-inkling-iq3xxs"
#   -b BINDIR       llama.cpp binaries: "prebuilt" (default; newest $HOME/.local/opt/llama.cpp/bNNNNN),
#                   "installed" (.../current, what the services run), "fork" ($HOME/Work/llama.cpp/build/bin)
#                   or any directory
#   -s SESSION      results/<SESSION>/ folder (default: YYYY-MM-DD-<gpu>-bench); reuse it to put
#                   several runs (e.g. baseline and patch) side by side
#   -a "ARGS"       llama-bench model options (default: "-ngl 99 -fa 1")
#   -r N            llama-bench repetitions (default 2)
#   --server "ARGS" also start llama-server from BINDIR with these args and run scripts/bench_server.py
#   --runs LIST     server prompts: short (~9K tok), deep (~60K tok, needle), gen (~2K tok prompt,
#                   800 generated: for generation speed); default "short,deep"
#   --effort E      reasoning_effort for server runs (Qwen4: off; Inkling: none)
#   --bs-args "..." extra scripts/bench_server.py options, e.g. "--temperature 0 --max-tokens 1000"
#   --repeat N      run each server prompt N times against the same server (default 1)
#   --corpus FILE   prompt text for server runs (default: llama.cpp src/ of the fork checkout, sorted)
#   --port N        port for the temporary server (default 8090)
#   --no-llama-bench  only the server runs
#   --force         run even if another llama.cpp process is using the GPU
#
# Writes: sysinfo.txt (and <label>.sysinfo.txt if it differs), <label>.llama-bench.txt,
# <label>.server.txt + <label>.server.jsonl + <label>.server.log (llama-server's own log). Paths, user and host names are scrubbed.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd); repo=$(dirname "$here")
model=""; label=""; bindir="prebuilt"; session=""; bargs="-ngl 99 -fa 1"; reps=2
server=""; runs="short,deep"; effort=""; bsargs=""; repeat=1; corpus=""; port=8090; do_lb=1; force=0; extra=()
while [ $# -gt 0 ]; do
  case "$1" in
    -m) model="$2"; shift ;;
    -l) label="$2"; shift ;;
    -b) bindir="$2"; shift ;;
    -s) session="$2"; shift ;;
    -a) bargs="$2"; shift ;;
    -r) reps="$2"; shift ;;
    --server) server="$2"; shift ;;
    --runs) runs="$2"; shift ;;
    --effort) effort="$2"; shift ;;
    --bs-args) bsargs="$2"; shift ;;
    --repeat) repeat="$2"; shift ;;
    --corpus) corpus="$2"; shift ;;
    --port) port="$2"; shift ;;
    --no-llama-bench) do_lb=0 ;;
    --force) force=1 ;;
    --) shift; extra=("$@"); break ;;
    -h|--help) sed -n '2,27p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1 (see --help)" >&2; exit 2 ;;
  esac
  shift
done
[ -n "$model" ] && [ -n "$label" ] || { echo "need -m MODEL and -l LABEL (see --help)" >&2; exit 2; }
[ -f "$model" ] || { echo "model not found: $model" >&2; exit 1; }
case "$bindir" in
  # the newest official release (bNNNNN); "current" may point at a fork install (install-fork.sh)
  prebuilt) bindir=$(ls -d "$HOME"/.local/opt/llama.cpp/b[0-9]* 2>/dev/null | sort -V | tail -1) ;;
  installed) bindir="$HOME/.local/opt/llama.cpp/current" ;;
  fork) bindir="$HOME/Work/llama.cpp/build/bin" ;;
esac
bindir=$(cd "$bindir" && pwd -P)
[ -x "$bindir/llama-bench" ] || { echo "no llama-bench in $bindir" >&2; exit 1; }

# Refuse to benchmark while another llama.cpp process holds the GPU.
if [ "$force" = 0 ] && pgrep -x 'llama-(server|cli|bench|completion)' >/dev/null; then
  echo "another llama.cpp process is running (e.g. a model service); stop it or pass --force:" >&2
  pgrep -a -x 'llama-(server|cli|bench|completion)' | cut -c1-120 >&2; exit 1
fi

scrub() { sed -e "s|$HOME|\$HOME|g" -e "s|$(hostname)|HOST|g" -e "s|\b$(id -un)\b|USER|g"; }
gpu=$(lspci 2>/dev/null | grep -oE 'Arc[^ ]* [A-Z][0-9]{3}' | head -1 | awk '{print tolower($NF)}')
session=${session:-$(date +%Y-%m-%d)-${gpu:-gpu}-bench}
out="$repo/results/$session"; mkdir -p "$out"
export PATH="$bindir:$PATH"  # so sysinfo.sh reports these binaries
ver=$("$bindir/llama-bench" --version 2>&1 | grep -m1 '^version' | sed 's/^version: //' || true)

si=$("$here/sysinfo.sh" 2>&1 | scrub)
if [ ! -f "$out/sysinfo.txt" ]; then echo "$si" > "$out/sysinfo.txt"
elif ! diff -q <(grep -v '^date:' "$out/sysinfo.txt") <(grep -v '^date:' <<<"$si") >/dev/null; then
  echo "$si" > "$out/$label.sysinfo.txt"
fi
echo "results: results/$session/  (llama.cpp $ver)"

header() {
  echo "# label:     $label"
  echo "# date:      $(date -u +%Y-%m-%dT%H:%MZ)"
  echo "# llama.cpp: $ver  ($bindir)"
  echo "# model:     $model"
  echo "# command:   $*"
  echo "# env:       $(env | grep -E '^GGML_' | LC_ALL=C sort | tr '\n' ' ')"
}

if [ "$do_lb" = 1 ]; then
  f="$out/$label.llama-bench.txt"
  # shellcheck disable=SC2206
  cmd=(llama-bench -m "$model" $bargs -t 8 -p 512 -n 128 -r "$reps" "${extra[@]}")
  echo "+ ${cmd[*]}" | scrub
  log=$(mktemp)
  set +e; "$bindir/${cmd[0]}" "${cmd[@]:1}" 2> "$log" | tee "$log.out"; rc=${PIPESTATUS[0]}; set -e
  { header "${cmd[*]}"; echo; cat "$log.out"
    if [ "$rc" != 0 ]; then echo; echo "# llama-bench FAILED (exit $rc); stderr tail:"; tail -20 "$log"; fi
  } | scrub > "$f"
  rm -f "$log" "$log.out"
fi

if [ -n "$server" ]; then
  tmp=$(mktemp -d); trap 'rm -rf "$tmp"; [ -n "${spid:-}" ] && kill "$spid" 2>/dev/null; true' EXIT
  if [ -z "$corpus" ]; then
    lsrc="$HOME/Work/llama.cpp"
    find "$lsrc/src" -name '*.cpp' -o -name '*.h' | LC_ALL=C sort | xargs cat > "$tmp/corpus.txt"
    corpus="$tmp/corpus.txt"
    corpus_desc="llama.cpp src/*.{cpp,h} at $(git -C "$lsrc" rev-parse --short=9 HEAD), sorted, concatenated"
  else corpus_desc="$corpus"; fi
  # shellcheck disable=SC2206
  scmd=(llama-server -m "$model" --host 127.0.0.1 --port "$port" $server)
  echo "+ ${scmd[*]}" | scrub
  "$bindir/${scmd[0]}" "${scmd[@]:1}" > "$tmp/server.log" 2>&1 & spid=$!
  for _ in $(seq 600); do
    curl -sf "http://127.0.0.1:$port/health" >/dev/null 2>&1 && break
    kill -0 "$spid" 2>/dev/null || break; sleep 1
  done
  f="$out/$label.server.txt"; j="$out/$label.server.jsonl"
  { header "${scmd[*]}"; echo "# corpus:    $corpus_desc (sha256 $(sha256sum "$corpus" | cut -c1-16))"
    echo "# effort:    ${effort:-not sent}"; echo "# bench_server args: ${bsargs:-none}; repeat $repeat"; } | scrub > "$f"
  if ! curl -sf "http://127.0.0.1:$port/health" >/dev/null 2>&1; then
    { echo "# llama-server did not become healthy; log tail:"; tail -30 "$tmp/server.log"; } | scrub | tee -a "$f" >&2
    scrub < "$tmp/server.log" > "$out/$label.server.log"
    exit 1
  fi
  sb=$(curl -sf "http://127.0.0.1:$port/props" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("build_info","?"))' 2>/dev/null || echo "?")
  echo "# server build_info: $sb" | tee -a "$f"
  IFS=, read -ra rl <<<"$runs"
  for r in "${rl[@]}"; do
    case "$r" in
      short) ra=(--chars 30000) ;;
      deep) ra=(--chars 200000 --needle) ;;
      gen) ra=(--chars 6000 --max-tokens 800) ;;
      *) echo "unknown run: $r" >&2; continue ;;
    esac
    for i in $(seq "$repeat"); do
    echo "== $r" | tee -a "$f"
    # shellcheck disable=SC2086
    python3 "$here/bench_server.py" --url "http://127.0.0.1:$port" --file "$corpus" "${ra[@]}" \
      ${effort:+--effort "$effort"} $bsargs --label "$label-$r" --json > "$tmp/r.txt" || echo "bench_server FAILED" >> "$tmp/r.txt"
    grep -v '^{' "$tmp/r.txt" | tee -a "$f"; grep '^{' "$tmp/r.txt" >> "$j" || true
    done
  done
  kill "$spid" 2>/dev/null; wait "$spid" 2>/dev/null || true; spid=""
  scrub < "$tmp/server.log" > "$out/$label.server.log"
fi
echo "done: results/$session/"
