# Agent evaluation plan, written before the first agent run (December 27, 2026)

- **Run only if** the long-prompt, memory and stability items of the session hold, including the soak.
- **Harness, tasks, limits:** Session 6 (`../../2026-12-16-real/`: `bench.py`, `tasks.py`, `synth.py`, `prepare.py`, `eval-list`), not changed. 19 tasks, 21 steps, hidden tests
  in a sandbox. Temperature 0, effort off, 20 actions, 4096 tokens per action, 600 s per step. `run.py` replaces only the server's binary, environment and arguments.
- **Agent:** `guided` only (tests run after every edit), the one with the most correct steps in Session 6.
- **Arms:** `layers` (whole layers on the GPU, `--fit-target 5376`) and `split` (`LLAMA_HOT_MIB=auto`). Same binary, 262K context, MTP3, ubatch up to 4096.
- **Order:** layers, split, split, layers. Two repeats per arm, 42 steps each. The seed differs by repeat but the temperature is 0, so repeats are not independent
  samples of success.
- **Primary:** correct steps per hour of wall time, failures included, both repeats together.
- **Always reported:** correct steps per arm, false completions, tokens, wall time; time ratio on steps that both solve; decode ms per token and prompt ms per token
  over all steps, which do not depend on answer length.
- **Limits known before:** 21 distinct steps cannot tell success rates apart unless they differ by about 6 steps or more. A difference in correct steps below that is not a
  claim. No task is removed after the first run. A task that does not validate in `prepare.py` is removed for both arms before it.
