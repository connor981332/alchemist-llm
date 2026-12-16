set -eo pipefail
here=$PWD
mkdir -p -m700 /tmp/ms27
mkdir /tmp/ms27/src
git -C "$HOME/Work/llama.cpp" archive e22e09ea4 | tar xf - -C /tmp/ms27/src
cd /tmp/ms27/src
python "$here/../2026-12-15-agent/instrument.py"
python "$here/instrument.py"
cmake -G Ninja -B build -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DLLAMA_BUILD_MTMD=OFF -DLLAMA_BUILD_UI=OFF
cmake --build build -j10 --target llama-server test-backend-ops
