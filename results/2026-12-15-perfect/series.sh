#!/bin/bash
set -eu
bin=/tmp/ms24/build/bin/llama-server
place=(--fit off -ngl 99 -ot 'blk\.12\.ffn_down.*=CPU,blk\.(1[3-9]|[23][0-9]|40)\.ffn_(up|down|gate_up|gate)_(ch|)exps=CPU')
spec=(--spec-type ngram-simple --spec-ngram-simple-size-m 16)
case $1 in
 serial) bash arm.sh serial llama-server "${place[@]}";;
 mtp) bash arm.sh mtp llama-server --spec-type draft-mtp --spec-draft-n-max 3;;
 trace) MS_SPLIT=1 GGML_VK_PERF_LOGGER=1 MS_RS=16 MS_CONTROL=/tmp/ms24/control DEPTHS=512 bash arm.sh trace "$bin" "${place[@]}" "${spec[@]}";;
 oracle) MS_RS=16 MS_CONTROL=/tmp/ms24/control MS_MARGIN=1 bash arm.sh oracle "$bin" "${place[@]}" "${spec[@]}";;
 wide|stock|dense) MS_RS=16 MS_CONTROL=/tmp/ms24/control DEPTHS=512 bash arm.sh "$1" "$bin" "${place[@]}" "${spec[@]}";;
 lookup) MS_RS=7 DEPTHS=512 bash arm.sh lookup "$bin" "${place[@]}" --spec-type ngram-simple --spec-ngram-simple-size-n 3 --spec-ngram-simple-size-m 7;;
 prefix) MS_LENGTHS=/tmp/ms24/lengths MS_RS=16 MS_CONTROL=/tmp/ms24/control MS_MARGIN=1 bash arm.sh prefix "$bin" "${place[@]}" "${spec[@]}";;
 matched) bash arm.sh matched "$bin" --spec-type draft-mtp --spec-draft-n-max 3;;
 plain) bash arm.sh plain "$bin" "${place[@]}";;
 routes) MS_ROUTES=1 MS_RS=16 MS_CONTROL=/tmp/ms24/control DEPTHS=512 bash arm.sh routes "$bin" "${place[@]}" "${spec[@]}";;
 mtp7) DEPTHS=512 bash arm.sh mtp7 "$bin" "${place[@]}" --spec-type draft-mtp --spec-draft-n-max 7;;
 fourthreads) MS_RS=16 MS_CONTROL=/tmp/ms24/control DEPTHS=512 bash arm.sh fourthreads "$bin" "${place[@]}" "${spec[@]}" -t 4;;
 nocm) GGML_VK_DISABLE_COOPMAT=1 MS_RS=16 MS_CONTROL=/tmp/ms24/control DEPTHS=512 bash arm.sh nocm "$bin" "${place[@]}" "${spec[@]}";;
 *) echo "Unknown mode" >&2; exit 2;;
esac
