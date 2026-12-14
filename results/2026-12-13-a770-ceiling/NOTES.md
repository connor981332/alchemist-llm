# Decode ceiling (2026-12-13, third part)
Fork `alchemist` rebased onto b13253 (`d5cb30fd3`), plus finding 18's commits (the profiles and tg runs used the build
with both: `0b8b9e736` + the short-conv fusion, committed as `8ba597086` after the switch was removed). Services stopped.
Conclusions and the table to update each session: finding 17.

- `build-test-b13253.log`: rebuild after the rebase, full `test-backend-ops -b Vulkan0` (26429/26429). Machine checks: 0.
- `bytes-inkling.txt`, `bytes-qwen4.txt`: `scripts/decode_ceiling.py gguf` (Qwen4: `--skip 'blk\.40\.' --cpu
  'blk\.([0-9]|1[0-9])\.ffn_(up|down|gate)_exps'`, i.e. `-ncmoe 20`); weight bytes per decode token by type.
- `perf-{inkling,qwen4}-d{0,16384,32768}.txt`: `GGML_VK_PERF_LOGGER=1 llama-bench -p 0 -n 8 -d D` (`ceiling.sh`).
- `ceiling-*.txt`: `scripts/decode_ceiling.py profile` on those (Inkling with `--tg` = the measured tg64).
- `tg-{inkling,qwen4}.llama-bench.txt`: `-p 0 -n 64 -d 0,16384,32768 -r 2`, the "measured" column.
- `readbw.c`: CPU DRAM read bandwidth (`gcc -O2 -mavx2 -pthread`; run with the GPU idle): 8 threads 78.1 GB/s, 16
  threads 83.4 GB/s, best of 5 over 4 GiB.
- `sysinfo.txt`.
