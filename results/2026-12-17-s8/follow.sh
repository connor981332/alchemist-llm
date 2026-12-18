#!/bin/bash
set -euo pipefail
: "${W:?}"
test ! -e "$W/long8b.jsonl"
for mode in deployed bounded; do
    python3 long.py "$W" "$W/long8b.jsonl" "$mode"
done
sed 's/eval.jsonl.gz/long.jsonl.gz/' ../2026-12-17-decode/archive.py | python3 - "$W/long8b.jsonl"
python3 report.py long.jsonl.gz >long.txt
