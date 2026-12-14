# Stock llama.cpp vs the fork (2026-12-13)
Official b13171 Vulkan release (`-b prebuilt`) against the fork `fork-8ba597086` (`-b installed`), same day, runs
ordered stock-fork-fork-stock per model. Services stopped during the runs. Summary in the top-level README
("Gains over stock llama.cpp").

- `lb-{inkling,qwen4}-{stock,fork}-p{1,2}.*`: llama-bench pp512/tg128 at depth 0 and 16384, `-r 2 -t 8 -ctk q8_0
  -ctv q8_0`; Inkling UD-IQ3_XXS `-ngl 99 -fa 1`, Qwen4 UD-Q4_K_XL `-ngl 99 -ncmoe 20 -fa 1`.
- `srv-{inkling,qwen4}-{stock,fork}-p{1,2}.*`: `scripts/bench.sh --server` with each service's arguments (see the
  `# command:` line; Inkling UD-IQ4_XS with experts of layers 0-6 and 17-23 on the CPU, `-ub 2048`; Qwen4 256K with
  `--fit`, `-ub 1024`, MTP x3), effort none/off, short (~9-11K tokens) and deep (62-81K, needle) prompts from the
  fork checkout's `src/`. `.server.log` has the MTP draft acceptance (stock 0.55-0.57, fork 0.52-0.57).
- `fit-qwen4-{b13171,fork-8ba597086}.txt`: `llama-fit-params` for the Qwen4 service (without the MTP options, which it
  doesn't accept): both builds put the experts of blocks 13-40 on the CPU.

Means: Inkling tg128 16.21 -> 33.27, at 16K 15.12 -> 30.86; pp512 317.3 -> 432.6, at 16K 196.8 -> 356.0. Qwen4 tg128
24.00 -> 28.19, at 16K 21.32 -> 25.56; pp512 277.7 -> 322.7 (noisy), at 16K 179.6 -> 242.1. Inkling service: short
prompt 281.7 -> 374.5, generation 12.2 -> 19.1; deep prompt 138.5 -> 305.3, generation 10.1 -> 17.7. Qwen4 service:
short prompt 256.9 -> 291.1, deep 168.6 -> 202.2; generation stock 26.1 / 22.7 (short), 26.2 / 23.4 (deep), fork 22.9 /
23.1, 22.5 / 22.7: no gain, possibly a few percent slower; unresolved.
