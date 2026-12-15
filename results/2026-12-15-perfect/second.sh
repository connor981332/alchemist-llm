#!/bin/bash
set -eu
here=$PWD
cd /tmp/ms24
python "$here/routes.py"
cmake --build build --target llama-server -j6 >/tmp/buildroutes24 2>&1
cd "$here"
for mode in routes matched prefix plain; do
    bash series.sh "$mode" >/tmp/res"$mode" 2>&1
done
bash controls.sh
