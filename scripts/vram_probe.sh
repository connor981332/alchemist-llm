#!/usr/bin/env bash
# Start llama-server from BINDIR with the given arguments, report the compute buffer sizes it planned and the VRAM
# it holds after load (DRM fdinfo, drm-resident-local0), and optionally run one long prompt while sampling the peak.
#
# Usage: scripts/vram_probe.sh [--chars N] [--port P] BINDIR -- llama-server args...
#   BINDIR    "installed" (~/.local/opt/llama.cpp/current), "fork" (~/Work/llama.cpp/build/bin) or a directory
#   --chars N also send one prompt of N characters of llama.cpp's src/ (cache off, 4 tokens), sampling VRAM every 5 s
# Prints paths with $HOME scrubbed. Stop other GPU users first.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
chars=0; port=8091
while [ $# -gt 0 ]; do
  case "$1" in
    --chars) chars="$2"; shift 2 ;;
    --port) port="$2"; shift 2 ;;
    *) break ;;
  esac
done
bindir="$1"; shift
[ "${1:-}" = "--" ] && shift
case "$bindir" in
  installed) bindir="$HOME/.local/opt/llama.cpp/current" ;;
  fork) bindir="$HOME/Work/llama.cpp/build/bin" ;;
esac
bindir=$(cd "$bindir" && pwd -P)
scrub() { sed -e "s|$HOME|\$HOME|g"; }

# VRAM resident in device-local memory for one process, summed over its DRM clients (KiB)
vram_kib() {
  local pid=$1
  for f in /proc/"$pid"/fdinfo/*; do
    awk '/^drm-client-id:/ {id=$2} /^drm-resident-local0:/ {print id, $2}' "$f" 2>/dev/null
  done | sort -u | awk '{s += $2} END {print s + 0}'
}

tmp=$(mktemp -d); trap 'kill "${spid:-}" 2>/dev/null; rm -rf "$tmp"' EXIT
"$bindir/llama-server" --host 127.0.0.1 --port "$port" "$@" > "$tmp/server.log" 2>&1 & spid=$!
for _ in $(seq 600); do
  curl -sf "http://127.0.0.1:$port/health" >/dev/null 2>&1 && break
  kill -0 "$spid" 2>/dev/null || { echo "server exited:"; tail -20 "$tmp/server.log" | scrub; exit 1; }
  sleep 1
done
echo "# binary:  $bindir" | scrub
echo "# args:    $*" | scrub
{ grep -E 'buffer size' "$tmp/server.log" || true; } | sed 's/^/# log: /' | scrub
k=$(vram_kib "$spid"); echo "after load: $k KiB = $((k / 1024)) MiB"

if [ "$chars" -gt 0 ]; then
  corpus="$tmp/corpus.txt"
  find "$HOME/Work/llama.cpp/src" -name '*.cpp' -o -name '*.h' | LC_ALL=C sort | xargs cat > "$corpus"
  while [ "$(wc -c < "$corpus")" -lt "$chars" ]; do cat "$corpus" "$corpus" > "$corpus.2"; mv "$corpus.2" "$corpus"; done
  peak=$k
  python3 - "$port" "$corpus" "$chars" > "$tmp/prompt.json" <<'EOF' &
import json, sys, time, urllib.request
port, path, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
text = open(path, errors="replace").read()[:n]
body = json.dumps({"prompt": text + "\n\nSummarize the code above in one sentence.", "n_predict": 4, "cache_prompt": False}).encode()
req = urllib.request.Request(f"http://127.0.0.1:{port}/completion", data=body, headers={"Content-Type": "application/json"})
t0 = time.time()
r = json.load(urllib.request.urlopen(req, timeout=7200))
t = r.get("timings", {})
print(json.dumps({"wall_s": round(time.time() - t0, 1), "prompt_n": t.get("prompt_n"), "prompt_per_second": t.get("prompt_per_second"),
                  "predicted_n": t.get("predicted_n"), "predicted_per_second": t.get("predicted_per_second")}))
EOF
  ppid=$!
  while kill -0 "$ppid" 2>/dev/null; do
    k=$(vram_kib "$spid"); [ "$k" -gt "$peak" ] && peak=$k
    sleep 5
  done
  wait "$ppid" || echo "prompt request failed"
  echo "prompt:    $(cat "$tmp/prompt.json")"
  echo "peak during prompt: $peak KiB = $((peak / 1024)) MiB"
  grep -iE 'error|fail|out of memory' "$tmp/server.log" | grep -v 'error_log' | head -5 | sed 's/^/# server log: /' | scrub || true
fi
