# every correctness check on the final build, one after the other
. ${0%/*}/../env.sh; D=$R/runs; bash $D/suite.sh ink suite-final; bash $D/correct.sh final | grep -iE 'pass|fail|worst|same' ; bash $D/kl.sh final; bash $D/qwen.sh
