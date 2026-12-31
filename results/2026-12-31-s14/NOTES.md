# Session 14: Inkling IQ4_XS with split experts

December 31. Conclusions in [finding 39](../../docs/findings/39-inkling-split-experts.md). A770, kernel 7.3.6-17 (running), Mesa 26.3.1, `sysinfo.txt`.
b13852 was the newest upstream tag, so the fork needed no rebase. linux-omarchy 7.3.11-2 is available and deferred. No llama service was active, `llama-gpu-awake` was, and an idle Ollama
had no model loaded. Nothing was stopped. No deployment, fork publication or upstream post. No machine checks or GPU resets.

| Binary | Commit |
|---|---|
| clean | efdb27839, `alchemist`, b13852 |
| ink | aee20f962, `moonshot-s14` (local): the 12 commits of `moonshot-s12` replayed on b13852 plus two for Inkling. `patches/` |

`moonshot-s12` (6939cff89) is unchanged. Replay conflicts: only the reserve blocks in `llama-context.cpp`. TOP_K merged cleanly. Upstream's radix path needs no scratch, ours still bounds the other one.

## Reproduce
Set `SCRATCH`, put the binaries in `$SCRATCH/bin-clean` and `bin-ink`, run `mkinputs.py LLAMA_CPP_REPO $SCRATCH/in` (prompts come from the public tag b13852) and copy `place/` to `$SCRATCH/place`.
`env.sh` has the arms, `runs/` the exact runs. The build's RUNPATH points at the build tree, so set `LD_LIBRARY_PATH`.
- `ink.py` server and memory watch, `turns.py` streaming turns, `bench.py` `bench_server.py` and llama-bench, `trace.py` routing, `place.py` placements, `tpar.cpp` and `kl.cpp` correctness

## Raw files
- `base.txt` clean mmap, clean pinned, port with the split off. `qwen-port*.txt` Qwen4 on the port, `qwen-final.txt` on the final build (one order)
- `ex1.txt` placements, `ex2.txt` share of the host in prompts, `ex3.txt` threads. One order each, exploratory
- `f1.txt` coding turns with overlapped and serialized host work. `f2.txt`, `f3.txt` long prompts at the lower and the service's ceiling
- `f4-llama.txt`, `f4-server.txt` llama-bench and `bench_server.py`. `f4-full-refused.txt` the first near-full try, 198,495 tokens, refused as too long. `f6-full.txt` the valid one
- `f5.txt` prompts of 93 to 252 tokens by `LLAMA_HOT_MAX_TOKENS`. `f7a.txt`, `f7b.txt` coding turns with 47. `clock.txt` GPU clock
- `parity-*.txt`, `kl-*.txt`, `greedy-*.json`, `suite-*.gz` correctness. `parity-bal-a.txt` and `-b.txt` were cut by a timeout, `-c` and `-d` hold the missing cases
- `place1.txt`, `place2.txt`, `place-fit.txt` simulations. The GPU cost per hit in them is assumed, not measured

f1 to f4 ran with `LLAMA_HOT_MAX_TOKENS` at its default 287, f6 and f7 with 47.

## Sizes
Expert layers 0-19: merged gate and up 364.5 MiB, down 182.25 MiB, both NVFP4 with a scale per expert. Layers 20-23 use Q5_K, Q5_0 and Q4_K. One expert is 4.27 MiB in layers 0-19.
Service placement: 6,606 MiB of model on the GPU, 3,264 + 255 MiB KV, 3,891 MiB compute, 2,376 MiB host compute.

## Repeat after the kernel update
`f7.sh` (both ceilings), `f2.sh` (10K and 63K prompts, both ceilings), `base.txt`'s arms and the Qwen4 pair in `g.sh`.

## Traps
- An explicit placement was counted twice by the fit, which refused to load. Fixed in aee20f962.
- In `tpar`, arms must observe the same tensors. Observing changes the fusions.
- llama-bench doesn't wake the clock helper. Whole-layer arms suffer most.
