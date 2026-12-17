#!/bin/bash
# Lane sweep: "lanes ubatch threads" triples as arguments, forward then reversed. One line per run plus the timeline.
set -u; T=$(mktemp -d)
one() { read -r l ub t <<<"$1"; rm -f $T/t
  r=$(LLAMA_LANES_TRACE=$T/t LLAMA_LANES=$l timeout 300 bash diag.sh -c ${CTX:-65536} -b ${B:-16384} -ub $ub -t $t -tb $t ${EXTRA:-} 2>&1 | grep -E '^pp|rror|failed' | head -2)
  echo "lanes=$l ub=$ub t=$t | $r"; [[ -s $T/t ]] && python3 timeline.py $T/t | cut -d'|' -f1-3; sleep 3; }
for a in "$@"; do one "$a"; done; for ((i=$#;i>0;i--)); do one "${!i}"; done; rm -r $T
