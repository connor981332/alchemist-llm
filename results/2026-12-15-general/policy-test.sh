set -eo pipefail
i=0
for profile in four efficiency efficiency four; do
  TRACE27=1 bash policy.sh "$profile" "stockPolicy${profile}$((++i))" 2048
done
for mode in agentPolicyA agentPolicyB agentPolicyC agentPolicyD; do
  if [[ $mode =~ [BC]$ ]]; then
    bash policy.sh performance "$mode" suite:fast:0:1
  else
    bash policy.sh standard "$mode" suite:fast:0:1
  fi
done
