# Session 12: can the split experts be used every day?

December 26-27, 2026. Conclusions in [finding 35](../../docs/findings/35-split-daily-use.md). Production (b13312) was not changed.

- Upstream b13728. The fork's `alchemist` was rebased from b13719 (`b0544dd6c`, backup `alchemist-b13719-backup`, **local, not published**). The only ggml-vulkan
  change since b13719 is #35618 (GATED_DELTA_NET). No newer Mesa, loader, shaderc or kernel package was listed.
- Research branch `moonshot-s12` = `6939cff89` on `b0544dd6c`, **local, not published**. `patches/moonshot-s12-on-b0544dd6c.patch.gz` has all its commits (`git am`): Session 11's,
  rebased, and five new ones.

Build: `cmake -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DLLAMA_BUILD_MTMD=OFF -DLLAMA_BUILD_UI=OFF`.

`arms.py` has both server configurations. Split: `-lm none -ngl 99 --fit off -ncmoe 40 -c 262144 -b 8192 -ub 1024 -ctk q8_0 -ctv q8_0 --spec-type draft-mtp
--spec-draft-n-max 3`, `GGML_OP_OFFLOAD_MIN_BATCH=288 LLAMA_UBATCH_MAX=4096 LLAMA_ADMIT=2 LLAMA_HOT=../2026-12-25-s11/train.counts LLAMA_HOT_MIB=auto
LLAMA_HOT_BALANCE=4096`. Control ("layers"): the same with `--fit on --fit-target 5376 GGML_MOONSHOT_PLAN=4` in place of the split's options.

New switches (Session 11's are in its notes):

| Switch | |
|---|---|
| `LLAMA_HOT_MIB=auto` or unset | the largest budget that leaves the reserve. A number that does not fit, is negative or is not a number fails the load |
| `LLAMA_HOT_RESERVE_MIB` | VRAM to leave free, 4096 (finding 29) |
| `LLAMA_HOT_SCRATCH_MIB` | the backend's scratch, 200 per context and 128 for the uploads: 528 with MTP |
| `LLAMA_HOT_ROWS_MIB` | staging for the uploaded experts, 256 |
| `GGML_VK_TOPK_SCRATCH_MIB` | the largest scratch of `TOP_K`, 128. More rows run in batches |
| `LLAMA_HOT_STALL=N:MS` | test only: the host sleeps MS before every Nth call |

| Files | |
|---|---|
| `suite.sh`, `suite-base.gz`, `suite-final.gz` | the Vulkan suite in parallel parts; the rebased branch before the changes, and the final commit |
| `raw/hot-call-tests.txt` | the new cases of the two split operations |
| `raw/parity-*`, `kl.sh`, `raw/kl-*` | Session 11's `tpar.cpp` and `kl.cpp`, before and after |
| `stale.cpp` | a small batch after a balanced one, for old marks |
| `cold.py`, `raw/cause.*`, `raw/long.*` | long prompts: the test of the cause, and the finish line |
| `load.py`, `full.py`, `raw/full-*`, `raw/refuse.txt` | loads, a full context (`full-1` is over the limit), refused budgets |
| `raw/topk.*` | the bounded scratch against the unbounded |
| `raw/sweep.*`, `raw/equal.*` | decode by budget, and against a control with equal memory (Session 11's `coding.py`) |
| `stress.py` | `raw/stress-*`, `slots`, `busy`, `stall`, `soak` |
| `shift.py`, `raw/shift.txt`, `raw/config*.txt` | context shift; bad configurations before and after the checks |
| `probe.py`, `first.py`, `raw/probe*`, `raw/first.*` | the one different answer of the soak |
| `maps.py`, `mapnames.py`, `raw/rss-*` | where resident memory goes |
| `agent/` | plan (written before the first run), the wrapper around Session 6's harness and its tables. `raw/agent*` |
| `profile/`, `raw/profile*` | a second profile from other work, both combined (`mixed.counts`), and the control |
| `inkling-bound.sh`, `raw/inkling-bound.txt` | Inkling decode by number of CPU layers |
| `raw/refresh-tg.txt` | rebased `alchemist` against the installed build |

The corpus and the recorded agent prompts are third-party source code and are not committed. `analyze.py` reads the unpacked `raw/agent.jsonl`; mail addresses in its traces are replaced. The helper was running. Both model services were inactive before and after.
