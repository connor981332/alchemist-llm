#!/usr/bin/env bash
# Build a llama.cpp checkout with the Vulkan backend (Release) into <checkout>/build,
# and optionally run test-backend-ops against the Vulkan device.
#
# Usage: scripts/build-llama.sh [options] [CHECKOUT]     (default CHECKOUT: $HOME/Work/llama.cpp)
#   --release-flags   configure like upstream's ubuntu-vulkan release (GGML_NATIVE=OFF,
#                     GGML_CPU_ALL_VARIANTS=ON, GGML_BACKEND_DL=ON) instead of a native build
#   --clean           delete build/ first (needed when switching between native and --release-flags)
#   -j N              parallel jobs (default: nproc)
#   --test            after building, run test-backend-ops -b Vulkan0
#   --test-only       skip the build, only run the tests
#   --test-args "..." extra test-backend-ops arguments, e.g. "-o MUL_MAT" or "mode perf -o MUL_MAT"
#   --cmake "..."     extra CMake arguments, e.g. "-DGGML_VULKAN_DEBUG=ON"
set -euo pipefail

src="$HOME/Work/llama.cpp"; release=0; clean=0; jobs=$(nproc); build=1; test=0
test_args=""; cmake_extra=""
while [ $# -gt 0 ]; do
  case "$1" in
    --release-flags) release=1 ;;
    --clean) clean=1 ;;
    -j) jobs="$2"; shift ;;
    --test) test=1 ;;
    --test-only) test=1; build=0 ;;
    --test-args) test_args="$2"; shift ;;
    --cmake) cmake_extra="$2"; shift ;;
    -h|--help) sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) echo "unknown option: $1" >&2; exit 2 ;;
    *) src="$1" ;;
  esac
  shift
done

src=$(cd "$src" && pwd)
[ -f "$src/ggml/src/ggml-vulkan/ggml-vulkan.cpp" ] || { echo "not a llama.cpp checkout: $src" >&2; exit 1; }
bdir="$src/build"

if [ "$build" = 1 ]; then
  for t in cmake glslc; do command -v "$t" >/dev/null || { echo "missing build tool: $t" >&2; exit 1; }; done
  [ "$clean" = 1 ] && rm -rf "$bdir"
  # A crash or power loss mid-build can leave empty object files that look up to date; drop them.
  if [ -d "$bdir" ]; then
    n=$(find "$bdir" -name '*.o' -size 0 -print -delete | wc -l)
    [ "$n" -gt 0 ] && echo "removed $n empty object files (interrupted build?); they will be rebuilt"
  fi
  args=(-DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DLLAMA_BUILD_TESTS=ON)
  if [ "$release" = 1 ]; then
    args+=(-DGGML_NATIVE=OFF -DGGML_CPU_ALL_VARIANTS=ON -DGGML_BACKEND_DL=ON
           "-DCMAKE_INSTALL_RPATH=\$ORIGIN" -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON)
  else
    args+=(-DGGML_NATIVE=ON)
  fi
  # The generator can only be chosen when the build directory is first configured.
  if [ ! -f "$bdir/CMakeCache.txt" ] && command -v ninja >/dev/null; then args+=(-G Ninja); fi
  # shellcheck disable=SC2206
  [ -n "$cmake_extra" ] && args+=($cmake_extra)
  echo "+ cmake -S $src -B $bdir ${args[*]}"
  cmake -S "$src" -B "$bdir" "${args[@]}"
  t0=$(date +%s)
  cmake --build "$bdir" --config Release -j "$jobs"
  echo "build took $(( $(date +%s) - t0 ))s"
fi

bin="$bdir/bin"
[ -x "$bin/llama-cli" ] || { echo "no binaries in $bin; build first" >&2; exit 1; }

if [ "$test" = 1 ]; then
  [ -x "$bin/test-backend-ops" ] || { echo "test-backend-ops not built (LLAMA_BUILD_TESTS=OFF?)" >&2; exit 1; }
  echo "+ test-backend-ops -b Vulkan0 $test_args"
  # shellcheck disable=SC2086
  set +e; "$bin/test-backend-ops" -b Vulkan0 $test_args; rc=$?; set -e
  echo "test-backend-ops exit code: $rc"
fi

cd "$src"
dirty=""; git diff --quiet HEAD -- 2>/dev/null || dirty=" (uncommitted changes)"
echo
echo "checkout:  $src"
echo "build:     b$(git rev-list --count HEAD)  commit $(git rev-parse --short=9 HEAD)$dirty"
echo "branch:    $(git rev-parse --abbrev-ref HEAD)"
echo "binary:    $("$bin/llama-cli" --version 2>&1 | grep -m1 '^version' | sed 's/^version: //')"
echo "config:    $(grep -E '^(CMAKE_BUILD_TYPE|GGML_NATIVE|GGML_CPU_ALL_VARIANTS|GGML_BACKEND_DL):' "$bdir/CMakeCache.txt" | sed 's/:[A-Z]*=/=/' | tr '\n' ' ')"
exit "${rc:-0}"
