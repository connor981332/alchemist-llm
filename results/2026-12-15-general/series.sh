set -eo pipefail
sha256sum -c freeze
for mode in agentA agenthostB agenthostC agentD; do
 if [[ $mode =~ [CD]$ ]]; then
   bash run.sh "$mode" range-full-0,cache-full-0,slug-full-0,config-full-0,sql-full-0,unique-full-0,api-full-0,zones-full-0,route-full-0,ledger-full-0:fast,patch:0:2
 else
   bash run.sh "$mode" suite:patch,fast:0:1
 fi
done
bash run.sh agentHistory suite:file:0:1
for n in 90 180 335; do
 for mode in agentBase agenthostSelect; do
   arm=fast
   [[ $mode == agentBase ]] && arm=patch
   args=()
   for strategy in full graph; do
     for rep in 1 3; do args+=("config-$strategy-$n:$arm:0:$rep"); done
   done
   bash run.sh "$mode" "${args[@]}"
 done
done
