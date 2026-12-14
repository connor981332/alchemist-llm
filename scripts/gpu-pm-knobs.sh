#!/usr/bin/env bash
# Root helper for power-management experiments on an Intel Arc GPU (i915): applies one named knob state at a
# time, chosen by an unprivileged user through a control file, and puts every knob back when it exits.
#
# Usage (as root, blocks until Ctrl-C):  gpu-pm-knobs.sh CONTROL_FILE [CARD]
#   CONTROL_FILE  a file the benchmark user writes one state name into (created if missing, owned by SUDO_USER)
#   CARD          DRM card name (default card1)
# States (anything else is ignored):
#   default           everything at its value when the helper started
#   ignore_eff        slpc_ignore_eff_freq=1
#   powersave         slpc_power_profile=power_saving
#   floor1800 / floor2400   rps_min_freq_mhz=1800 / 2400
#   forcewake         hold i915_forcewake_user open (keeps the GPU out of RC6)
#   fw_floor2400      forcewake + rps_min_freq_mhz=2400
# The applied state is echoed to CONTROL_FILE.applied. Only the sysfs/debugfs files named above are written.
set -euo pipefail

ctl=${1:?usage: gpu-pm-knobs.sh CONTROL_FILE [CARD]}; card=${2:-card1}
[ "$(id -u)" = 0 ] || { echo "run as root (sudo)" >&2; exit 1; }
gt=/sys/class/drm/$card/gt/gt0
[ -d "$gt" ] || { echo "no $gt" >&2; exit 1; }
minor=$(cut -d: -f2 "/sys/class/drm/$card/dev")
pci=$(basename "$(readlink -f "/sys/class/drm/$card/device")")
fw=""
for d in "/sys/kernel/debug/dri/$pci" "/sys/kernel/debug/dri/$minor"; do
  [ -e "$d/i915_forcewake_user" ] && { fw="$d/i915_forcewake_user"; break; }
done
[ -n "$fw" ] || echo "warning: i915_forcewake_user not found (debugfs mounted?); forcewake states will fail" >&2

orig_min=$(cat "$gt/rps_min_freq_mhz")
orig_eff=$(cat "$gt/slpc_ignore_eff_freq")
orig_prof=$(sed -E 's/.*\[([a-z_]+)\].*/\1/' "$gt/slpc_power_profile")
fw_pid=""

release_fw() { if [ -n "$fw_pid" ]; then kill "$fw_pid" 2>/dev/null || true; wait "$fw_pid" 2>/dev/null || true; fw_pid=""; fi; }
hold_fw() { [ -n "$fw_pid" ] && return; [ -n "$fw" ] || return 1; ( exec 3<"$fw"; exec sleep infinity ) & fw_pid=$!; }
set_knobs() {  # min_mhz ignore_eff profile forcewake(0/1)
  release_fw
  echo "$2" > "$gt/slpc_ignore_eff_freq"
  echo "$3" > "$gt/slpc_power_profile"
  # raising the floor above the current max (or lowering it) is accepted by i915 as long as min <= max
  echo "$1" > "$gt/rps_min_freq_mhz"
  [ "$4" = 1 ] && hold_fw
  return 0
}
restore() { set_knobs "$orig_min" "$orig_eff" "$orig_prof" 0; echo "restored: min $orig_min, ignore_eff $orig_eff, profile $orig_prof, no forcewake"; }
trap 'restore; rm -f "$ctl.applied"; exit 0' INT TERM EXIT

[ -f "$ctl" ] || { echo default > "$ctl"; [ -n "${SUDO_USER:-}" ] && chown "$SUDO_USER" "$ctl"; }
echo "control file $ctl; forcewake file ${fw:-none}; start: min $orig_min ignore_eff $orig_eff profile $orig_prof"
cur=""
while :; do
  want=$(head -c 32 "$ctl" 2>/dev/null | tr -cd 'a-z0-9_' || true)
  if [ "$want" != "$cur" ]; then
    case "$want" in
      default)      set_knobs "$orig_min" "$orig_eff" "$orig_prof" 0 ;;
      ignore_eff)   set_knobs "$orig_min" 1 "$orig_prof" 0 ;;
      powersave)    set_knobs "$orig_min" "$orig_eff" power_saving 0 ;;
      floor1800)    set_knobs 1800 "$orig_eff" "$orig_prof" 0 ;;
      floor2400)    set_knobs 2400 "$orig_eff" "$orig_prof" 0 ;;
      forcewake)    set_knobs "$orig_min" "$orig_eff" "$orig_prof" 1 ;;
      fw_floor2400) set_knobs 2400 "$orig_eff" "$orig_prof" 1 ;;
      *) sleep 0.2; continue ;;
    esac
    cur=$want; echo "$cur" > "$ctl.applied"; echo "$(date +%T) applied $cur"
  fi
  sleep 0.2
done
