# 35. Can the split experts be used every day?

[Reproduction and raw data](../../results/2026-12-26-s12/NOTES.md). **Research branch, not deployed.** Follows [finding 34](34-split-experts.md).
Session 11's prototype was fast, but it lost on long prompts, needed a hand-set memory budget and had only run one greedy request at a time.
All three are fixed or tested:

- **Long prompts:** no longer slower at 8K, 52K or 135K tokens.
- **Memory:** the expert budget chooses itself. A prompt that filled the 262K context peaked at 12,113 MiB, under the 12,192 MiB that leave the desktop its reserve.
- **Decode:** 24.7 → 17.4 ms/token at 262K with MTP3 (**1.42×**), and 1.39× against a control given the same memory.
- **Stability:** no wrong result that the split caused, no crash and no leak in 65 minutes of mixed load.
- **Agent, 21 real steps twice:** 58.3 → 71.5 correct steps per hour (**1.23×**), with the same number solved.

Qwen4-35B-A3B Q4_K_XL, A770, i9-13900K, fork b13728, helper running, 262144 context, q8_0 KV, MTP3. Control ("layers"): the Session 10 research configuration,
which places whole layers. Same binary and session for both.

## Why long prompts were slower

The suspicion of finding 34 was right. Admission (which decides how large a ubatch may get) stopped the split's 4096-token ubatches at 24,576 cells.
A 52,036-token prompt with the limits swapped:

| | Own limit | The other arm's limit |
|---|---:|---:|
| Control | 99.7 s | 106.7 s (+7.1%) |
| Split | 102.4 s | **100.2 s** |

The probe measured a graph that had not been assigned to its backends yet, so it asked for more than the allocator would use. It now measures the
assigned graph and reserves what each step needs. After that and the memory work below, ms in two orders:

| Tokens | Control | Split | |
|---:|---:|---:|---:|
| 8,000 | 13,416 | 12,734 | **-5.1%** |
| 52,036 | 100,602 | 100,379 | -0.2% |
| 135,000 | 304,099 | 294,453 | **-3.2%** |

The control peaked at 10,032 MiB, the split at 12,113. On long prompts the split is a tie or a small gain. Its advantage is decode and short prompts.

## Memory

`LLAMA_HOT_MIB=auto` takes what is left after the model, both contexts, the scratch and a 4096 MiB reserve (finding 29): 3051 MiB here. A budget that is too
large fails the load, and the message names the largest one that fits. Before, 9000 MiB aborted.

**The first automatic version was wrong.** It chose 3195 MiB and peaked at 13,736 MiB with a full context. The missing part was a `TOP_K` in the
model's attention index, whose scratch grows with ubatch × cells: about 930 MiB for each of the two contexts. It now works through the rows in batches with at most 128 MiB.
That costs 0.5% at 32K, within noise.

Decode at 262K, held-out coding prompts, two orders:

| Arm | Hits | ms/token | |
|---|---:|---:|---:|
| Control | | 24.71 | 1.00× |
| Split, 0 MiB | 0% | 20.79 | 1.19× |
| Split, 1150 MiB | 29% | 19.48 | 1.27× |
| Split, 2000 MiB | 41% | 18.44 | 1.34× |
| **Split, auto (3051 MiB)** | 51% | **17.40** | **1.42×** |

The control with `--fit-target 3328`, at 11,664 MiB, reached 24.22 against 17.48. More memory barely helps whole layers.

## Trying to break it

| Test | Result |
|---|---|
| Soak, 65 min: mixed sizes, cancelled requests, sampling, checkpoint restore, process pauses | 703 of 704 checks right, see below. The fixed requests gave the same text in all 79 rounds |
| Four slots with different prompts, also after cancelled requests | all right, peak 11,944 MiB |
| 8 busy CPU threads | right, but the host needs 31 instead of 14 µs per expert use |
| Host thread stalled 0.1 to 12 s, whole process frozen 15 s | only a delay |
| **Host thread stalled 25 s** | **the server exits with a clear message** |
| Context shift | the model doesn't support it. Requests stop at the limit, as without the split |
| Missing, truncated or foreign profile, invalid budgets | refused at load. Two of them used to be accepted silently |

**The remaining limit:** after about 20 s without progress the kernel cancels the GPU's work, and the server stops. Output was never wrong and the GPU worked right after. A service would restart it. *Later: one hang did return a wrong answer, [finding 43](43-inkling-split-fresh-tasks.md).*
Suspend and resume with a request running were not tested.

**The one different answer** was "Amber-6115-grove" for "amber-6115-grove". It repeats on a fresh context, so nothing before it was the cause. That prompt is unusually
sensitive: changing only the batch size moves its margin by several units in both arms. On 48 fresh prompts, chosen without looking, every arm answered all 48
exactly. The probability of the right first token matches the CPU's (mean log -0.059 against -0.054), and the distance from the CPU (mean KL 0.079) lies between the control's
at two batch sizes (0.042 and 0.105). This is rounding, not a fault.

**Memory grew** from 0.9 to 13.7 GB of RAM in the soak and levelled off. 8 GB is the server's prompt cache (its default limit). The rest is mostly read-only pages of the
model file, which the system can take back and both arms have. Private memory stays flat once the cache is full.

### Bugs found and fixed

- **A split call with no GPU work after it could wait forever.** The driver applies the flush only at the next dispatch. The new test cases found it.
- **A small batch after a large one could read old arguments.** The marks that show new data were not restored after balanced batches. The unsafe timing happens in most such calls
  (563 of 803 in the soak), but a test on the old build found no wrong output. Fixed as a precaution.
- **A value equal to the mark** hung and aborted. The shader now replaces it.

The two operations have a CPU reference and 12 cases in `test-backend-ops`. Parity on three layers: mean error 8e-6 to 2e-5. KL from the CPU, 1900 tokens:
split 0.0155, ordinary GPU execution 0.0168.

## Agent

Session 6's harness and its 19 tasks with 21 steps from real and synthetic repositories, hidden tests, guided agent, greedy. The plan was fixed before the first run.
Order: control, split, split, control.

| | Control | Split | |
|---|---:|---:|---:|
| Correct steps (of 21, both repeats) | 16, 16 | 16, 16 | |
| Wrong but reported as done, per repeat | 2 | 4 | |
| Wall time, both repeats | 1978 s | 1611 s | |
| **Correct steps per hour** | **58.3** | **71.5** | **1.23×** |
| Decode, ms/token | 22.08 | 17.06 | **1.29×** |
| Prompt, ms/token | 3.02 | 2.53 | 1.20× |
| Generated tokens | 46,054 | 41,597 | -10% |
| Time where both solved the step (14 per repeat) | | | 1.04× (geometric mean 1.09×) |

- **The speed per token is the solid part.** It doesn't depend on what the answers say.
- **The 1.23× contains luck in both directions.** The arms write different answers. The control lost 169 and 117 s on two steps it did not solve, and on steps both solved
  the split often took longer routes (`bytes-sign` 74 against 54 s).
- **Success rates can't be told apart.** Each arm solved two steps that the other did not. With 21 distinct steps, a difference below about 6 is not a claim. The second repeat is no new evidence:
  greedy runs repeat exactly, except where a test prints its own duration.
- **False completions, 4 against 2 per repeat, deserve a look on more tasks.** One of the extra two is a step the control failed as well, without claiming success.

## Does the placement survive other work?

The profile came from 12 coding prompts. A second one from 12 other prompts (stories, translation, arithmetic, letters, three languages), and both on held-out
prompts, automatic budget, ms/token and hits:

| Profile | Coding | Other work |
|---|---:|---:|
| Coding | **17.51** (50%) | 26.34 (12%) |
| Other work | 20.25 (18%) | **23.44** (44%) |
| Both, equal weight | 18.20 (46%) | 24.56 (30%) |
| None | 20.37 (16%) | 26.26 (15%) |
| Control, whole layers | 24.71 (other run, longer answers) | 30.93 |

**A wrong profile is about as good as none, and still beats whole layers:** 30.93 → 26.45 in the same run (1.17×), and 24.47 with both profiles (1.26×). For mixed use the combined profile
gives up 4% on coding for 7% on the rest. Everything decodes slower on this work, since only 47-51% of the drafts are accepted, against 71-74%.

## Inkling: not built, only bounded

The split doesn't support Inkling yet. It needs a host kernel for fused gate and up weights and the SITU activation, with its own correctness work. What it could win, IQ4_XS, b13728, tg128, two orders:

| Layers with experts on the CPU | tok/s |
|---|---:|
| 14 (production placement) | 22.4 |
| 12, without the looped 6 and 17 | 26.7 (±3) |
| 8 | 30.2 |
| 6 | 30.8 (±2) |

Six of the 14 layers cost about 12 of 45 ms per token, most of it from the two looped layers, whose experts run three times. That is worth an attempt.

## Recommendation

**Good enough for a trial as the Qwen4 service, if the maintainer wants it, with the installed build kept for rollback.** Not a silent switch, because:

1. **It was not measured against the installed service** (b13312, `--fit-target 1024`), only against the research control. That comparison belongs in the trial.
2. The kernel's limit of about 20 s ends the server if the host thread hangs. The service already restarts on failure. Suspend and resume are untested.
3. It needs about 20 GiB of pinned RAM plus up to 8 GiB of prompt cache (`--cache-ram` lowers that).
4. False completions, 4 against 2, are too few to judge. Watch them.
5. Use the combined profile (`profile/mixed.counts`) unless the work is only coding.

Inkling stays as it is.

## Limits

One model, one machine, greedy agent runs, one corpus for the long prompts. The 262K full-context prompt ran once per build. The soak was one run of 65 minutes on the final build.
The long-prompt finish line, KL, parity and stalls ran one commit earlier. The last commit changes only the checks on profile and budget. The finding's coding control for the profile table comes from the budget
sweep (256 tokens per answer instead of 192).
