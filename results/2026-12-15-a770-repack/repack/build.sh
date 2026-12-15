#!/usr/bin/env bash
# Build the repacked-layout microbenchmark: shader variants (glslc) and the host program.
set -euo pipefail
cd "$(dirname "$0")"
G="glslc --target-env=vulkan1.3 -O"
for r in 1 2 4; do $G -DORIG -DNUM_ROWS=$r q8.comp -o q8_orig_r$r.spv; done
$G -DVPT=8 -DNUM_ROWS=2 q8.comp -o q8_rp8_r2.spv
for r in 1 2 4; do $G -DVPT=16 -DNUM_ROWS=$r q8.comp -o q8_rp16_r$r.spv; done
for r in 1 2; do $G -DVPT=32 -DNUM_ROWS=$r q8.comp -o q8_rp32_r$r.spv; done
$G -DVPT=16 -DBW -DNUM_ROWS=2 q8.comp -o q8_bw16_r2.spv
$G -DORIG -DNUM_ROWS=4 iq3.comp -o iq3_orig_r4.spv
$G -DORIG -DGRID_BUF -DNUM_ROWS=4 iq3.comp -o iq3_orig_gb_r4.spv
$G -DORIG -DNUM_ROWS=2 iq3.comp -o iq3_orig_r2.spv
for r in 2 4 8; do $G -DVPT=16 -DNUM_ROWS=$r iq3.comp -o iq3_rp16_r$r.spv; done
$G -DVPT=16 -DGRID_BUF -DNUM_ROWS=4 iq3.comp -o iq3_rp16_gb_r4.spv
for r in 2 4; do $G -DVPT=32 -DNUM_ROWS=$r iq3.comp -o iq3_rp32_r$r.spv; done
$G -DVPT=32 -DGRID_BUF -DNUM_ROWS=4 iq3.comp -o iq3_rp32_gb_r4.spv
$G -DVPT=16 -DBW -DNUM_ROWS=4 iq3.comp -o iq3_bw16_r4.spv
g++ -O2 -std=c++17 repack.cpp -lvulkan -o repack
G="glslc --target-env=vulkan1.3 -O"
$G -DORIG -DNUM_ROWS=8 q8.comp -o q8_orig_r8.spv
for r in 2 4; do $G -DORIG -DOVPT=16 -DNUM_ROWS=$r q8.comp -o q8_o16_r$r.spv; $G -DORIG -DOVPT=32 -DNUM_ROWS=$r q8.comp -o q8_o32_r$r.spv; done
$G -DORIG -DNOGRID -DNUM_ROWS=4 iq3.comp -o iq3_orig_ng_r4.spv
$G -DVPT=32 -DNOGRID -DNUM_ROWS=4 iq3.comp -o iq3_rp32_ng_r4.spv
for r in 2 4; do $G -DORIG32 -DNUM_ROWS=$r iq3.comp -o iq3_o32_r$r.spv; done
$G -DORIG32 -DNOGRID -DNUM_ROWS=4 iq3.comp -o iq3_o32_ng_r4.spv
glslc --target-env=vulkan1.3 -O -DORIG -DSPEC_ROWS q8.comp -o q8_ospec.spv
# llama.cpp's own shaders for the "real_*" / "lean_*" variants (fork checkout in $HOME/Work/llama.cpp):
V="$HOME/Work/llama.cpp/ggml/src/ggml-vulkan/vulkan-shaders"
D="-DDATA_A_Q8_0=1 -DB_TYPE=float -DB_TYPEV2=vec2 -DB_TYPEV4=vec4 -DD_TYPE=float -DFLOAT_TYPE=float -DFLOAT_TYPEV2=vec2"
$G -fshader-stage=compute -I"$V" $D "$V/mul_mat_vec.comp" -o real_q8.spv
# the harness addresses each copy through base_work_group_y, so the lean shader's get_offsets is replaced by that
sed 's|    get_offsets(a_offset, b_offset, d_offset);|    a_offset = p.base_work_group_y * (p.batch_stride_a / QUANT_K); b_offset = 0; d_offset = 0;|' \
    "$V/mul_mat_vec_q8_0_lean.comp" > /tmp/lean_x.comp
$G -fshader-stage=compute -I"$V" $D -DUSE_SUBGROUP_ADD=1 /tmp/lean_x.comp -o lean_q8.spv
