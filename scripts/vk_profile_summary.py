#!/usr/bin/env python3
"""Summarize GGML_VK_PERF_LOGGER output: how much GPU time per token goes to weight
matmuls versus everything else (the dispatch-overhead signature).

Capture:
  GGML_VK_PERF_LOGGER=1 llama-bench -m MODEL.gguf -ngl 99 -fa 1 -p 0 -n 16 -r 1 > perf.txt 2>&1
Then:
  scripts/vk_profile_summary.py perf.txt [--top 15]

Note: the logger serializes and timestamps every dispatch, so absolute times are
inflated (~20-30%); use the proportions and dispatch counts.
"""
import argparse, re

WEIGHT_PREFIXES = ("MUL_MAT_ID", "MUL_MAT_VEC q", "MUL_MAT_VEC iq", "MUL_MAT_VEC nvfp4", "MUL_MAT_VEC mxfp4",
                   "MUL_MAT q", "MUL_MAT iq")
LINE = re.compile(r"(.+?): (\d+) x ([\d.e+]+) us = ([\d.e+]+) us")

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file"); ap.add_argument("--top", type=int, default=12)
    a = ap.parse_args()
    graphs = open(a.file, errors="ignore").read().split("Total time:")
    if len(graphs) < 2:
        raise SystemExit("no 'Total time:' blocks found - was GGML_VK_PERF_LOGGER=1 set?")
    block = graphs[-2].split("----------------")[-1]   # last complete graph (one decoded token)
    ops = [(m.group(1), int(m.group(2)), float(m.group(4))) for m in map(LINE.match, block.splitlines()) if m]
    tot = sum(o[2] for o in ops); n = sum(o[1] for o in ops)
    w = [o for o in ops if o[0].startswith(WEIGHT_PREFIXES)]
    wt, wn = sum(o[2] for o in w), sum(o[1] for o in w)
    print(f"dispatches per token: {n}   GPU time: {tot/1000:.1f} ms (~{1e6/tot:.1f} tok/s at logger overhead)")
    print(f"weight matmuls:  {wn:5d} dispatches  {wt/1000:6.1f} ms  ({100*wt/tot:.0f}%)")
    print(f"everything else: {n-wn:5d} dispatches  {(tot-wt)/1000:6.1f} ms  ({100*(tot-wt)/tot:.0f}%), "
          f"avg {(tot-wt)/max(n-wn,1):.1f} us each")
    print(f"\ntop {a.top} ops by GPU time:")
    for name, cnt, t in sorted(ops, key=lambda o: -o[2])[: a.top]:
        print(f"  {name[:72]:72s} {cnt:5d} x  {t:8.0f} us")

if __name__ == "__main__":
    main()
