set -eo pipefail
here=$PWD
mkdir -m700 /tmp/ms26
mkdir /tmp/ms26/src
git -C "$HOME/Work/llama.cpp" archive e22e09ea4 | tar xf - -C /tmp/ms26/src
cd /tmp/ms26/src
python "$here/instrument.py"
cmake -G Ninja -B build -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DLLAMA_BUILD_MTMD=OFF -DLLAMA_BUILD_UI=OFF
cmake --build build -j10 --target llama-server
