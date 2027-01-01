# all correctness checks of the final build. Nothing is timed here. The suites of both builds, then expert parity and the distance from the CPU
. ${0%/*}/../env.sh; D=$R/runs; cd $SCRATCH
while pgrep -f bin-ink/test-backend-ops >/dev/null; do sleep 3; done
bash $D/suite.sh clean suite-clean > raw/suite-clean.sum 2>&1 & bash $D/correct.sh final > raw/correct.sum 2>&1; wait
echo "suites and parity done $(date +%T)"; bash $D/kl.sh final > raw/kl.sum 2>&1; echo "kl done $(date +%T)"; cat raw/suite-*.sum raw/kl.sum; grep -iE 'pass|fail|worst|same' raw/correct.sum
