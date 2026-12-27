#!/bin/bash
# run.sh BINDIR LOGDIR : a second profile from other work than coding, then each profile on held-out prompts of both kinds
cd "$(dirname "$0")"; export BIN=$1 LOGDIR=$2 LD_LIBRARY_PATH=$1; S11=../../2026-12-25-s11; T=$2/profile-run; mkdir -p "$T"; cp prompts.json $S11/coding.py "$T"
export GGML_OP_OFFLOAD_MIN_BATCH=288 LLAMA_UBATCH_MAX=4096 LLAMA_ADMIT=2 LLAMA_HOT_MIB=auto LLAMA_HOT_BALANCE=4096 BASE='-c 262144 -b 8192 -ub 1024 -ngl 99 --fit off -ncmoe 40'
C=$(realpath $S11/train.counts); D=$(pwd)
[ -f other.counts ] || python3 -B "$T/coding.py" "$T/dump.jsonl" other-train 128 1 0 "dump,LLAMA_HOT=$C,LLAMA_HOT_DUMP=$D/other.counts"
python3 - "$C" other.counts mixed.counts <<'P'
import sys   # both profiles with equal weight per layer
r = lambda f: {l.split()[0]: list(map(int, l.split()[1:])) for l in open(f)}
a, b = r(sys.argv[1]), r(sys.argv[2])
with open(sys.argv[3], 'w') as f:
    for k in a: x, y = sum(a[k]), sum(b[k]); print(k, *(round(10000*(p/x + q/y)) for p, q in zip(a[k], b[k])), file=f)
P
for set in heldout other-heldout; do echo "== $set"
  python3 -B "$T/coding.py" "$T/$set.jsonl" $set 192 2 3 "code,LLAMA_HOT=$C" "other,LLAMA_HOT=$D/other.counts" "mixed,LLAMA_HOT=$D/mixed.counts" "none,LLAMA_HOT=-"
done
