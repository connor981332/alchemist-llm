# Agent evaluation plan, written before the first scored run (December 31, 2026)

- **Run only if** the memory, depth and soak checks of this session pass.
- **Question:** does Inkling 2 Mini IQ4_XS solve more coding steps per hour with split experts than with pinned whole layers, with at least 4096 MiB of the card left to the desktop?
- **Harness, tasks, limits:** Session 6 (`../../2026-12-16-real/`), not changed: 19 tasks, 21 steps, hidden tests in a sandbox, `guided` mode, temperature 0, 20 actions,
  4096 tokens per action, 600 s per step. `run.py` replaces the model, the server (binary, environment, arguments) and the effort (`none`).
- **One change found on the unscored example** (`dev-moreit`, not one of the 19): Inkling's template has no generation prompt, so the prompt ended after the user's message and the grammar
  forbade the header that the model writes first. `run.py` appends the template's header of a text answer in both arms. The next request then reuses the whole cache.
- **Validation:** all 19 tasks pass `prepare.py` with the same parents and files as in Session 6 (`prepared.json`). None is excluded. No step is dropped after the first scored run,
  a failed or timed-out step counts with its time.
- **Arms:** `layers` = experts of layers 0-8 and 15-23 on the CPU (ControlB). `split` = the configuration in `../frozen.txt`. Both: 196608 context, q8_0 KV, flash attention,
  batch and ubatch 2048, eight threads, one slot, `-lm none`, the split's binary, a 12,192 MiB hard ceiling. A run over the ceiling is stopped and fails.
- **Order:** layers, split, split, layers. A new server for every run, new workspaces for every task.
- **Primary:** correct steps divided by elapsed hours of all steps, failures included. Per repeat and pooled.
- **Always reported:** solved sets, wins and losses per step, false completions, rejected actions, timeouts, answer tokens, prompt and decode time and ms per token, time on steps that both solve.
- **Limits known before:** greedy repeats of an arm are close to copies, so there are 21 distinct steps and not 42. Success rates that differ by fewer than about 6 steps cannot be told
  apart. ms per token over all steps shows faster inference by itself. A gain in the primary that comes from shorter answers or from giving up earlier is reported as that.
- **Recommendation of a trial** needs: the primary better in both repeats, a gain also on jointly solved steps and in ms per token, all memory and stability checks passed,
  and every step that only `layers` solves read and explained.

## Added after the four scored runs (December 31, 2026), before the diagnostic runs

The primary is better for `split` in both repeats (1.30x, 1.26x), but `layers` alone solves three steps (`expat-version`, `itertools-dedup`, `sqlfluff-case`), in both repeats, and `split` alone none.
Repeats of one placement are near copies and cannot show whether that is the method or chance. Diagnostics, never pooled with the scored runs:

- `margins.py`: at the first token where the two arms differ in each step, the probabilities of the two choices in each arm. Near ties in both arms speak for rounding.
- One run of all 21 steps for a neighbour of each arm, same harness: `layers-b` = experts of layer 9 also on the CPU, `split-b` = 20 of 761 resident experts fewer (`place-count-trim.txt`).
  If `layers-b` also changes outcomes against `layers`, a change of about three steps is within what a change of placement does. If both `split` runs miss the three steps and both `layers` runs solve them,
  the loss stays unexplained and no trial is recommended.
