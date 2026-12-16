set -e
for m in agentExplore agenthostExplore agenthostReverse agentReverse; do
  arm=file
  [[ "$m" == *host* ]] && arm=fast
  names=boundary,grace,port,windows
  [[ "$m" == *Reverse ]] && names=windows,port,grace,boundary
  bash run.sh "$m" "$names:$arm:0:4"
done
