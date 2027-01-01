# Moonshot Session 16 prompt

**Does Inkling's automatic split solve fewer fresh coding tasks than pinned whole layers?**
Decide whether to recommend a limited service trial of the exact default configuration, keep it
experimental, or investigate a reproducible quality loss. Leave deployment to the maintainer.

Work autonomously in alchemist-llm. Follow AGENTS.md. Read docs/roadmap.md first, then
docs/methodology.md, findings 39–42, [Session 15's notes](../results/2026-12-31-s15/NOTES.md),
[frozen settings](../results/2026-12-31-s15/frozen.txt) and [agent plan](../results/2026-12-31-s15/agent/PLAN.md).
Session 15's default split was faster but solved 12 versus 15 of 21 steps. Neighbour placements
reversed the direction. Repeating a greedy run at the same placement added little information.

**Remote operation.** Stay on the running kernel until the maintainer confirms they are home.
Defer system updates, reboot, suspend, GPU resets and deliberate hangs or device loss.
Protect desktop and remote access. Use one isolated loopback server at a time, record sysinfo and
package status, stop competing model workloads for measurements and restore them on exit.
No service changes, fork publication or upstream submission.

## 1. Establish a valid comparison

Preserve moonshot-s15 (1a6ba3197 on 7a5ab575f). After the required release checks, replay only
that research series onto the validated alchemist base in a separate moonshot-s16 worktree.
Inspect upstream #31156, graph arenas and shared compute buffers. Recheck automatic sizing,
scratch, explicit placement rejection and graph reuse. Build all binaries used. Run the full
Vulkan0 suite, expert parity and KL checks and verify split-off against the clean fork before
timing. Check Qwen4 MTP3 briefly. Resolve unexplained failures before scoring.

Use the same binary for both Inkling IQ4_XS arms. Reuse Session 15's frozen profile and threshold
47, 196608 context, q8_0 KV, flash attention, batch and ubatch 2048, eight threads, one slot,
-lm none, greedy and effort none. Keep the clock helper active. Sample server memory from launch
through exit at least as often as Session 15's 50 ms monitor, including agent runs. Guard the
12,192 MiB ceiling and preserve the desktop reserve. Repeat the depth ladder through near-full
context safely before a long run. Record predicted and observed peaks, actual resident experts,
placement identity and available RAM. Do not force the old expert count if the allocator changed.
Recheck fixed-length server turns in both orders. Keep old tasks out of the new score.

## 2. Build and freeze a new evaluation before seeing outcomes

- Aim for 36 or more fresh, independently scored, single-step coding tasks across several repositories,
  languages and task types. Prefer real, reproducible bug fixes and small features with local tests.
  Use original fixtures to fill gaps and report them separately. Exclude prior agent tasks, near
  duplicates and profile inputs. Use only material that can be run locally and shared appropriately.
- Give each task a clean starting state, a precise request, useful visible tests and independent hidden
  checks. Validate that the unmodified code fails the intended check and a known fix passes both suites.
  Ensure hidden checks do not require the reference implementation's exact wording or structure.
  Record exclusions before scoring. Keep answers, hidden tests and repository history out of model view.
- Adapt Session 15's agent/run.py and Session 6's sandbox. Preserve the Inkling message header, JSON
  grammar, guided tests after edits, 20 actions, 4096 tokens per action and 600 seconds per task.
  Smoke-test both arms on an excluded example. Verify that visible success stops the harness and
  hidden checks run on an independent copy. Do not change the stopping rule for this comparison.
- Commit a sanitized PLAN.md and frozen task manifest before the first scored run. Include all arm
  definitions, task order, exclusions, metrics, error handling and a provisional threshold for a
  practically important loss. Justify that threshold and show sensitivity at 5 and 10 percentage
  points. If fewer tasks validate, state the reduced precision and prioritize new pairs over repeats.

## 3. Separate the default decision from placement sensitivity

Primary pair, on every task: Session 15's pinned ControlB (CPU expert layers 0–8 and 15–23)
and the automatic split. Secondary pair, on the same tasks: one additional CPU layer (9) and
the split trimmed by 20 resident experts using the frozen ranking. Verify actual changes. If
resources allow, predeclare a third pair before scoring. Never select the best placement after scoring.

Use balanced blocks with alternating arm order, identical task prompts, clean workspaces and
fresh server state per block. Keep task and placement identifiers in every record. Count timeouts,
invalid actions and exhausted budgets as observed. Log infrastructure failures separately and use
the predeclared paired retry rule. Never drop a difficult task after seeing outcomes.

## 4. Evaluate and decide

- **Primary outcome** is the paired difference in hidden-test pass rate, default split minus default
  layers. Report both-pass, both-fail and each arm's exclusive wins. Give an uncertainty interval
  appropriate to paired binary data, describe assumptions and check sensitivity to individual
  repositories. A wide interval crossing zero cannot establish equal quality.
- Report neighbour results separately. Compare within-method flips with between-method flips.
  Treat tasks as the units of evidence. Do not count placements or repeats as independent tasks.
  Audit discordant traces and identify recurring failures. If a systematic loss appears, isolate it
  with targeted replays outside the score. Reserve any tuned fix for fresh validation.
- Report visible passes that fail hidden checks both per task and per visible pass. The harness
  automatically ends those runs. Also report action exhaustion, rejected actions, truncation,
  tokens, time on jointly solved tasks, decode and prompt times and correct tasks per hour including
  failures. Separate gains from shorter unsuccessful runs from gains on equivalent work.
- State whether the default is worth a reversible trial and what the evidence still allows. If
  quality remains inconclusive, quantify the remaining risk and the most informative follow-up.
  Do not spend this session on a larger VRAM budget, multiple slots or unrelated tuning.

Finish the roadmap checklist and alchemist-llm PR workflow. Archive reproducible generators,
validation commands, sanitized task-level results, scoring code, environment and fork patches.
Review decompressed archives and parsed JSON for privacy. Preserve raw evidence without publishing
private material, model weights or third-party repository contents. List post-update baselines.
