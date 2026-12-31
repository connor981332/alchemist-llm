# Moonshot Session 13 prompt

Work autonomously on Project Moonshot in alchemist-llm. Follow AGENTS.md. Read docs/roadmap.md first,
then docs/methodology.md, findings 32, 35 and [36](findings/36-refresh.md), and the
[release notes and raw results](../results/2026-12-30-refresh/NOTES.md).

**Restore Inkling decode on current upstream while retaining the prompt improvement and protecting Qwen4.**
The b13849 port (a2b88f658) passed 29,397 Vulkan tests but Inkling 2 Mini IQ3_XXS tg128 fell to
34.10 and 34.11 tok/s. The installed b13312 fork ran around 37.5. Session 12's b13728 result of
41.5 is historical. Measure b13728 again before attributing any loss to the rebase.

1. **Reproduce first.** Fetch upstream tags, check the system packages and record the running kernel.
   Preserve b0544dd6c (alchemist-b13728-backup) and the local b13849 candidate (alchemist-b13849-candidate). Use separate builds
   with matching Release Vulkan flags. If a newer release exists, validate it per AGENTS.md and keep
   b13849 for diagnosis. Stop competing model services. Run the full Vulkan0 suite before speed tests.
   Reuse [bench.sh](../results/2026-12-25-refresh/bench.sh) with explicit paths for each arm.
   Measure installed, b13728 and the candidate in both orders, pp512 and tg128, three repetitions,
   IQ3_XXS and Qwen4 Q4_K_XL with 20 CPU MoE layers. If drift or a newer release removes the gap,
   demonstrate that and avoid speculative fixes.
2. **Locate the lost time.** Compare one-token graphs and GPU time by kernel on identical inputs
   using GGML_VK_DUMP_GRAPH, GGML_VK_PERF_LOGGER and scripts/vk_profile_summary.py.
   Compare dispatch counts and time per token. Check the Inkling matchers from finding 32.
   Test upstream #35040 first if the graph shows missing matmul fusions. The port dropped e6ed82d
   (folded NVFP4 scale plus router multiply) when upstream removed the hand-fusion path. The fork
   also disables generated epilogues by default on DG2. Compare default with GGML_VK_ALCHEMIST_CODEGEN=1
   and verify which fusions actually fire. Treat these as hypotheses. Check #35529 and #34121 if
   shader selection changed. Isolate one variable at a time. Bisect if the profiles are inconclusive.
3. **Fix the measured cause.** Prefer a narrow change on the local fork. Add a regression test for
   the affected path, including folded scales if relevant. Check logits or KL and greedy output
   against the working reference. Rerun the full test-backend-ops -b Vulkan0 before timing the fix.
   Time with logging disabled. Repeat both orders and report spread, ms/token recovered and pp512
   for both models. Confirm the result on IQ4_XS at the service's 14 CPU expert layers with
   scripts/bench_server.py on representative coding turns, reasoning effort none.
4. **Decide whether to advance.** Accept the refresh only with passing correctness checks and no
   repeatable decode loss against the working fork or install. Quantify any prompt tradeoff. Otherwise
   retain the working base, save the candidate and give the smallest reproducer and remaining gap.
   Keep the IQ4_XS split-expert experiment for the next session. Its question is whether individual
   expert placement beats whole layers at equal peak VRAM and full context.

Do not deploy, publish fork branches or post upstream. Preserve moonshot-s12. Restore stopped services,
complete the roadmap checklist and alchemist-llm PR workflow, and archive sanitized patches and raw evidence.
