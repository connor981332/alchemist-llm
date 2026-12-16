set -e
bash run.sh agentDeep twins:file:16384:2 twins:file:16384:3 twins:file:32768:2 twins:file:32768:3 twins:file:61440:2 twins:file:61440:3
bash run.sh agenthostDeep twins:fast:61440:2 twins:fast:61440:3 twins:fast:32768:2 twins:fast:32768:3 twins:fast:16384:2 twins:fast:16384:3
