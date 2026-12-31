cd $SCRATCH; M=$HOME/.local/share/models/qwen4-35b-a3b/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf
B=$HOME/Work/llama.cpp/build/bin; F=$PWD/cand/build/bin
r(){ echo "$1 $(env $3 $2/llama-bench -m $M -ngl 99 -ncmoe 20 -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p 512 -n 0 -r 12 -o jsonl 2>/dev/null | python3 -I -c "
import sys,json,statistics as s
x=json.loads(sys.stdin.readline())['samples_ts']; print('median %.1f'%s.median(x),' '.join('%.0f'%v for v in x))")"; }
for a in 1 2 3 3 2 1; do case $a in 1) r b13728 $B A=1;; 2) r fixed $F A=1;; 3) r fixed_opt1 $F GGML_VK_SPIRV_OPT=1;; esac; done | tee raw/qwen-pp.txt
