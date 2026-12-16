set -eo pipefail
for mode in agenthostSearch agenthostReverse; do
  keys=(route zones api config cache)
  methods=(list inventory exact span callers)
  if [[ $mode == agenthostReverse ]]; then
    keys=(cache config api zones route)
    methods=(callers span exact inventory list)
  fi
  args=()
  for k in "${keys[@]}"; do
    for m in "${methods[@]}"; do args+=("$k-$m-90:fast:0:1"); done
  done
  bash run.sh "$mode" "${args[@]}"
done
