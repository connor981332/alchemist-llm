# four scored runs: layers, split, split, layers. A new server and new workspaces each. Arguments: MAX_TOKENS
. ${0%/*}/../env.sh; cd $SCRATCH; export ARM_LAYERS="${OFF/controlB=/layers=}" ARM_SPLIT="$(auto split $1)"; T=$(cat $R/../2026-12-16-real/eval-list); O=$SCRATCH/agent-raw; rm -f $O/agent.jsonl*
for x in layers:0 split:0 split:1 layers:1; do a=${x%:*}; r=${x#*:}
  echo "== $x helper $(systemctl is-active llama-gpu-awake) start $(date +%T)"; python3 -B $R/agent/run.py $SCRATCH/w $O/agent.jsonl $a $T guided $r || echo "RUN FAILED $x"; cp $SCRATCH/w/server-$a.log $O/server-$a-$r.log
done; echo "end $(date +%T)"
