#!/bin/bash
set -euo pipefail
: "${W:?}"
mkdir -p "$W/trees/s8-maint/trace"
git -C ../.. archive 7d0bdbc scripts docs README.md | tar -xC "$W/trees/s8-maint"
cp *-host.gz *-device.gz "$W/trees/s8-maint/trace/"
test ! -e "$W/maint8.jsonl"
for mode in bounded deployed; do
    python3 maintenance.py "$W" "$W/maint8.jsonl" "$mode"
done
sed 's/eval.jsonl.gz/maint.jsonl.gz/' ../2026-12-17-decode/archive.py | python3 - "$W/maint8.jsonl"
python3 report.py maint.jsonl.gz >maint.txt
