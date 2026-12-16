set -e
bash run.sh stockDeep 16384 32768 61440
bash run.sh stockhostDeep 32768
bash run.sh profileGPU 32768
bash run.sh profilehost 32768
