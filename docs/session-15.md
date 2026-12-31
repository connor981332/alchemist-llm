# Moonshot Session 15 prompt

**Does Inkling 2 Mini IQ4_XS with split experts solve more coding steps per hour than pinned whole
layers while preserving the desktop reserve?** Make a measured recommendation about a future service trial.

Work autonomously in alchemist-llm. Follow AGENTS.md and read docs/roadmap.md first, then
docs/methodology.md, findings 35, 39 and 40, [Session 14's archive](../results/2026-12-31-s14/NOTES.md)
and [Session 12's evaluation plan](../results/2026-12-26-s12/agent/PLAN.md). Session 14 won all
48 fixed-length timing pairs. It forced 128 tokens and used a fixed reply for cached follow-ups.
Let the agent finish naturally here. Its answers, edits, test results and subsequent context can differ.

**Remote operation.** The maintainer cannot unlock the encrypted disk remotely. Continue on the running
kernel. Defer system updates, reboot, suspend, GPU resets, intentional stalls and device-loss tests until
the maintainer is home. Keep the desktop and remote access running. Record sysinfo, check packages and
upstream tags, stop competing model services for measurements and restore their original state on exit.
Use isolated loopback servers. No deployment, fork publication or upstream posting.

## 1. Reproduce the working split

Preserve local moonshot-s14 (aee20f962) and moonshot-s12. Create moonshot-s15 from moonshot-s14 in a
separate worktree. Replay only commits after efdb27839 onto the current validated alchemist base.
Check upstream MoE cache changes (#34984) for interaction. Keep the upstream cache out of the comparison.
Rebuild every executable used. Run the full test-backend-ops -b Vulkan0, Session 14 expert parity
and KL checks, and a short Qwen4 MTP3 split regression check. Repeat correctness checks after changes.

Use Session 14's ink.py, mkinputs.py and only the f7b comparison in runs/f7.sh as templates in scratch.
Set the watchdog to 12,192 MiB before running. Do not run f7.sh unchanged, as it starts at the higher ceiling.
ControlB pins experts of layers 0–8 and 15–23 on CPU. The split uses place-count-3280.txt, balanced
batches and LLAMA_HOT_MAX_TOKENS=47. Both use -lm none, 196608 context, q8_0 KV, flash attention,
2048 batch and ubatch, eight threads, one slot and effort none. Use the same binary with the split
off/on after verifying the disabled path against the clean fork. Check the clock helper on both servers.
Use server timings for decisions. Record actual peak VRAM, resident system memory and available RAM.

## 2. Make the memory choice safe and repeatable

Inspect common/common.cpp and src/llama-hot.cpp. Test the existing automatic path before changing it.
Session 14's env.sh zeroed the reserve and scratch estimates for manual placements. Remove those
overrides and replace its loose watchdog ceiling. Keep at least 4096 MiB for the desktop on this
16,288 MiB card. Count KV, graph, scratch, uploads and shared expert weights once per allocation.
Use separate calibration prompts to regenerate counts with trace.py as needed. Archive the profile,
generator and exact commands. Keep evaluation prompts, agent tasks and hidden tests out of calibration.

Log predicted versus observed peaks at load, prefill and decode. Check explicit placements too.
An oversized budget must fail clearly before allocation. Increase depth gradually through 10K and
63K to a prompt plus generation near 196608, watching headroom and verifying useful output. Keep
the server below 12,192 MiB. If a safe automatic budget cannot be established, fix or bound the
shortfall and stop before the soak or agent run. Leave the higher 14,144 MiB experiment for later.

## 3. Freeze one configuration before evaluation

Compare 47, 127 and 287 for LLAMA_HOT_MAX_TOKENS at fixed placement on calibration inputs. Include
actual uncached batch sizes around 47/48, 127/128 and 287/288 and short cached follow-ups. Pick by
turn time, then run both orders on held-out coding turns and 10K and 63K cold and cached cases.
Compare against pinned ControlB at a common VRAM ceiling. Report any peak mismatch and trim the
split for a matched comparison if automatic placement spends more memory. Separate automatic-budget
results from matched results. Record TTFT, prompt rate, decode ms/token, wall time and answer length.

Run at least an hour of mixed load with varied prompt lengths, sampling, repeated requests,
cancellations during prefill and decode, and cache reuse. Check recovery with known requests and
monitor errors, memory growth and kernel logs. Test multiple slots separately only if they fit safely.
Fix failures and rerun affected checks before proceeding.

## 4. Measure useful work

Write PLAN.md before the first scored run. Adapt Session 6's sandboxed harness and Session 12's
agent/run.py in this session's archive. Replace the Qwen4 model, MTP, context and effort settings.
Check the actual rendered Inkling template, reasoning effort none, JSON grammar, stop conditions,
cache reuse and hidden-test isolation on a disposable unscored example. Preserve guided mode, all
19 tasks and 21 steps, greedy sampling, 20 actions, 4096 tokens per action and 600 seconds per step.
Validate tasks before scoring. Record exclusions symmetrically and never drop a failed scored step.

Run pinned layers, split, split, pinned layers. Reset workspaces and server state consistently.
Use the frozen profile, limits and matched ceiling. **Primary metric: total correct steps divided by
total elapsed hours including failures.** Report each repeat and pooled results, solved sets, paired
wins and losses, false completions, invalid actions, timeouts, answer lengths, prompt and decode time,
and time on jointly solved steps. Audit differing outcomes. Two greedy repeats are not 42 independent
tasks. Distinguish faster inference from shorter answers or abandoned work. If quality or throughput
is ambiguous, report that uncertainty and identify the next discriminating test.

Recommend a trial only if useful throughput improves repeatably, the memory and stability checks pass
and no material quality regression remains unexplained. Leave the decision to the maintainer.
Finish the roadmap checklist, preserve sanitized patches, logs and reproducible inputs, complete the
alchemist-llm PR workflow and list baselines to repeat after the eventual kernel update.
