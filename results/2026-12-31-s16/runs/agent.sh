# agent.sh smoke | placed | score [pairs] | retry      the runs of agent/PLAN.md. OUT: $SCRATCH/agent-smoke or agent-raw
. ${0%/*}/../env.sh; . $R/arms.sh; cd $SCRATCH; P=$R/agent/plan.json
case $1 in
placed) python3 -B $R/placed.py "$ARM_SPLIT" "$(placement explicit-0 0)" "$ARM_SPLIT_B" "$ARM_SPLIT_C" "$ARM_LAYERS" "$ARM_LAYERS_B" "$ARM_LAYERS_C" | tee $SCRATCH/raw/placed.txt;;
smoke) python3 - $P > $SCRATCH/smoke.json <<'P'
import json, sys; p = json.load(open(sys.argv[1])); p['blocks'] = [dict(block='smoke', order=['layers', 'split'], tasks=[p['smoke']])]; p['run'] = ['a']; print(json.dumps(p))
P
  python3 -B $R/agent/run.py $SCRATCH/w $SCRATCH/agent-smoke $SCRATCH/smoke.json;;
score) python3 -B $R/agent/run.py $SCRATCH/w $SCRATCH/agent-raw $P ${2:-a,b};;
retry) python3 -B $R/agent/run.py $SCRATCH/w $SCRATCH/agent-raw $P retry;;
esac
