set -eo pipefail
/tmp/ms27/src/build/bin/test-backend-ops -b Vulkan0 2>&1 | gzip >research.gz
for n in 32 64 128 256 512 1024 2048; do
 TRACE27=1 GGML_OP_OFFLOAD_MIN_BATCH=$n bash run.sh stock$n 2048
done
for mode in stockhostState tailhostState; do bash run.sh "$mode" 4096; done
for mode in prefillhostserial prefillhost profilehost; do TRACE27=1 bash run.sh "$mode" 16384; done
