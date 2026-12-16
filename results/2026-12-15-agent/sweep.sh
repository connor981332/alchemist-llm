set -e
for mode in stockwide stockhost tailwide; do bash run.sh "$mode" 4096; done
for mode in prefillserial1 prefillmtp1 prefillmtp2 prefillserial2; do bash run.sh "$mode" 32768; done
