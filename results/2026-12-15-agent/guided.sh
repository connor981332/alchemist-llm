set -e
for m in agentGuideA agenthostGuideB agenthostGuideC agentGuideD; do
  arm=file
  [[ "$m" == *host* ]] && arm=fast
  names=boundary,grace,port,windows,stale,twins,rename,policy
  [[ "$m" == *C || "$m" == *D ]] && names=policy,rename,twins,stale,windows,port,grace,boundary
  bash run.sh "$m" "$names:$arm:0:5"
done
