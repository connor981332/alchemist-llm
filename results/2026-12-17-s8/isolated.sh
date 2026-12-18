#!/bin/bash
set -euo pipefail
for run in control1 narrow1 narrow2 control2; do
    unset S8_NARROW
    if [[ $run == narrow* ]]; then export S8_NARROW=1; fi
    echo "$run"
    "${B:-/tmp/s8src/build/bin}/test-backend-ops" perf -b Vulkan0 -o MUL_MAT -p 'type_a=q8_0,type_b=f32,m=(64,n=1,k=2048|260,n=1,k=8192),' 2>&1
done
