set -e
bash run.sh agentA held:file,replace,check,fast:0:0
bash run.sh agenthostB held:file,replace,check,fast:0:0
bash run.sh agenthostC held:fast,check,replace,file:0:1
bash run.sh agentD held:fast,check,replace,file:0:1
