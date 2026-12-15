#!/bin/bash
set -eu
bin=$1
shift
exec "$bin" -m "$HOME"/.local/share/models/qwen4*/*00001*.gguf -lv 4 --port 18924 -c 262144 --fit on --fit-target 1024 -fa on -b 2048 -ub 1024 -t 8 -np 1 --jinja -ctk q8_0 -ctv q8_0 "$@"
