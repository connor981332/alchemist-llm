#!/bin/bash
set -eu
export PYTHONPATH=$PWD/../2026-12-16-real
: "${W:?set W to the prepared directory}"
python3 bench.py "$W" "$W/dev29.jsonl" deployed dev-moreit,dev-yaml guided
sha256sum bench.py eval-list ../2026-12-16-real/{tasks,prepare,repoindex,synth}.py > freeze
i=0
for entry in deployed-guided ubatch-guided deployed-explore ubatch-explore ubatch-explore deployed-explore ubatch-guided deployed-guided; do
    sha256sum --quiet -c freeze
    python3 bench.py "$W" "$W/run29.jsonl" "${entry%-*}" "$(cat eval-list)" "${entry#*-}" "$((i/4))"
    i=$((i+1))
done
