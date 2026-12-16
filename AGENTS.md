# Agent instructions for alchemist-llm

This repo documents and improves LLM inference on Intel Arc Alchemist GPUs. It is public
(github.com/connor981332/alchemist-llm):
never commit hostnames, usernames, home paths (use `$HOME` or `/home/YOU`), IP addresses, API keys,
or model weights.

- **Before every commit**, check the staged changes for those items, e.g.
  `git diff --cached | grep -nE '/home/[a-z]|[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}|[0-9a-f]{32,}|BEGIN .*PRIVATE KEY'`
  and review every hit (version numbers and hashes in llama.cpp output can be fine; addresses and keys are not).
- **These are fine to include:** the maintainer's name in `LICENSE` and the GitHub username/repo URL
  (`connor981332/alchemist-llm`). Don't strip them.

## Where the work leads
Read `docs/roadmap.md` first: the goal, the current phase, and its **Now** section (what the next
session should do). End every session as its "Ending a session" list says, including rewriting **Now**.

## Finish the Git workflow automatically
For this repository, commit, push, open a PR and merge completed work without asking
for permission or requesting human review. Follow explicit session overrides.

1. Use a feature branch based on current master. Preserve unrelated work. Never push directly to master.
2. Run the relevant tests, inspect the staged diff and perform the privacy check above, including
   decompressed archives. Commit only the intended files and push the feature branch to origin.
3. Open a PR against master with findings, validation and limitations. Check the diff and required
   checks. Fix failures and respect branch protections. Do not bypass required approvals.
4. Merge with `gh pr merge NUMBER --merge --delete-branch` or equivalent. Verify the PR merged,
   the feature branch is gone from origin and local master is up to date. If blocked, report
   the PR link and specific blocker. Include the merged PR link in the session handoff.

This workflow applies to alchemist-llm. Keep the llama.cpp fork's long-lived alchemist branch,
backup branches, deployment decisions and upstream submission rules separate.

## Ground rules
- **Stay current with upstream** (maintainer's decision, 2026-12-15). At the start of every session, check for a
  newer llama.cpp release (`git fetch upstream --tags` in the fork) and rebase the fork's `alchemist` branch onto it
  without asking: keep a backup branch (`alchemist-bNNNNN-backup`), rebuild, run the full `test-backend-ops -b Vulkan0`,
  and check Inkling/Qwen4 tg against the previous install before other work. List the upstream ggml-vulkan commits that
  touch our areas in the session notes. For system components (Mesa/ANV, the Vulkan loader and headers, shaderc, the
  kernel): when a newer version is available, tell the maintainer and ask them to update (it needs root), then
  re-measure the baseline after the update. Only hold back if a rebase or update breaks tests or loses speed; record why.
- **Measure, don't guess.** Every performance claim needs numbers from `llama-bench` and/or
  `scripts/bench_server.py`, with a same-session baseline, following `docs/methodology.md`.
  Say "not measured" when it isn't.
- Record the environment with `scripts/sysinfo.sh` alongside results.
- Raw output goes in `results/<session>/`; conclusions go in `docs/findings/NN-*.md` (update the index).
- Kernel/backend changes: correctness first (`test-backend-ops -b Vulkan0`), then speed.
- One variable at a time. Stop other GPU users (other `llama-*` services) before benchmarking and
  restart them afterwards.
- Keep scripts dependency-free (bash, Python stdlib).

## Useful facts
- Vulkan backend is the target (finding 05). Profiling: `GGML_VK_PERF_LOGGER=1` + `scripts/vk_profile_summary.py`.
- Inkling 2 Mini: layers 6-17 loop 3x; reasoning effort `none` (not `off`).
- Qwen4: reasoning effort `off`; MTP via `--spec-type draft-mtp --spec-draft-n-max 3`.
