#!/usr/bin/env bash
# Keep an Intel Arc GPU (i915) awake and clocked up while llama-server is working, and let it idle otherwise.
#
# Why (findings 19 and 21): with MoE experts on the CPU the GPU idles between graph splits; i915/GuC SLPC then lowers
# the clock, and every restart pays a wake-up. Measured on the services (finding 21, A770, fork build, MTP on):
#   Qwen4 generation 28.3 -> 35.4 tok/s (+25%) with forcewake + 2400 MHz floor, board power 93 -> 132 W while generating;
#   Inkling 20.0 -> 22.3 tok/s (+11%), 116 -> 143 W. Floor alone: Qwen4 +13% (2400) / +6% (1800); forcewake alone +16%.
#   Held while idle, forcewake + floor costs +49 W (38 -> 87 W), so this helper holds them only while the server works.
#   A floor alone costs nothing idle (the GPU still enters RC6): FORCEWAKE=0 MIN_FREQ=2400 is the cheap variant.
# How: every POLL seconds, read the CPU time of all llama-server processes from /proc. When they used more than
# BUSY_CPU cores over the last interval, hold the knobs; release them after IDLE_SECS without work.
# Runs as root (writes sysfs, opens debugfs); see configs/systemd/llama-gpu-awake.service. Stop it and every knob is
# back at the value it had when the helper started.
#
# Settings (environment): CARD (card1), MIN_FREQ (MHz floor while busy; empty = don't touch), FORCEWAKE (1 = hold
# forcewake while busy), BUSY_CPU (0.5), IDLE_SECS (2), POLL (0.25). DRY_RUN=1 only prints what it would do.
# Turn it off: sudo systemctl disable --now llama-gpu-awake (every knob goes back to its value at start).
set -euo pipefail

card=${CARD:-card1}; min_freq=${MIN_FREQ-2400}; forcewake=${FORCEWAKE:-1}
busy_cpu=${BUSY_CPU:-0.5}; idle_secs=${IDLE_SECS:-2}; poll=${POLL:-0.25}; dry=${DRY_RUN:-0}

gt=/sys/class/drm/$card/gt/gt0
[ -d "$gt" ] || { echo "no $gt" >&2; exit 1; }
[ "$dry" = 1 ] || [ "$(id -u)" = 0 ] || { echo "needs root (or DRY_RUN=1)" >&2; exit 1; }
pci=$(basename "$(readlink -f "/sys/class/drm/$card/device")")
minor=$(cut -d: -f2 "/sys/class/drm/$card/dev")
fw=""
for d in "/sys/kernel/debug/dri/$pci" "/sys/kernel/debug/dri/$minor"; do
  [ -e "$d/i915_forcewake_user" ] && { fw="$d/i915_forcewake_user"; break; }
done
if [ "$forcewake" = 1 ] && [ -z "$fw" ] && [ "$dry" != 1 ]; then echo "i915_forcewake_user not found (debugfs?)" >&2; exit 1; fi

orig_min=$(cat "$gt/rps_min_freq_mhz")
hz=$(getconf CLK_TCK)
fw_pid=""; held=0

say() { echo "$(date +%T) $*"; }
hold() {
  [ "$held" = 1 ] && return; held=1; say "busy: hold${min_freq:+ floor $min_freq MHz}$([ "$forcewake" = 1 ] && echo ' + forcewake')"
  [ "$dry" = 1 ] && return
  [ -n "$min_freq" ] && echo "$min_freq" > "$gt/rps_min_freq_mhz"
  if [ "$forcewake" = 1 ]; then ( exec 3<"$fw"; exec sleep infinity ) & fw_pid=$!; fi
}
release() {
  [ "$held" = 0 ] && return; held=0; say "idle: release"
  [ "$dry" = 1 ] && return
  if [ -n "$fw_pid" ]; then kill "$fw_pid" 2>/dev/null || true; wait "$fw_pid" 2>/dev/null || true; fw_pid=""; fi
  [ -n "$min_freq" ] && echo "$orig_min" > "$gt/rps_min_freq_mhz"
  return 0
}
trap 'release; exit 0' INT TERM
trap 'release' EXIT

# total CPU ticks (user + system) of all llama-server processes
ticks() {
  local t=0 p f
  for p in $(pgrep -x llama-server || true); do
    f=$(cat "/proc/$p/stat" 2>/dev/null) || continue
    f=${f##*) }                      # drop "pid (comm) "; fields now start at state (field 3)
    set -- $f
    t=$((t + ${12} + ${13}))         # utime, stime (fields 14, 15)
  done
  echo "$t"
}

say "watching llama-server on $card: floor ${min_freq:-unchanged} (now $orig_min), forcewake $forcewake, busy > $busy_cpu cores"
prev=$(ticks); last_busy=0
while :; do
  sleep "$poll"
  now=$(ticks); d=$((now - prev)); prev=$now
  [ "$d" -lt 0 ] && d=0             # a process exited
  if awk -v d="$d" -v hz="$hz" -v p="$poll" -v b="$busy_cpu" 'BEGIN { exit !(d / hz / p > b) }'; then
    last_busy=$(date +%s); hold
  elif [ "$held" = 1 ] && [ $(( $(date +%s) - last_busy )) -ge "$idle_secs" ]; then
    release
  fi
done
