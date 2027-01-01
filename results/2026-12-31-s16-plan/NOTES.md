# Before Session 16

Run `python3 audit.py` here to reproduce audit.txt. Inputs are the archived Session 15 agent,
diagnostic, soak and depth records. The primary counts time for all attempted steps, including
failures. The hidden test is scored after the timed interaction. Session 6's bench.py sets
reported when the guided harness sees a visible pass after an edit.

No llama-server running at the start. Desktop active, kernel 7.3.6-17. The available kernel and
header updates to 7.3.11-2 remain deferred while the maintainer is remote. No deployment or reboot.

Backed up local 7a5ab575f as alchemist-b13874-backup and rebased alchemist onto b13880 as
813894daa. No upstream ggml-vulkan commits since b13874. Core change 9965d267d (#31156)
introduces graph arenas by topology with shared compute buffers. Check sizing on the split port.
The cumulative fork diff against refs/tags/b13880 is compressed here. No change to moonshot-s15.

Reproduce from the fork root using the native Release Vulkan build. Old is installed e22e09ea4,
new is 813894daa. See suite.gz and bench.txt.

```sh
cmake --build build --target llama-server llama-bench test-backend-ops
build/bin/test-backend-ops -b Vulkan0 -j 12
bash ../alchemist-llm/results/2026-12-25-refresh/bench.sh "$PWD/build/bin"
```
