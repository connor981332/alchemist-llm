# Moonshot Session 12 prompt

Work on Project Moonshot in alchemist-llm. Follow AGENTS.md, read docs/roadmap.md first, then docs/methodology.md,
[finding 34](findings/34-split-experts.md) and the [Session 11 archive](../results/2026-12-25-s11/NOTES.md), which lists every switch, script
and server configuration used below. Complete the required upstream and system checks before experimental work. b13728 was out when this was
written; its one Vulkan change since b13719 is #35618 (GATED_DELTA_NET). Work autonomously through the session.

**Question for this session** — Can the split-expert prototype become something the maintainer could safely run every day? It is faster
(decode 25.8 → 19.5 ms/token with MTP3 at 262K, coding-turn replay 1.19×), but it loses on long prompts, needs hand-set memory, and has only
run one request at a time with greedy sampling. Fix the known loss, make the memory safe, try to break it, and only then measure an agent.

**Start.** Branch from the published `moonshot-s11` (`bc1a55382`), rebased onto the refreshed `alchemist`. Rerun the Vulkan suite,
`tpar.cpp` parity and `kl.cpp` first. Measure both arms again in this session: the Session 10 control ("layers") and the split with
`LLAMA_HOT_MIB=1150 LLAMA_HOT_BALANCE=4096`, both at 262144 context with q8_0 KV and MTP3. Don't compare with Session 11's numbers.

1. **The long-prompt loss (+5% at 52,036 tokens).** Admission allows 4096-token ubatches up to 24,576 cells for the split graph and 73,728 for the
   control. That is the suspected cause, not a proven one. Test it first: give both arms the same limits with a debug override, and log the ubatch sizes
   actually used. If it is the cause, find out why `admit_probe` and the allocator disagree on the size (1255 against at most 1015 MiB in one
   case). Reserving every step was tried and did not raise the limit (patch in the archive). If it is not the cause, profile the 4096-token
   ubatches of both arms. *Done when* the split is no slower than the control at 8K, 52K and one prompt above 128K, in both orders, or the reason
   it can't be is measured.
2. **Memory.** Make `--fit` count the resident experts and the ~930 MiB scratch, and choose the expert budget itself. Then sweep the budget at 262K:
   hits are 25-30% with 1150 MiB, against about 90% with 10,200 MiB at 32K. Keep the headroom that finding 29's device losses showed is needed, and prove the
   chosen budget with a prompt that fills the context. Too large a budget must fail at load with a clear message, never during a request.
3. **Try to break it.** Several slots with different prompts at once, context shift, requests cancelled during prompt and decode, sampling
   with a temperature, checkpoint restore, a stalled or slow host thread, and a soak of at least an hour with mixed sizes. Watch for
   wrong output, hangs, growing memory and machine checks. Known hazards: a value equal to the marker pattern hangs 2 s and aborts, and an event can be
   seen before its data. Matching greedy tokens do not prove correctness: use KL and parity. Add `test-backend-ops` cases for the two new operations if
   the harness allows it. Unsupported cases must fall back to normal execution or refuse to start.
4. **Agent evaluation, only if 1-3 hold.** Real multi-step repository tasks with hidden tests, both arms in both orders. Reuse the held-out tasks and
   harness of [Session 6](../results/2026-12-16-real/NOTES.md). Fix the task list, limits and measures before the first run. Report correct
   steps per hour, success per arm, tokens and failures. Outputs differ between arms through rounding, so separate speed per token from luck in
   answer length, and say if there are too few tasks to tell success rates apart.
5. **If time remains:** check that a profile from other work than coding doesn't ruin placement, then try the split on Inkling, whose layers 6-17 run
   three times.

Do them in order. Stop at item 3 if it finds a defect that can't be fixed, and report that as the result. One variable at a time,
correctness before speed, negative results kept.

Finish the roadmap checklist, archive reproducible evidence and patches (author email replaced), restore services and complete the repository PR
workflow. End with a clear recommendation: deploy, don't, or what is missing. The maintainer decides on deployment. Publishing any further fork
branch or rebase also needs their OK. Nothing goes upstream.
