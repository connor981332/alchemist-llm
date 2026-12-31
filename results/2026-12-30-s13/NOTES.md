# Session 13: Inkling decode on b13849 and b13850

December 30 local time. Conclusions in [finding 37](../../docs/findings/37-iq-shader-choice.md). A770, kernel 7.3.6-17 (running), Mesa 26.3.1.
linux-omarchy 7.3.10-6 is installed but not booted, 7.3.11-2 is available. The desktop was active, no model service was running, and an idle Ollama had no model loaded.
All arms are native Release Vulkan builds. No deployment, no fork publication, nothing posted upstream.

| Arm | Commit | Base |
|---|---|---|
| installed | e22e09ea4 | b13312 |
| b13728 (working base) | b0544dd6c, `alchemist-b13728-backup` | b13728 |
| cand | a2b88f658, `alchemist-b13849-candidate` | b13849 |
| fixed | d5ebb0ee2, `alchemist-b13849-fixed` | b13849 |
| b13850 | e511f7318, `alchemist` (local) | b13850, released during the session. One upstream commit, 75a8b7209, more TOP_K shapes with radix select (#36316) |

## Files
- `raw/bench-base.txt`, `bench-final.txt`, `bench-b13850.txt`: `bench3.sh MODEL REPS ARM=BINDIR...`, given order, then reversed
- `raw/ab-mmvq.txt` (shader choice only), `ab-fix.txt` (A: shader choice, AB: with the fused MUL), `ab-spirv.txt` (`GGML_VK_SPIRV_OPT=0` on both forks): `ab.sh`
- `raw/qwen-pp.txt`, `qwen-pp2.txt`: Qwen4 pp512, 12 samples per run, `qpp.sh`. The second is b13850
- `raw/pl-*.gz`: 40-token perf logger runs, `raw/profile-medians.txt` their medians in us per token (`avg.py`), columns old1 old2 a1 a2 ab1 ab2 rc opt0 oldopt0 oldcg.
  a: shader choice only. ab: with the fused MUL. rc: runtime-compiled anchor. opt0: spirv-opt off. oldcg: b13728 with all epilogues
- `raw/sum-*.txt`: `vk_profile_summary.py` for the first profiles
- `raw/small-*.txt`: mat-vec kernels with MMVQ forced, disabled and chosen by the first fix. `mk.py` writes the cases (8 experts, so that the CPU doesn't spend minutes quantizing 128)
- `raw/kl-*.txt`: KL from b13728 at ubatch 1, 3 chunks of 512 tokens, for the named build and ubatch. `raw/greedy-*.txt`: b is b13728, f is fixed
- `raw/server.jsonl`: `srv.sh`, IQ4_XS with the service's arguments. Run order: b13728, fixed, installed, fixed, b13728, installed
- `suite-*.gz`: full Vulkan0 suites. `suite.sh` runs three shards together and takes the op list from an earlier log, so compare the total with the unsharded count
- `patches/`: the three fixes, and the cumulative `ggml` and test diff against b13850

## Traps
- `build/` of the fork held `llama-perplexity` and `llama-completion` from December 18 next to newer libraries. They crashed. Build every target you use.
- `test-backend-ops perf` on exported 128-expert IQ ops spends minutes per run quantizing on the CPU.
- Cases added near the end of `add_eval_cases_gemm` can land inside its `#if 0` block.
