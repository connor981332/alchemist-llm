set -eo pipefail
for mode in agentControlA agenthostControlB agenthostControlC agentControlD; do
  if [[ $mode =~ [CD]$ ]]; then
    bash run.sh "$mode" range-full-0,cache-full-0,slug-full-0,config-full-0,sql-full-0,unique-full-0,api-full-0,zones-full-0,route-full-0,ledger-full-0:auto,manual:0:2
  else
    bash run.sh "$mode" suite:manual,auto:0:1
  fi
done
