#!/bin/bash
# tg128 across builds, forward then reversed. $W holds the builds of the older revisions.
set -u
W=${W:?}
fork=$HOME/Work/llama.cpp/build/bin/llama-bench
ink=("$HOME"/.local/share/models/inkling*/*IQ3_XXS.gguf)
qwen=("$HOME"/.local/share/models/qwen4*/*00001*.gguf)
run() {
  local bin=$fork; unset GGML_VK_DISABLE_CODEGEN
  case $1 in
    installed) bin=$HOME/.local/opt/llama.cpp/current/llama-bench; [[ -x $bin ]] || bin=$(command -v llama-bench);;
    bis-*|b13338|b13359) bin=$W/$1/build/bin/llama-bench;;
    nocodegen) export GGML_VK_DISABLE_CODEGEN=1;;
  esac
  echo "== $1 $2"
  if [[ $2 == inkling ]]; then "$bin" -m "$ink" -ngl 99 -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p ${P:-0} -n 128 -r ${R:-6}
  else "$bin" -m "$qwen" -ngl 99 -ncmoe 20 -fa 1 -t 8 -ctk q8_0 -ctv q8_0 -p ${P:-0} -n 128 -r ${R:-6}; fi 2>&1 | grep -E '^\|.*(tg|pp)[0-9]|rror'
}
for m in ${MODELS:-inkling qwen4}; do
  for a in "$@"; do run "$a" $m; done
  for ((i=$#;i>0;i--)); do run "${!i}" $m; done
done
