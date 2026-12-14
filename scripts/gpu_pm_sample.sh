#!/usr/bin/env bash
# Run a command and report the GPU's power-management state while it ran (i915 sysfs, no root needed):
# mean actual clock (act_freq, sampled every 100 ms; 0 while in RC6), mean clock of the awake samples,
# RC6 residency share and mean board power (hwmon energy counter).
#
# Usage: scripts/gpu_pm_sample.sh [-c CARD] [-o SUMMARY_FILE] -- COMMAND [ARGS...]
# Prints one summary line to stderr (and appends it to SUMMARY_FILE); the command's own output is untouched.
set -uo pipefail
card=card1; out=""
while [ $# -gt 0 ]; do
  case "$1" in
    -c) card="$2"; shift ;;
    -o) out="$2"; shift ;;
    --) shift; break ;;
    *) echo "usage: gpu_pm_sample.sh [-c CARD] [-o FILE] -- COMMAND..." >&2; exit 2 ;;
  esac
  shift
done
[ $# -gt 0 ] || { echo "no command" >&2; exit 2; }
gt=/sys/class/drm/$card/gt/gt0
en=$(ls /sys/class/drm/$card/device/hwmon/hwmon*/energy1_input 2>/dev/null | head -1)
samples=$(mktemp)
( while :; do cat "$gt/rps_act_freq_mhz"; sleep 0.1; done ) > "$samples" 2>/dev/null &
sp=$!
t0=$(date +%s%N); rc0=$(cat "$gt/rc6_residency_ms"); e0=$([ -n "$en" ] && cat "$en" || echo 0)
"$@"; rc=$?
t1=$(date +%s%N); rc1=$(cat "$gt/rc6_residency_ms"); e1=$([ -n "$en" ] && cat "$en" || echo 0)
kill "$sp" 2>/dev/null; wait "$sp" 2>/dev/null
line=$(awk -v t0="$t0" -v t1="$t1" -v rc0="$rc0" -v rc1="$rc1" -v e0="$e0" -v e1="$e1" -v state="$(cat "${GPU_PM_STATE_FILE:-/dev/null}" 2>/dev/null)" '
  { n++; s+=$1; if ($1>0) { a++; sa+=$1 } }
  END { ms=(t1-t0)/1e6;
        printf "gpu_pm: %s%.1f s, act_freq mean %.0f MHz (awake samples %.0f MHz, %.0f%% awake), rc6 %.1f%%, power %.1f W\n",
          (state!="" ? "state " state ", " : ""), ms/1000, (n?s/n:0), (a?sa/a:0), (n?100*a/n:0),
          100*(rc1-rc0)/ms, (e1-e0)/1e6/(ms/1000) }' "$samples")
rm -f "$samples"
echo "$line" >&2
[ -n "$out" ] && echo "$line" >> "$out"
exit $rc
