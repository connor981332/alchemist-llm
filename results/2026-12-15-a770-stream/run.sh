#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/build"
for run in ${RUNS:-1 2 3 4 5 6}; do
    if (( run >= 4 )); then export SOAK=1; fi
    ../../../scripts/gpu_pm_sample.sh -o ../power.txt -- ./stream >../run$run.txt 2>../pm$run.txt
done
