#!/usr/bin/env python3
"""Summarize scripts/kernel_bench.sh output: time and achieved TFLOPS per op, split into prompt (pp,
many tokens) and decode (tg, one token) shapes. With two files, compares them (e.g. coopmat on/off).

Usage: scripts/kernel_bench_summary.py A.kernel.txt [B.kernel.txt] [--phase pp|tg|all]
"""
import argparse, re

LINE = re.compile(r"^\s*(MUL_MAT_ID|MUL_MAT|FLASH_ATTN_EXT)\((.*)\):\s+(\d+) runs -\s+([\d.]+) us/run")

def dims(s):
    return [int(x) for x in s.split(",")]

def parse(path):
    rows = {}
    for line in open(path, errors="ignore"):
        m = LINE.match(line)
        if not m:
            continue
        op, args, us = m.group(1), m.group(2), float(m.group(4))
        ne = dims(re.search(r"\bne=\[([\d,]+)\]", args).group(1))
        srcs = [s for s in re.findall(r"(\w+)\[([\d,]+)\]", args.split("sources=", 1)[1]) if s[0] != "nb"]
        name = (re.search(r"name=([^,]+)", args) or [None, "?"])[1]
        if op == "FLASH_ATTN_EXT":
            q, k, v = (dims(s[1]) for s in srcs[:3])
            nq, nh, nkv = q[1], q[2], k[1]
            flops = 2 * nq * nh * (q[0] + v[0]) * nkv * q[3]
            phase = "pp" if nq > 1 else "tg"
            desc = f"FA K={srcs[1][0]} hs={q[0]} heads={nh} q={nq} kv={nkv}"
            wtype = srcs[1][0]
        else:
            w = dims(srcs[0][1]); wtype = srcs[0][0]
            flops = 2 * w[0] * ne[0] * ne[1] * ne[2] * ne[3]
            tokens = ne[2] if op == "MUL_MAT_ID" else ne[1] * ne[2] * ne[3]
            phase = "pp" if tokens > 1 else "tg"
            if op == "MUL_MAT_ID":
                desc = f"{op} {wtype} m={ne[0]} k={w[0]} experts={w[2]} used={ne[1]} tokens={ne[2]}"
            else:
                desc = f"{op} {wtype} m={ne[0]} n={ne[1]*ne[2]*ne[3]} k={w[0]}"
        rows[(desc, name)] = (phase, wtype, us, flops)
    return rows

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+"); ap.add_argument("--phase", default="pp", choices=["pp", "tg", "all"])
    a = ap.parse_args()
    data = [parse(f) for f in a.files[:2]]
    keys = sorted(data[0], key=lambda k: -data[0][k][2])
    hdr = f"{'op':78s} {'us':>9s} {'TFLOPS':>7s}"
    if len(data) == 2:
        hdr += f" {'us (B)':>9s} {'TF (B)':>7s} {'A/B speed':>9s}"
    print(f"A = {a.files[0]}" + (f"\nB = {a.files[1]}" if len(data) == 2 else ""))
    print(hdr)
    seen = set()
    for k in keys:
        ph, wt, us, fl = data[0][k]
        if a.phase != "all" and ph != a.phase:
            continue
        if k[0] in seen:      # identical shapes under different tensor names: show once
            continue
        seen.add(k[0])
        line = f"{k[0][:78]:78s} {us:9.1f} {fl / us / 1e6:7.2f}"
        if len(data) == 2 and k in data[1]:
            us2 = data[1][k][2]
            line += f" {us2:9.1f} {fl / us2 / 1e6:7.2f} {us2 / us:8.2f}x"
        print(line)

if __name__ == "__main__":
    main()
