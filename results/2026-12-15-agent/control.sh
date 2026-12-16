set -e
for m in agentGuideRef1 agenthostGuideRef2 agenthostGuideRef3 agentGuideRef4; do
  bash run.sh "$m" boundary,grace,port,windows,stale,twins,rename,policy:fast:0:6
done
