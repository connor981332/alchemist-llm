#!/bin/bash
set -eu
mode=$1
bin=$2
shift 2
bash start.sh "$bin" "$@" >"/tmp/$mode.log24" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
echo "$pid" >/tmp/p24
for second in {1..300}; do
    kill -0 "$pid"
    if grep -q "model loaded" "/tmp/$mode.log24"; then break; fi
    sleep 1
done
grep -q "model loaded" "/tmp/$mode.log24"
python run.py "$mode" ${DEPTHS:-512 16384 32768}
