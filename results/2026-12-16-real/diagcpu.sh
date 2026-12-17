#!/bin/bash
# The same tool on the CPU backend only, with float caches unless given.
export DIAG_TOKENS=${DIAG_TOKENS:-../2026-12-15-turns/snapshot-32768.json}
model=("$HOME"/.local/share/models/qwen4*/*00001*.gguf)
exec "${DIAG:?set DIAG to the ms28-diag binary}" -m "$model" --fit off --device none -ngl 0 -fa on -t 8 -np 1 -lv 2 "$@"
