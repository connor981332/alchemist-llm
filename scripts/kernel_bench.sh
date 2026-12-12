#!/usr/bin/env bash
# Kernel-level benchmark on the exact ops a model runs: export the model's prompt (pp) and decode (tg)
# graph ops with test-export-graph-ops (CPU only), then time them on the GPU with
# test-backend-ops perf --test-file. Much faster to iterate on than llama-bench.
#
# Usage: scripts/kernel_bench.sh -m MODEL -l LABEL [options]
#   -m MODEL      GGUF file (first shard for split models)
#   -l LABEL      output name, e.g. "cm-on-inkling"
#   -b BINDIR     llama.cpp binaries with the test tools (default: fork, $HOME/Work/llama.cpp/build/bin)
#   -s SESSION    results/<SESSION>/ (default: YYYY-MM-DD-<gpu>-kernel)
#   -o OPS        test-backend-ops -o filter (default: MUL_MAT,MUL_MAT_ID,FLASH_ATTN_EXT)
#   -u UBATCH     batch size used for the exported pp graph (default 512)
#   -c CTX        context for the export (default 4096; sets the KV length flash attention sees)
#   --ops FILE    reuse an exported op file instead of exporting
#
# Environment variables such as GGML_VK_DISABLE_COOPMAT=1 are passed through and recorded.
# Writes <label>.ops.txt (exported ops) and <label>.kernel.txt (perf output); summarize with
# scripts/kernel_bench_summary.py. Note: test-backend-ops routes MUL_MAT_ID tokens to experts
# uniformly at random; real routing is skewed, so in-model times can be higher (finding 09).
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd); repo=$(dirname "$here")
model=""; label=""; bindir="$HOME/Work/llama.cpp/build/bin"; session=""; ops="MUL_MAT,MUL_MAT_ID,FLASH_ATTN_EXT"
ub=512; ctx=4096; opsfile=""
while [ $# -gt 0 ]; do
  case "$1" in
    -m) model="$2"; shift ;;
    -l) label="$2"; shift ;;
    -b) bindir="$2"; shift ;;
    -s) session="$2"; shift ;;
    -o) ops="$2"; shift ;;
    -u) ub="$2"; shift ;;
    -c) ctx="$2"; shift ;;
    --ops) opsfile="$2"; shift ;;
    -h|--help) sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1 (see --help)" >&2; exit 2 ;;
  esac
  shift
done
[ -n "$label" ] && { [ -n "$model" ] || [ -n "$opsfile" ]; } || { echo "need -l LABEL and -m MODEL or --ops FILE" >&2; exit 2; }
for t in test-export-graph-ops test-backend-ops; do
  [ -x "$bindir/$t" ] || { echo "no $t in $bindir (build with scripts/build-llama.sh)" >&2; exit 1; }
done

scrub() { sed -e "s|$HOME|\$HOME|g" -e "s|$(hostname)|HOST|g" -e "s|\b$(id -un)\b|USER|g"; }
gpu=$(lspci 2>/dev/null | grep -oE 'Arc[^ ]* [A-Z][0-9]{3}' | head -1 | awk '{print tolower($NF)}')
session=${session:-$(date +%Y-%m-%d)-${gpu:-gpu}-kernel}
out="$repo/results/$session"; mkdir -p "$out"
[ -f "$out/sysinfo.txt" ] || PATH="$bindir:$PATH" "$here/sysinfo.sh" 2>&1 | scrub > "$out/sysinfo.txt"

if [ -z "$opsfile" ]; then
  opsfile="$out/$label.ops.txt"
  echo "+ test-export-graph-ops -m $model -c $ctx -ub $ub" | scrub
  "$bindir/test-export-graph-ops" -m "$model" -c "$ctx" -ub "$ub" -o "$opsfile" 2>&1 | tail -1
fi

f="$out/$label.kernel.txt"
{ echo "# label:   $label"
  echo "# date:    $(date -u +%Y-%m-%dT%H:%MZ)"
  echo "# build:   $(git -C "$bindir/../.." rev-parse --short=9 HEAD 2>/dev/null || echo '?')  ($bindir)"
  echo "# model:   ${model:-n/a}  (export: -c $ctx -ub $ub)"
  echo "# ops:     $opsfile"
  echo "# env:     $(env | grep -E '^GGML_' | LC_ALL=C sort | tr '\n' ' ')"
  echo "# command: test-backend-ops perf -b Vulkan0 --test-file OPS -o $ops"
} | scrub > "$f"
echo "+ test-backend-ops perf -b Vulkan0 --test-file $opsfile -o $ops" | scrub
"$bindir/test-backend-ops" perf -b Vulkan0 --test-file "$opsfile" -o "$ops" 2>&1 \
  | sed 's/\x1b\[[0-9;]*m//g' | grep -E 'runs -|ggml_vulkan: 0|Backend|FAIL|not supported' | scrub >> "$f"
echo "wrote results/$session/$label.kernel.txt ($(grep -c 'runs -' "$f") ops)"
