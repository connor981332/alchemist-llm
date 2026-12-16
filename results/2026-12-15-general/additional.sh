set -eo pipefail
TRACE27=1 THREADS=4 bash run.sh stockFour 2048
for mode in stockP stockhostP stockhostE stockE; do
  pin=0,2,4,6,8,10,12,14
  [[ $mode == *E ]] && pin=16-23
  TRACE27=1 PIN="$pin" bash run.sh "$mode" 2048
done
for mode in agenthostFull agenthostFullR; do
 keys=(route zones api config cache)
 [[ $mode == *R ]] && keys=(cache config api zones route)
 args=()
 for k in "${keys[@]}"; do args+=("$k-full-90:fast:0:1"); done
 bash run.sh "$mode" "${args[@]}"
done
python -c "print(open('fixtures.py').read()*40)" >/tmp/ms27/corpus
for mode in needle needlehost; do bash run.sh "$mode"; done
