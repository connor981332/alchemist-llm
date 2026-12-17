#!/bin/bash
# Run the diagnostic tool with the service's placement and cache. $DIAG = binary, extra arguments pass through.
export DIAG_TOKENS=${DIAG_TOKENS:-../2026-12-15-turns/snapshot-32768.json}
export GGML_OP_OFFLOAD_MIN_BATCH=${GGML_OP_OFFLOAD_MIN_BATCH:-2048}
model=("$HOME"/.local/share/models/qwen4*/*00001*.gguf)
exec "${DIAG:?set DIAG to the ms28-diag binary}" -m "$model" --fit off -ngl 99 -ot 'blk\.12\.ffn_down.*=CPU,blk\.(1[3-9]|[23][0-9]|40)\.ffn_(up|down|gate_up|gate)_(ch|)exps=CPU' \
  -fa on -ctk q8_0 -ctv q8_0 -t 8 -np 1 -lv ${LV:-2} "$@"
