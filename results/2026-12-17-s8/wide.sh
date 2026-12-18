#!/bin/bash
# Apply on the pristine archive already patched with narrow.patch.
set -euo pipefail
src=${SRC:-/tmp/s8src}
cd "$src"
patch -p1 < "$OLDPWD/wide.patch"
cmake --build build -j6 --target test-backend-ops llama-bench llama-server > /tmp/s8widebuild 2>&1
cd -
export B="$src/build/bin" BIN="$src/build/bin/llama-server"
mkdir wide
cd wide
# Control, trace hooks and disabled code path unchanged. Repeat both suites.
bash ../kernels.sh
bash ../isolated.sh > isolated.txt
python3 ../splits.py > splits.txt
python3 ../replay8.py "$W" > replay.txt
