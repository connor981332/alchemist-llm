# Evaluation plan, committed before the first scored run (December 31, 2026)

**Question:** does Inkling 2 Mini IQ4_XS with the automatic split solve fewer fresh, single-step coding tasks than with pinned whole layers?

## Tasks
`plan.json` is the frozen manifest (order, hashes of every request, example and hidden check), `tasks.py` the definitions. 51 tasks from 50 repositories (janet has two): 16 Python, 10 C++, 8 C, 7 Rust, 6 TypeScript, 4 JavaScript.
- Every task is the parent of a real fix made after July 20, 2026, without history. Nothing is from Sessions 5, 6, 12 or 15, and none of those repositories is used again. None is in the routing profile, which was made from Session 15's calibration prompts (`mkinputs.py`, llama.cpp sources and own questions).
- The request is our own wording. The model sees one **visible example** of ours, which fails before the fix, and where it is quick an existing suite of the project.
- **Hidden checks** run on a copy after the run: the upstream tests of the fix (34 tasks) or our own programs (17 tasks), where upstream compares exact messages or needs packages that are missing here. They test behaviour that the request states.
- `prepare.py` validated each: the example and the hidden check fail on the unmodified code, the hidden part also fails there without our example, and everything passes with the upstream fix. All 51 valid (`prepared.json`). No original fixtures were needed.
- `selftest.py`, without a model: an edit that satisfies only the example ends the run, hidden files are never in the workspace, and the hidden check fails on its own copy.
- **Left out before any scored run:** `toolz` d2eba03 is the smoke example. 847 commits of 97 repositories were listed by a script, and I read the diffs of about 90. Read and valid in principle, but a second task of a repository that has one already:
  boltons 73838fc and 59bd0fb, humanize 984526c, tomlkit cb65540, sqlparse a194d31, lark 1fb07b5, pyparsing efe8bc1, yargs-parser b82ba0f, postcss f8678e1, es-toolkit e35be86, minijinja 7ae5fe4 and 19f6227, cmark 067e1fd, jansson 3bb025b and 885c938, md4c 60e8065, cxxopts 6206f71, date aceef9e.
  For the balance of languages: wcmatch 1220222, attrs 8f7e2a4, packaging 452aeb7, pluggy 742393e. Hard to build or test alone: ada 5700cab, unordered_dense 7559e09. Listed but not read to the end: clap, jiff, indexmap, regex, lz4, jq, picomatch, minimatch, dayjs, express, yaml.
- **The choice was mine**, by hand, for small fixes with a clear behaviour and quick tests. Nothing was run with a model before. The set does not stand for large changes, and the result holds for tasks like these.

## Arms
One binary (`moonshot-s16`, 5b08dca69), 196608 context, q8_0 KV, flash attention, batch and ubatch 2048, eight threads, one slot, `-lm none`, greedy, effort `none`, threshold 47, clock helper active.

| Pair | Arm | Placement |
|---|---|---|
| a, primary | `layers` | experts of layers 0-8 and 15-23 on the CPU (ControlB) |
| a, primary | `split` | automatic: 3205 MiB, 746 resident experts |
| b, neighbours | `layers-b` | layer 9 on the CPU too |
| b, neighbours | `split-b` | the automatic set without its 20 lowest ranked experts (726) |
| c, third pair | `layers-c` | layer 14 on the CPU too |
| c, third pair | `split-c` | the automatic set without its 40 lowest ranked experts (706) |

Every arm runs with `LLAMA_GRAPH_ARENAS_DISABLE=1`, a switch of upstream. Since b13880 the compute buffer does not shrink after loading, and `layers` then peaks at 12,278 MiB, over the ceiling. `split` with the graph arenas reached 12,347 MiB at 61K tokens, because the automatic budget does not count them.
Text and probabilities were the same with and without the switch in this session's check (`arenas.py`).
`placed.py`: the automatic set and the rebuilt one (`autoplace.py`) give the same hits, text and probabilities, and the neighbours use 86 and 172 MiB less.
Pair c runs after a and b, only if both are finished within 4.5 hours of the first scored run. That depends on the clock and not on the outcomes, which are not analyzed before the decision.

## Runs
Six blocks of 8 or 9 tasks with a share of every language. The order of arms alternates from block to block, `layers` and `split` are each first three times. A new server for each arm in each block, new workspaces for each task.
The harness is Session 6's with Session 15's changes for Inkling, not changed: JSON grammar, message header, tests after each edit, 20 actions, 4096 tokens per action, 600 s per task, **the run ends when the visible tests pass after an edit**.
Memory is sampled every 50 ms from launch to exit. A server over 12,192 MiB is stopped.

**Errors.** Timeouts, invalid actions and used-up actions are outcomes. Only a server that exits, refuses a request or goes over the ceiling is an infrastructure failure. It is logged in `infra.jsonl`, and both arms of that pair repeat the task once in new servers, replacing both records.
If that fails too, the task is left out of that pair and reported. No task is dropped for any other reason.

## Analysis (`analyze.py`, written before the runs)
- **Primary:** hidden-test pass rate of `split` minus `layers` over all tasks, paired. 95% interval by Tango's score method, Newcombe's method 10 as a check, exact McNemar test. Assumes that tasks are independent, which 50 repositories make plausible, and that they stand for similar small fixes only. Leave-one-repository-out range.
- **Practically important loss, provisional: 10 percentage points**, one more task in ten that the user has to repair. The split's speed does not buy that back: a failed task costs the user more than the minute it saves. By throughput alone, Session 15's 1.28x would break even at a loss of about 15 points for a pass rate of 70%. Also shown at 5 and 15 points.
- **Known limit:** if a third of the tasks flip between arms, as in Session 15, the 95% interval is about ±15 points with 51 tasks. Only a result of about +5 or better can then exclude a 10 point loss.
- **Secondary:** pair b (and c) alone, never added to the primary as more tasks. Flips within a method against flips between methods. The mean over placements per task, with tasks as units.
- **Also reported:** visible passes that fail hidden checks per task and per visible pass, used-up actions, rejected actions, cut answers, tokens, prompt and decode time, time on jointly solved tasks, correct tasks per hour with failures, time on failed tasks separately. Results by language and by kind of hidden check.
- Every task that only one arm of the primary pair solves is read.

## Decision
- **Limited, reversible trial:** the 95% interval of the primary excludes a loss of 10 points, the split is faster on jointly solved tasks, and all memory checks passed.
- **Investigate a loss:** the interval lies below 0, or `split` and `split-b` both lose at least three tasks that `layers` and `layers-b` both solve without a similar number the other way. Then targeted replays outside the score. A tuned fix needs new tasks.
- **Otherwise stay experimental** and say how large a loss remains possible and what would settle it.
