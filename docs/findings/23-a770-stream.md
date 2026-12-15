# 23. A770 sustained reads reach 421 GB/s. Inkling already gets 408 on Q5_K

[Project Moonshot](../moonshot.md) · [Raw runs, code and reproduction](../../results/2026-12-15-a770-stream/NOTES.md) ·
[Calculated results](../../results/2026-12-15-a770-stream/summary.txt) · 2026-12-15

**Only about 12.5 GB/s of the 152 GB/s gap to the specification disappeared
when we replaced the entire in-model projection with our fastest checked reader.**
About 139 GB/s remained even on a simple stream. That locates the gap without
establishing a hardware ceiling. On this card, optimizing this projection to
match the reader would save about 23 µs against a 26,470 µs Inkling token.
Prioritize verification that can reuse weights across tokens.

## Matched large reads

A770 16 GB, i915, Mesa ANV 26.3.1, Vulkan, fork 1390232b5 on b13326.
Each standalone row pools 33 GPU timestamp samples across three processes
after extended warmup. Times are median [min, max] per dispatch. GB/s is
decimal useful weight bytes divided by median time. Clocks are median
post-batch GPU core samples. Model times are the final eight decode calls.

| Work | Useful bytes | µs | GB/s | MHz | Check |
|---|---:|---:|---:|---:|---|
| Contiguous SIMD16, four 16-byte loads, 256 threads | 318,422,016 | 756.62 [754.86, 759.49] | 420.85 | 2400 | exact sum mod 2³² |
| Same at 1 GiB | 1,073,741,824 | 2555.00 [2546.90, 2567.06] | 420.25 | 2400 | exact sum |
| Independent blocked reader, 128 threads | 318,422,016 | 824.53 [816.86, 831.89] | 386.18 | 2400 | exact XOR |
| Same at 1 GiB | 1,073,741,824 | 2660.69 [2648.20, 2680.31] | 403.56 | 2400 | exact XOR |
| Q5_K access order | 318,422,016 | 779.03 [777.54, 779.91] | 408.74 | 2250 | per-row hash |
| Q5_K unpack and sum | 318,422,016 | 792.98 [790.16, 795.75] | 401.55 | 2100 | exact row sums |
| Full fork Q5_K × Q8_1 | 318,422,016 | 799.52 [795.73, 801.37] | 398.27 | 2000 | exact row dots |
| Inkling output, short | 318,422,016 | 779.76 [778.64, 780.68] | 408.36 | — | reference trace |
| Inkling output, 16K | 318,422,016 | 779.87 [778.96, 781.20] | 408.30 | — | reference trace |
| Inkling output, 32K | 318,422,016 | 779.92 [778.96, 811.09] | 408.27 | — | reference trace |

On the standalone sequence the differences are **+22.4 µs** for access pattern
and checksum, **+14.0 µs** for unpack and sum, then **+6.5 µs** for the real dot.
These are net costs including different clocks, register use, reduction and
overlap. Adding them to the model time would double count work. The standalone
full dot took 2.5% longer than the model call. Inference interleaves other
operators. The logger serializes work and can affect clocks and timing.
Use raw timings here. Scaling every dispatch to wall time as in finding 17
would imply 453 GB/s for this projection without measuring it.

## What was read and checked

- Adapted finding 22. Upload two independently seeded 1 GiB inputs to
  non-host-visible device-local memory. For the Q5_K stages place the two
  201024 × 2304 tensors back to back. Alternate them across 16 dispatches
  with compute barriers. Time only that sequence. The 1024-group stream
  writes one 32-bit partial per subgroup. CPU checks both copies before
  warmup and after timing. Checksums can collide. Mesa's native dump shows
  four d32x4 loads plus a tail load for the winner, one for LINEAR and five
  for BLOCK. No spills or fills in any of the six inspected pipelines.
- The fork selects mul_mat_vecq.comp on Intel for this shape, SIMD8, one row
  per group. Each lane handles 16 weights per iteration. The order test
  follows the same 176-byte block offsets, folding scales, high bits and low
  nibbles into a hash. Repeated logical loads count once. The unpack stage
  retains the fork's packed reconstruction and scale/min arithmetic, using a
  packed dot with ones to sum decoded weights. It avoids an artificial
  floating-point matrix write. The full shader is unmodified, with Q8_1
  activations already prepared. Input quantization is outside this test.
- An independent scalar CPU decoder checked all 402,048 row results per
  full-sized variant exactly. Random packed fields, fixed binary scales
  (1/128 and 1/64), signed activations from −3 to 3 and unit activation scale
  make exact checks possible. These synthetic inputs don't test all rounding
  behavior or compare real logits. The production reference passed 26,719
  backend tests. Disabling MMVQ globally raised the short projection median
  to 1118.2 µs (1114–1443). This supports the path selection, with possible
  effects from neighboring operations.

## What limits it?

1. **Access scheduling matters.** In runs 1–3 at 1 GiB, holding 128 threads
   fixed and issuing 1/2/4/8/16 independent vector reads gave 414/410/418/420/409
   GB/s. At four reads, 32/64/128/256/512 threads gave 389/405/418/420/417.
   All five group sizes sampled 2400 MHz. At tensor size, four reads and
   256 threads reached 420.74. The separate contiguous-per-group XOR reader
   improved from 383 to 404 GB/s at 1 GiB with four-way unrolling. These
   implementations leave open better schedules and controller utilization.
2. **Compute is easier to see with reuse.** At 4096 rows (6,488,064 bytes,
   two copies), order/unpack/full took 6.21/8.89/10.28 µs, or 1044/730/631
   useful GB/s. The changed working set and grid permit cache reuse. This is
   a positive control for why effective bytes can exceed the pin rate.
3. **Power state changes the answer.** Two warmup batches left the full dot
   at 700–2400 MHz and 772–1448 µs. After 96 batches, every large Q5_K sample
   flagged PL2, none flagged thermal or PL1. The simple reader showed no
   throttling. The separate energy diagnostic averaged 159 W for the tensor
   stream and 157 W for the full dot including warmup and host gaps. Those
   averages cannot resolve instantaneous limits. Power management is a real
   confounder. Its causal share is unknown. No clocks or limits were changed.
4. **Physical bandwidth is unknown.** [Pin rate](../moonshot.md#first-experiment--establish-the-memory-baseline)
   is 560 GB/s. The best reader achieves 75.2% as useful input. We have
   neither memory-clock telemetry nor a DRAM transaction count in this
   experiment. Cache hits, extra fetches, writes, refresh, bank scheduling
   and other GPU users can separate these quantities. No evidence here
   singles out a driver defect or proves that the controller is saturated.
   A future memory study should obtain read/write counters and memory clocks,
   vary stride and alignment, then repeat the same binaries across drivers.

## Same-session controls and decision

Installed b13312 vs rebuilt b13326, llama-bench tg128, A-B-B-A, two repetitions
per arm. Inkling 38.13 / 38.11 / 38.13 / 38.15 tok/s, Qwen4 24.96 / 27.10 /
26.32 / 26.66. No clear regression. Qwen4 scatter reaches ±3.05 tok/s.
The [roadmap](../roadmap.md#now-update-this-section-at-the-end-of-every-session)
has tg64 by depth. No service speedup measured. The server-only helper was
active but did not engage. No production installation changed.

At 420.85 GB/s the finding 17 short Inkling byte budget alone implies
125 tok/s versus 37.78 observed. This idealization ignores compute and
dependencies. The 944 other dispatches still take an estimated 8.26 ms
and weight mat-vecs average 203 GB/s. Even reaching 560 on the output
alone would save only 0.21 ms. Test [Qwen4 perfect proposals](../moonshot.md#second-experiment--perfect-drafts)
before investing in a new engine or a lower-level memory path.
