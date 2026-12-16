#!/bin/bash
# Research only. Pass the measured worker profile explicitly. No live migration.
set -eu
case "$1" in
  standard) threads=8; threshold=2048; pin=;;
  performance) threads=8; threshold=2048; pin=0,2,4,6,8,10,12,14;;
  four) threads=4; threshold=512; pin=;;
  efficiency) threads=8; threshold=512; pin=16-23;;
  *) echo 'Expected standard, performance, four or efficiency on the reference i9' >&2; exit 2;;
esac
shift
export GGML_OP_OFFLOAD_MIN_BATCH=$threshold THREADS=$threads PIN=$pin
exec bash run.sh "$@"
