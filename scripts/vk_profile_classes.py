#!/usr/bin/env python3
"""Summarize GGML_VK_PERF_LOGGER output by op class (matmul per weight type, flash attention, other):
GPU time share and achieved TFLOPS. Meant for prompt-processing runs; for decode overhead use
vk_profile_summary.py.

Capture (one prompt batch; add -d N for depth):
  GGML_VK_PERF_LOGGER=1 llama-bench -m MODEL.gguf -ngl 99 -fa 1 -p 512 -n 0 -r 1 > perf.txt 2>&1
Then:
  scripts/vk_profile_classes.py perf.txt [--blocks N] [-v]

The logger prints one "Vulkan Timings" block per graph compute. A model whose graph is split (experts on
the CPU) prints several per batch: pass --blocks N with the split count to aggregate the last batch
(Qwen4 -ncmoe 20 at b13171: 61). The logger inflates times; prefer shares and relative numbers.
"""
import argparse, collections, re

L = re.compile(r"(.+?): (\d+) x ([\d.e+]+) us = ([\d.e+]+) us(?: \(([\d.e+]+) GFLOPS/s\))?")

def cls(n):
    n2 = re.sub(r"^\S+ (?=MUL_MAT)", "", n)  # strip fusion prefix
    if n2.startswith("MUL_MAT_ID"):
        return ("MUL_MAT_ID_VEC " if n2.startswith("MUL_MAT_ID_VEC") else "MUL_MAT_ID ") + n2.split()[1]
    if n2.startswith("MUL_MAT"):
        return ("MUL_MAT_VEC " if "_VEC" in n2.split()[0] else "MUL_MAT ") + n2.split()[1]
    if n2.startswith("FLASH_ATTN"):
        return "FLASH_ATTN_EXT"
    return "other"

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file"); ap.add_argument("--blocks", type=int, default=1); ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    blocks = [b for b in open(a.file, errors="ignore").read().split("Vulkan Timings:")[1:] if "Total time:" in b]
    if not blocks:
        raise SystemExit("no timing blocks - was GGML_VK_PERF_LOGGER=1 set?")
    rows = []
    for b in blocks[-a.blocks:]:
        for line in b.split("Total time:")[0].splitlines():
            m = L.match(line)
            if m:
                t = float(m.group(4)); gf = float(m.group(5)) if m.group(5) else 0.0
                rows.append((m.group(1), int(m.group(2)), t, gf * t * 1e-6))
    T = sum(r[2] for r in rows)
    agg = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for n, c, t, g in rows:
        k = cls(n); agg[k][0] += c; agg[k][1] += t; agg[k][2] += g
    mm = [k for k in agg if k.startswith("MUL_MAT")]
    mt = sum(agg[k][1] for k in mm); mg = sum(agg[k][2] for k in mm)
    print(f"last {a.blocks} of {len(blocks)} timing blocks: GPU time {T/1000:.1f} ms, {sum(r[1] for r in rows)} dispatches")
    print(f"matmuls: {100*mt/T:.1f}% of GPU time, {mg:.0f} GFLOP, {mg/(mt*1e-6)/1e3 if mt else 0:.2f} TFLOPS")
    print(f"{'class':28s} {'disp':>5s} {'ms':>8s} {'share':>6s} {'GFLOP':>8s} {'TFLOPS':>7s}")
    for k, (c, t, g) in sorted(agg.items(), key=lambda x: -x[1][1]):
        print(f"{k:28s} {c:5d} {t/1000:8.2f} {100*t/T:5.1f}% {g:8.1f} {(g/(t*1e-6)/1e3 if g else 0):7.2f}")
    if a.v:
        print("\ntop entries:")
        for n, c, t, g in sorted(rows, key=lambda r: -r[2])[:25]:
            print(f"  {n[:95]:95s} {c:4d} {t/1000:8.2f} ms {(g/(t*1e-6)/1e3 if g else 0):6.2f} TF")

if __name__ == "__main__":
    main()
