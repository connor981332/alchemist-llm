# 29. Decode and correct coding throughput

**Keep three drafts. The [memory follow-up](#adaptive-memory-follow-up) identifies a tested configuration fix pending a deployment decision.** The fastest pairing averaged 1.55× baseline. Four drafts saved 0.16% on identical requests. The adaptive build lost the Vulkan device during full-context prefill. [Archive and reproduction](../../results/2026-12-17-decode/NOTES.md).

## Correct work

This re-measures 21 previously seen steps twice. The harness now tells the model when a reply was truncated and requests smaller edits. A monotonic alarm interrupts template and completion HTTP calls, including a stalled response. Local test execution still has its own timeout. Neither guard fired in these four cells, so the results cannot establish how much the fixes help the earlier index arm.

| Inference and agent | Correct /42 | False done | Correct/h | Median seconds | p90 |
|---|---:|---:|---:|---:|---:|
| Installed explore |32|2|42.20|49.94|99.75|
| Installed guided |38|4|60.47|48.01|102.37|
| Adaptive explore |34|4|60.89|42.92|96.88|
| Adaptive guided |34|6|65.58|39.01|92.93|

Guided on installed solved the most. Adaptive guided lost yamlcpp-int8 and marked-table against it in both passes. Adaptive explore lost click-envvar against installed explore. On bytes-sign adaptive guided took 97.57/97.78 s versus installed explore 38.16/38.09. [Every paired change and category](../../results/2026-12-17-decode/report.txt).

Only short edit crossed 2× in both orders against installed explore (adaptive guided 4.72/4.76×). Both failed commander-ipv6, taking about 48 versus 296 seconds. The one solved example improved from 41 to 23 seconds. Multi-place edit straddled 2× (1.994/2.033). No reliable category-level 2× beyond this sample.

## Decode

Rebased Inkling tg128 averaged 40.26 vs installed 38.14. Qwen4 25.59 vs 25.75 with opposite signs by order. [Updated serial bandwidth bounds](../roadmap.md#now-update-this-section-at-the-end-of-every-session) use 20 CPU layers. The 408 GB/s estimate leaves roughly 3.3–3.6× theoretical Qwen4 headroom. It assumes perfect streaming and a fixed CPU allowance.

Separate server profile with 32 CPU expert layers. All numbers are ms per generated interval. Host Vulkan includes graph recording and waits. Queue calls can overlap that column. CPU splits include expert work and small control graphs. Device columns come from a separate, slower timestamped run. **Do not add host and device columns.**

| Mode / depth | Wall | CPU splits | Host Vulkan | Queue submit | GPU total | Dense | Expert | Output | Norm | Attention | Other incl. HC and delta |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Serial 2K |40.99|10.35|3.41|1.30|26.03|9.85|0.67|1.31|5.07|1.19|7.94|
| Serial 16K |41.79|9.62|3.35|1.31|27.41|9.85|0.68|1.31|5.10|1.18|9.29|
| Serial 32K |43.27|10.55|3.31|1.29|28.01|9.83|0.68|1.31|5.12|1.18|9.89|
| MTP3 2K |22.12|6.68|1.48|0.51|12.53|5.14|0.52|1.49|1.29|0.72|3.36|
| MTP3 16K |23.60|7.07|1.67|0.54|13.50|5.40|0.55|1.62|1.30|0.74|3.90|
| MTP3 32K |30.66|8.88|2.12|0.71|18.43|7.24|0.75|2.17|1.75|0.98|5.54|

Queue submission alone is small. Dense products and CPU splits deserve attention. The host timer cannot isolate expert kernels within a CPU graph. The logger raised serial wall time to 56–58 ms. Some samples throttled. [Breakdown and sweeps](../../results/2026-12-17-decode/summary.txt).

Duplicating barriers changed Inkling tg64 from 38.92/35.75/32.94 to 38.93/35.72/32.94 at 2/16/32K. Qwen4 went from 28.22/25.58/26.18 to 28.13/27.00/25.53. No consistent penalty. Adjacent barriers can coalesce, so this does not price removing a real dependency.

The verification-width prototype varied the server draft cap. Four won at 2K (48.27 vs 47.02 tok/s), three at 16K (43.56), two at 32K (33.01 vs 30.51). Serial llama-bench has no MTP verification. [Installed server replay](../../results/2026-12-17-decode/replay.txt) held all 252 request texts and outputs identical in both orders. Token counts and cache reuse differed slightly.

| Drafts | Prompt s | Decode s | Total s |
|---|---:|---:|---:|
|3|709.95|625.85|1335.8|
|2|719.15|695.55|1414.7|
|4|717.85|615.75|1333.6|

The tiny net gain held in both orders. Replay forces recorded answers, so it cannot show more autonomous tasks solved. No agent throughput credit for changing width.

## Placement and production

Vulkan reported 14659 MiB free of 16288. Keeping 4096 MiB for desktop use leaves 12192 MiB for inference. Twenty CPU layers were fastest in the broad sweep (28.50/26.74/25.19 tok/s) but peaked at 14448 MiB. Even 24 used 12451. Among tested placements within budget, 26 led at 22.40/21.85/21.99 and 11326 MiB, ahead of 27 (21.13/20.56/20.70) and 28 (20.43/20.27/18.83). This is a serial benchmark budget, not a service setting.

Cold streaming first content, decode and peak process VRAM with 262144 context configured. Each cell lists seconds / tok/s / MiB. The original comparison bundles the b13397 adaptive build and threshold changes against installed b13312. Repeated token input stresses capacity, not long-context quality.

| Prompt | Installed | Adaptive |
|---|---|---|
|2048|6.40 / 47.03 / 13679|6.09 / 47.23 / 13322|
|16384|53.77 / 43.33 / 13727|28.73 / 43.86 / 15121|
|32768|109.75 / 32.04 / 13791|58.30 / 30.90 / 16212|
|262080|997.08 / 38.15 / 14689|Device lost before completion|

The last hardware sample reached 16638368 KiB during failure. Residency accounting near capacity is uncertain. Device loss does not establish an allocation failure. No reverse run after the crash. Neither full configuration demonstrated a 4 GiB desktop reserve. The follow-up below revisits this failure. The optional dense attention comparison was not measured.

## Adaptive memory follow-up

**A configuration fix completed the failed workload in both orders.** [Incident excerpt](../../results/2026-12-17-decode/memory/incident.txt) and [reproduction](../../results/2026-12-17-decode/memory/NOTES.md).

The earlier failure extract missed the Intel driver message immediately before device loss. The execbuf ioctl repeatedly returned ENOMEM. The submission reported 16207.7 MiB of VRAM-only buffers on a 16288 MiB card. This establishes memory pressure at submission. It does not identify which allocation failed.

The adaptive rule limits batch rows times occupied context. Other temporary buffers grow with rows alone. Fit estimated 13482 MiB using the base 1024-row reservation. The graph then grew three times. On the same binary, changing only the fit target from 1024 to 6400 MiB moved more experts to CPU and completed all four requests at an 8192 cap, peaking at 10444 MiB. [Shutdown logs](../../results/2026-12-17-decode/memory/buffers.txt) confirm that the compute buffer grew from 678 to 1919 MiB in that experiment.

### Recommended research configuration

Use **--fit-target 5376** with **LLAMA_UBATCH_MAX=4096**, keeping -b 8192, -ub 1024, GGML_OP_OFFLOAD_MIN_BATCH=1024, q8_0 KV, MTP3 and 262144 context. This left 39 layers overflowing to host at the measured free VRAM. Fit estimated 9159 MiB in all three arms. At this placement, the actual Vulkan compute buffer grew from 601 to 1151 MiB at cap 4096 and to 2416 MiB at cap 8192.

| Cap | First content 2K / 16K / 32K / 262080 (s) | Decode at same depths (tok/s) | Peak MiB | Margin after desktop MiB |
|---|---|---|---:|---:|
|1024|6.93 / 60.17 / 123.12 / 1103.27|43.48 / 39.80 / 27.40 / 36.23|9996|2196|
|4096|6.79 / 34.14 / 69.27 / 921.57|43.24 / 40.26 / 28.51 / 35.39|10636|1556|
|8192|6.78 / 30.01 / 60.77 / 907.14|43.55 / 39.77 / 28.32 / 35.63|12021|171|

The 4096 cap cut full-context first-token latency 16.5% against fixed 1024 at matched placement. Doubling the cap again saved 14.43 seconds while consuming another 1385 MiB of peak residency. Relative to the initial installed single pass, 4096 had slower 2K first content and lower decode at all four depths. This trades decode for capacity. The fit target is specific to this build, model and available VRAM. The underlying estimator still undercounts runtime growth.

### Identical-work check after the fix

[Replay](../../results/2026-12-17-decode/memory/replay.txt) of 252 installed exploration requests in both orders took 1331.4/1333.1 seconds installed and 1192.1/1198.5 with the revised configuration. All 1008 forced outputs matched. Mean total fell from 1332.3 to 1195.3 seconds (**1.11× throughput**). Prompt time fell from 707.3 to 514.4 seconds while decode rose from 625.0 to 680.8 seconds. Peak sampled replay VRAM fell from 13735 to 9190 MiB. This compares the whole configuration against installed. The original 1.55× agent result belongs to the earlier placement. Correct task throughput with the revised placement remains unmeasured. Keep deployment pending maintainer approval.
