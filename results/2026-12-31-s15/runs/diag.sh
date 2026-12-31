# after the scored runs: margins at the first differences, then one run of a neighbour of each arm. Not pooled with the scored runs
. ${0%/*}/../env.sh; cd $SCRATCH; T=$(cat $R/../2026-12-16-real/eval-list); O=$SCRATCH/agent-raw; rm -f $O/diag.jsonl*
export ARM_LAYERS="${OFF/controlB=/layers=}" ARM_SPLIT="$(auto split 47)"
python3 -B $R/agent/margins.py $O/agent.jsonl.prompts.gz || echo "RUN FAILED margins"
export ARM_LAYERS="layers=ink:0-9+15-23,XARGS=-lm none" ARM_SPLIT="$(trimmed split 47)"
for a in split layers; do echo "== $a-b start $(date +%T)"; python3 -B $R/agent/run.py $SCRATCH/w $O/diag.jsonl $a $T guided 0 || echo "RUN FAILED $a"; cp $SCRATCH/w/server-$a.log $O/server-$a-b.log; done; echo "end $(date +%T)"
