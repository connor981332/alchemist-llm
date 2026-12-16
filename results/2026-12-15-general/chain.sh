set -eo pipefail
for mode in agentChainA agenthostChainB agenthostChainC agentChainD; do
  projects=(fleet courier rail)
  [[ $mode =~ [CD]$ ]] && projects=(rail courier fleet)
  args=()
  arm=manual
  [[ $mode == *host* ]] && arm=fast
  for p in "${projects[@]}"; do
    for j in 0 1 2; do args+=("$p$j-full-0:$arm:0:1"); done
  done
  bash run.sh "$mode" "${args[@]}"
done
