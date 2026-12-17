# 29. Decode and correct coding throughput

**Keep three drafts and hold adaptive deployment.** The fastest pairing averaged 1.55× baseline. Four drafts saved 0.16% on identical requests. The adaptive build lost the Vulkan device during full-context prefill. [Archive and reproduction](../../results/2026-12-17-decode/NOTES.md).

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

Cold streaming first content, decode and peak process VRAM with 262144 context configured. Each cell lists seconds / tok/s / MiB. The comparison bundles the b13397 adaptive build and threshold changes against installed b13312. Repeated token input stresses capacity, not long-context quality.

| Prompt | Installed | Adaptive |
|---|---|---|
|2048|6.40 / 47.03 / 13679|6.09 / 47.23 / 13322|
|16384|53.77 / 43.33 / 13727|28.73 / 43.86 / 15121|
|32768|109.75 / 32.04 / 13791|58.30 / 30.90 / 16212|
|262080|997.08 / 38.15 / 14689|Device lost before completion|

The last hardware sample reached 16638368 KiB during failure. Residency accounting near capacity is uncertain. Device loss does not establish an allocation failure. No reverse run after the crash. Neither full configuration demonstrated a 4 GiB desktop reserve. Hold deployment and investigate memory planning first. The optional dense attention comparison was not measured.
