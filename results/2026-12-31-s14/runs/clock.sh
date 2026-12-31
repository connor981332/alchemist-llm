. ./env.sh; G=/sys/class/drm/card1/gt/gt0/rps_act_freq_mhz; rm -f raw/clock.txt
samp() { while :; do echo "$(date +%s.%N) $(cat $G)"; sleep 0.02; done > raw/clock-$1.log & P=$!; }
sum() { kill $P; wait $P 2>/dev/null; sort -k2n raw/clock-$1.log | awk -v n=$1 '{a[NR]=$2; s+=$2; z+=($2==0)} END{printf "%s: %d samples, mean %.0f MHz, median %d, asleep (0) %.0f%%\n",n,NR,s/NR,a[int(NR/2)+1],100*z/NR}' >> raw/clock.txt; }
for x in "controlB $CTLB" "split $(bal split count 3280)"; do n=${x%% *}; samp bench-$n; python3 $R/bench.py llama raw/clock-bench.txt 1 5 "${x#* }"; sum bench-$n; samp server-$n; python3 $R/bench.py server raw/clock-server.txt 1 t1,t1,t1 "${x#* }"; sum server-$n; done; cat raw/clock.txt
