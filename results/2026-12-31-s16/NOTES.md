# Session 16: Inkling split against pinned layers on 51 fresh tasks

December 31, 2026 to January 1, 2027. Conclusions in [finding 43](../../docs/findings/43-inkling-split-fresh-tasks.md). A770, kernel 7.3.6-17 (running), Mesa 26.3.1, `sysinfo.txt`.
linux-omarchy 7.3.11-2 is available and deferred. No llama service was active and nothing of the maintainer's was stopped. `llama-gpu-awake` was active, Ollama idle without a model. No deployment, fork publication or upstream post.
No machine checks. **Two GPU hangs of the split server** (i915 fence timeouts, `raw/kernel-fences.txt`, which also holds older ones of this boot). The desktop kept running.

| Binary | Commit |
|---|---|
| clean | 813894daa, `alchemist` on b13880, no rebase needed |
| ink | 5b08dca69, `moonshot-s16` (local): Session 15's 17 commits plus one fix. `patches/`, mail addresses replaced |

`moonshot-s15` (1a6ba3197) is unchanged. Upstream #31156 keeps compute buffers at full size (graph arenas): `LLAMA_GRAPH_ARENAS_DISABLE=1` in every Inkling arm unless the name says arenas.

## Reproduce
Set `SCRATCH`, put the binaries in `$SCRATCH/bin-clean` and `bin-ink`, inputs from `../2026-12-31-s15/mkinputs.py LLAMA_CPP_REPO $SCRATCH/in`. `env.sh` and `arms.sh` have the arms, `runs/` the exact runs, `runs/gpu.sh` the order.
1. `agent/prepare.py $SCRATCH/w` fetches the repositories at fixed commits and validates every task in the sandbox (`agent/prepared.json`)
2. `agent/mkplan.py $SCRATCH/w > plan.json`, `agent/selftest.py`, `runs/agent.sh smoke`, `placed`, `score a,b`, `retry`
3. `agent/analyze.py raw/tasks.jsonl agent/plan.json` (unpack first) gives `raw/analysis.txt`

`autoplace.py` rebuilds the automatic set and its neighbours (`agent/auto-*.txt`) from Session 15's counts and Session 14's sizes. `candidates.py` listed commits to choose from.

## Raw files
- `tasks.jsonl.gz`: every scored run, 204 and the four of the paired retry. Diffs, model text and test output are left out because they hold code of other projects. Actions are kept as kind, numbers and hash
- `agent-servers.jsonl.gz` memory of every server from launch to exit, `agent-infra.jsonl` the two failures, `crash-b3.txt`, `crash-b6.txt`
- `mem-depth.*`, `mem-depth-layers.*` to 194K, `mem-arenas.*`, `over-ceiling-arenas.txt`, `refuse.txt`, `placed.txt` identity of the placements
- `disabled.*` split off against clean, `heldout.*`, `qwen.*`, `arenas.*` the crash fixed by 5b08dca69, `parity-*`, `kl-*`, `suite-*.sum`

## Departures
- Pair c did not run: a and b took 5.0 hours, the plan allowed 4.5.
- The analysis ran unchanged. The count with hangs as failures of the split was added afterwards.
- My check of the kernel log during the run searched for "GPU HANG" and machine checks and missed the fence message.
- The hang was not reproduced, because provoking hangs waits until the maintainer is home.

## Repeat after the kernel update
Session 15's list, with this session's scripts: `runs/heldout.sh`, `runs/disabled.sh`, `runs/qwen.sh`, both depth ladders in `runs/gpu.sh`, Session 15's `runs/soak.sh`, `../2026-12-25-refresh/bench.sh`. Then the hang under agent load, suspend, device loss and long stalls.

## Traps
- i915 reports a stuck graph as `Fence expiration time out`, not as a hang or reset. Search for that.
- After such a timeout the server may go on and answer. Do not trust results from that server.
- Looped layers: visit v of a layer is v up to 23, then 6 + (v-24) mod 12. Session 15's `trim.py` had it wrong.
- A test file of the example can hide that the hidden check is too weak. `prepare.py` also runs the hidden part without the example.
