#!/bin/bash
set -euo pipefail
: "${W:?}" "${REPOS:?}"
for repo in requests packaging; do
    mkdir "$W/trees/s8-$repo"
    git -C "$REPOS/$repo" archive HEAD | tar -xC "$W/trees/s8-$repo"
done
out=$W/session8.jsonl
test ! -e "$out"
tasks=s8-packaging,s8-requests,$(cat ../2026-12-17-decode/eval-list)
for cell in deployed-explore bounded-guided bounded-explore deployed-guided; do
    python3 agent.py "$W" "$out" "${cell%-*}" "$tasks" "${cell#*-}"
done
python3 ../2026-12-17-decode/archive.py "$out"
