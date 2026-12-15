#!/bin/bash
set -eu
here=$PWD
cd /tmp/ms24
python "$here/wide.py"
cmake --build build --target llama-server test-backend-ops -j10 >/tmp/widebuild24 2>&1
MS_WIDE=1 build/bin/test-backend-ops -b Vulkan0 >/tmp/test24 2>&1
cd "$here"
bash series.sh stock >/tmp/resstock 2>&1
MS_WIDE=1 bash series.sh wide >/tmp/reswide 2>&1
