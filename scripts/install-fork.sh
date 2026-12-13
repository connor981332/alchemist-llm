#!/usr/bin/env bash
# Install a build of our llama.cpp fork next to the official releases, so the services run it.
# Layout matches llama-update: ~/.local/opt/llama.cpp/<name>/ and the 'current' symlink, which the
# services and the ~/.local/bin wrappers use.
#
# Usage: scripts/install-fork.sh [-s SRC] [--no-switch]
#   -s SRC        fork checkout (default $HOME/Work/llama.cpp); builds what is checked out
#   --no-switch   install only; leave 'current' alone
#
# Builds SRC in SRC/build-deploy (Release, Vulkan, binaries find their libraries via $ORIGIN, so the
# installed copy doesn't depend on the build tree), then installs to ~/.local/opt/llama.cpp/fork-<commit>[-dirty]/ and points 'current' at it.
# Roll back to the official build:  ln -sfn ~/.local/opt/llama.cpp/bNNNNN ~/.local/opt/llama.cpp/current
# (or just run llama-update, which points 'current' at the newest official release).
# Restart the running service afterwards (qwen4 restart / inkling restart).
set -euo pipefail

src="$HOME/Work/llama.cpp"; switch=1
while [ $# -gt 0 ]; do
  case "$1" in
    -s) src="$2"; shift ;;
    --no-switch) switch=0 ;;
    -h|--help) sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1 (see --help)" >&2; exit 2 ;;
  esac
  shift
done

root="$HOME/.local/opt/llama.cpp"
bdir="$src/build-deploy"
commit=$(git -C "$src" rev-parse --short=9 HEAD)
git -C "$src" diff --quiet HEAD -- ggml src common tools include || commit="$commit-dirty"
name="fork-$commit"
dest="$root/$name"

cmake -S "$src" -B "$bdir" -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DGGML_NATIVE=ON \
  -DCMAKE_BUILD_RPATH_USE_ORIGIN=ON -DLLAMA_BUILD_TESTS=OFF >/dev/null
cmake --build "$bdir" --config Release -j "$(nproc)" --target llama-server llama-bench llama-cli llama-perplexity llama-fit-params
bin="$bdir/bin"
readelf -d "$bin/llama-server" | grep -q 'RUNPATH.*\$ORIGIN' || { echo "llama-server RUNPATH is not \$ORIGIN-relative; refusing to install" >&2; exit 1; }

echo "Installing $bin -> $dest"
rm -rf "$dest.tmp" && mkdir -p "$dest.tmp"
cp -a "$bin"/llama-* "$bin"/lib*.so* "$dest.tmp/"
git -C "$src" log -1 --format='%H %s' > "$dest.tmp/FORK_COMMIT"
rm -rf "$dest" && mv "$dest.tmp" "$dest" && touch "$dest/.complete"

if [ "$switch" = 1 ]; then
  ln -sfn "$dest" "$root/current"
  echo "Active: $name (restart the running service to use it)"
else
  echo "Installed $name; 'current' unchanged"
fi
