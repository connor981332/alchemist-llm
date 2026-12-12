#!/usr/bin/env bash
# Print the hardware/software facts every benchmark result should record.
# Contains no hostnames, usernames or addresses, so it is safe to paste publicly.
set -uo pipefail
echo "date:        $(date -u +%Y-%m-%dT%H:%MZ)"
echo "cpu:         $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2- | sed 's/^ //')"
echo "ram:         $(awk '/MemTotal/{printf "%.0f GiB", $2/1048576}' /proc/meminfo)"
echo "kernel:      $(uname -r)"
for d in /sys/class/drm/card*/device; do
  [ -r "$d/vendor" ] && [ "$(cat "$d/vendor")" = 0x8086 ] || continue
  echo "gpu:         $(lspci -s "$(basename "$(readlink -f "$d")")" 2>/dev/null | cut -d: -f3- | sed 's/^ //')  [id $(cat "$d/device")]"
  echo "kmd:         $(basename "$(readlink -f "$d/driver")")"
done
command -v pacman >/dev/null && echo "mesa:        $(pacman -Q mesa 2>/dev/null | cut -d' ' -f2)"
command -v vulkaninfo >/dev/null && echo "vk driver:   $(vulkaninfo --summary 2>/dev/null | grep -m1 driverInfo | cut -d= -f2- | sed 's/^ //')"
command -v llama-server >/dev/null && echo "llama.cpp:   $(llama-server --version 2>&1 | grep -m1 version | sed 's/^version: //')"
command -v llama-cli >/dev/null && llama-cli --list-devices 2>&1 | grep -E 'Vulkan[0-9]|SYCL[0-9]' | sed 's/^ */device:      /'
