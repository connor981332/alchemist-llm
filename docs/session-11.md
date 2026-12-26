# Moonshot Session 11 prompt

Work on Project Moonshot in alchemist-llm. Follow AGENTS.md, read docs/roadmap.md first, then docs/methodology.md,
findings 29–33 and the Session 10 archive. Complete the required upstream and system checks before experimental work.
Keep the production install and the fork's long-lived branch separate from the experiment.

**Question for this session** — Can the A770 run resident Qwen4 experts while the CPU computes misses quickly enough
to reduce end-to-end decode latency? Decode took 56% of the Session 10 coding replay. Start with one real MoE layer.

1. Create a separate research branch or worktree from the validated fork. Check which changes are present.
   Port only missing Session 10 changes from the four commits in
   `alchemist-b13681-backup..moonshot-s10` (tip `365dffd91`). The archived patch series also includes the base fork.
   Verify the planner and admission switches actually take effect. Establish a same-session control with Qwen4-35B-A3B
   Q4_K_XL, 262144 context, q8_0 K/V, MTP3, effort off, fit target 5376 MiB, `-lm none -b 8192 -ub 1024`,
   `GGML_OP_OFFLOAD_MIN_BATCH=288 GGML_MOONSHOT_PLAN=4 LLAMA_ADMIT=2 LLAMA_UBATCH_MAX=4096`.
2. Use held-out routes and a realistic VRAM budget including KV, scratch and MTP. In
   [the trace](../results/2026-12-23-s10/raw/route.txt), half capacity gave 85.8% hits for static per-layer placement
   and 94.9% for global LRU. Only 69.8% of LRU lookups avoided all misses. Start static. Charge any dynamic policy
   for uploads, evictions and synchronization. Report actual bytes resident and transferred.
3. Keep routing and resident lookup inside the Vulkan graph. Launch CPU work for misses asynchronously and combine
   weighted contributions once, preserving routing, scales and order. Avoid a blocking host lookup on every layer.
   Test all-hit, all-miss and mixed routes, serial and MTP batches. Check numerical parity against unsplit execution
   and run the full Vulkan0 suite before timing.
4. Compare identical placements with overlap disabled and enabled. Trace CPU and GPU start/end times, waits, copies,
   merge cost and total layer latency. Include routing overhead. If overlap does not pay for itself, record why and stop
   scaling it. If it does, expand incrementally and verify output quality, VRAM and long-context stability.
5. Validate with llama-bench and scripts/bench_server.py in both orders. Report serial and MTP separately, draft
   acceptance and variance. Replay equal coding-turn shapes. Collect reusable, non-sensitive prompts and measure
   correct steps per hour before claiming an agent improvement. If time remains, profile uploads for 100–1023 token
   prompts and investigate the ~930 MiB scratch allocation at 262K before lowering the fit target.

Finish the roadmap checklist, archive reproducible evidence and patches, restore services and complete the repository
PR workflow. Report negative results and remaining decisions. Keep deployment, fork publication and upstream submission
subject to their separate authorizations.
