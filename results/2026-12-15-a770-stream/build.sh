#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
mkdir -p build
V="$HOME/Work/llama.cpp/ggml/src/ggml-vulkan/vulkan-shaders"
python3 stage.py "$V"
G=(glslc --target-env=vulkan1.3 -O -I"$V")
for i in 1 2 4 8 16 LINEAR BLOCK; do
    flag="-DN=$i"
    if [[ $i == LINEAR || $i == BLOCK ]]; then flag=-D$i; fi
    "${G[@]}" "$flag" stream.comp -o build/$i.spv
done
for i in order unpack full; do
    src=build/$i.comp
    if [[ $i == full ]]; then src=$V/mul_mat_vecq.comp; fi
    "${G[@]}" -DDATA_A_Q5_K=1 -DD_TYPE=float -DFLOAT_TYPE=float -DFLOAT_TYPEV2=vec2 -DACC_TYPE=float -DUSE_SUBGROUP_ADD_NO_SHMEM=1 "$src" -o build/$i.spv
done
for f in build/*.spv; do
    spirv-val --target-env vulkan1.3 "$f"
    echo "$f $(spirv-dis "$f" | grep -c OpLoad) loads"
done
g++ -std=c++17 -O3 stream.cpp -lvulkan -o build/stream
