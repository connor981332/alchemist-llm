#!/bin/bash
set -eu
for mode in mtp7 fourthreads nocm; do bash series.sh "$mode" >/tmp/res"$mode" 2>&1; done
bash ceiling.sh
here=$PWD
cd /tmp/ms24
sed -i 's/constexpr uint32_t mul_mat_vec_max_cols = 8;/constexpr uint32_t mul_mat_vec_max_cols = 9;/' ggml/src/ggml-vulkan/ggml-vulkan-types.h
cmake --build build --target llama-server test-backend-ops -j10 >/tmp/densebuild24 2>&1
build/bin/test-backend-ops -b Vulkan0 >/tmp/dense-test24 2>&1
cd "$here"
bash series.sh dense >/tmp/resdense 2>&1
