set -eo pipefail
for n in 2048 1024 512 256 128 64 32; do
 TRACE27=1 GGML_OP_OFFLOAD_MIN_BATCH=$n bash run.sh stockR$n 2048
done
for mode in prefillhost prefillhostserial; do TRACE27=1 bash run.sh "${mode}R" 16384; done
CAP=1 bash run.sh tailhostStateOne 4096
CAP=0 bash run.sh tailhostStateZero 4096
TRACE27=1 THREADS=4 bash run.sh stockhostFour 2048
TRACE27=1 UB=512 bash run.sh stockhostHalf 2048
TRACE27=1 bash run.sh stockhostserial 2048
for mode in stockhostStatePair stockhostserialStatePair; do bash run.sh "$mode" 4096; done
