#!/bin/bash
set -eu
python ../../scripts/decode_ceiling.py gguf "$HOME"/.local/share/models/inkling-2-mini/*IQ3_XXS.gguf >weights-inkling.txt
python ../../scripts/decode_ceiling.py gguf "$HOME"/.local/share/models/qwen4-35b-a3b/*Q4_K_XL*.gguf --cpu 'blk\.([0-9]|1[0-9])\.ffn_.*_exps' --skip 'blk\.40\.' >weights-qwen4.txt
