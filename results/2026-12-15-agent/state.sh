set -e
for m in stockZero stockOne; do bash run.sh "$m" 4096; done
bash run.sh tailhostCheck 32768
