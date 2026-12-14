#!/usr/bin/env python3
"""Decode bandwidth ceiling: bytes read per generated token, and where the time goes.

Two modes (Python stdlib only):

  gguf    Active weight bytes per decode token from the GGUF tensor list, by tensor type.
          Expert tensors count n_used/n_expert; looped layers count once per loop; token-embedding
          tensors are row lookups (left out). --cpu REGEX marks tensors that run on the CPU
          (the -ot / -ncmoe placement), so GPU and CPU bytes are shown apart.

    scripts/decode_ceiling.py gguf MODEL.gguf [MODEL-00002.gguf] [--cpu 'blk\\.([0-9]|1[0-9])\\.ffn_.*_exps']
        [--skip 'blk\\.40\\.'] [--loop START:END:COUNT]  (END exclusive, as the gguf loop.end key; default: from the gguf)

  profile Per-op bytes from a GGML_VK_PERF_LOGGER decode capture (one token: the graphs from the one after the
          previous output projection up to the last one):
          weight mat-vecs (bytes from type, m, k, experts), flash attention (K+V cells x heads x
          head size, at --kv-bytes per element: q8_0 = 34/32), everything else (time only).
          With --tg (measured llama-bench tok/s) the logger times are scaled to the real token time
          (the logger inflates every op; proportions are kept), and the ceiling at --bw GB/s is shown.

    scripts/decode_ceiling.py profile perf.txt --tg 33.0 [--kv-bytes 1.0625] [--bw 408,560] [--cpu-ms X]

  Fused ops that read weights under another name (Inkling's LOOP_CTRL) can't be sized from the profile: take the
  weight bytes for the ceiling from the gguf mode.
  --cpu-ms: time per token the CPU part needs (Qwen4 with experts on the CPU); it is subtracted from
  the measured token time before the GPU classes are scaled.
"""
import argparse, re, struct, sys

# ggml type id -> (name, block elements, block bytes)
TYPES = {0: ("f32", 1, 4), 1: ("f16", 1, 2), 2: ("q4_0", 32, 18), 3: ("q4_1", 32, 20), 6: ("q5_0", 32, 22),
         7: ("q5_1", 32, 24), 8: ("q8_0", 32, 34), 10: ("q2_K", 256, 84), 11: ("q3_K", 256, 110),
         12: ("q4_K", 256, 144), 13: ("q5_K", 256, 176), 14: ("q6_K", 256, 210), 16: ("iq2_xxs", 256, 66),
         17: ("iq2_xs", 256, 74), 18: ("iq3_xxs", 256, 98), 19: ("iq1_s", 256, 50), 20: ("iq4_nl", 32, 18),
         21: ("iq3_s", 256, 110), 22: ("iq2_s", 256, 82), 23: ("iq4_xs", 256, 136), 24: ("i8", 1, 1),
         25: ("i16", 1, 2), 26: ("i32", 1, 4), 29: ("iq1_m", 256, 56), 30: ("bf16", 1, 2), 39: ("mxfp4", 32, 17),
         40: ("nvfp4", 64, 36), 43: ("f8_e4m3", 1, 1)}
BPE = {n: b / e for n, e, b in TYPES.values()}          # bytes per element, by name


def read_gguf(path):
    f = open(path, "rb")
    assert f.read(4) == b"GGUF", path
    _, nt, nkv = struct.unpack("<IQQ", f.read(20))
    def s():
        return f.read(struct.unpack("<Q", f.read(8))[0]).decode(errors="replace")
    SZ = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}
    def val(t):
        if t == 8: return s()
        if t == 9:
            et, n = struct.unpack("<IQ", f.read(12))
            return [val(et) for _ in range(n)]
        c = "<" + SZ[t]; return struct.unpack(c, f.read(struct.calcsize(c)))[0]
    kv = {}
    for _ in range(nkv):
        k = s(); t = struct.unpack("<I", f.read(4))[0]; kv[k] = val(t)
    tensors = []
    for _ in range(nt):
        n = s(); nd = struct.unpack("<I", f.read(4))[0]
        dims = struct.unpack("<" + "Q" * nd, f.read(8 * nd)); tt, _off = struct.unpack("<IQ", f.read(12))
        tensors.append((n, dims, tt))
    return kv, tensors


def cmd_gguf(a):
    kv, tensors = {}, []
    for p in a.files:
        k, t = read_gguf(p); kv.update(k); tensors += t
    arch = kv.get("general.architecture", "")
    n_exp = kv.get(f"{arch}.expert_count", 1); n_used = kv.get(f"{arch}.expert_used_count", 1)
    loop = None
    if a.loop:
        s, e, c = map(int, a.loop.split(":")); loop = (s, e, c)
    elif f"{arch}.loop.count" in kv:
        loop = (kv[f"{arch}.loop.start"], kv[f"{arch}.loop.end"], kv[f"{arch}.loop.count"])
    cpu = re.compile(a.cpu) if a.cpu else None; skip = re.compile(a.skip) if a.skip else None
    agg = {}   # (dev, kind, type) -> bytes
    for name, dims, tt in tensors:
        if "token_embd" in name or (skip and skip.search(name)): continue
        tname, be, bb = TYPES[tt]
        nel = 1
        for d in dims: nel *= d
        b = nel / be * bb
        kind = "experts" if "_exps" in name else ("output" if name.startswith("output.") else "dense")
        if kind == "experts": b *= n_used / n_exp
        m = re.match(r"blk\.(\d+)\.", name)
        if loop and m and loop[0] <= int(m.group(1)) < loop[1]: b *= loop[2]
        dev = "cpu" if cpu and cpu.search(name) else "gpu"
        agg[(dev, kind, tname)] = agg.get((dev, kind, tname), 0) + b
    print(f"# {arch}: experts {n_used}/{n_exp}, loop {loop}, cpu={a.cpu or '-'}, skip={a.skip or '-'}")
    print(f"{'dev':4s} {'kind':8s} {'type':8s} {'MB/token':>9s}")
    tot = {}
    for (dev, kind, t), b in sorted(agg.items(), key=lambda x: (x[0][0] != "gpu", -x[1])):
        if b < 1e5: continue
        print(f"{dev:4s} {kind:8s} {t:8s} {b/1e6:9.1f}")
    for (dev, kind, t), b in agg.items(): tot[dev] = tot.get(dev, 0) + b
    for dev, b in tot.items(): print(f"{dev:4s} total             {b/1e6:9.1f}")


MM = re.compile(r"(MUL_MAT_ID_VEC|MUL_MAT_VEC|MUL_MAT_ID|MUL_MAT) (\w+) m=(\d+) n=(\d+) k=(\d+)")
FA = re.compile(r"k\((\d+),(\d+),(\d+),\d+\),\s*v\((\d+),(\d+),(\d+),\d+\)")
LINE = re.compile(r"(.+?): (\d+) x ([\d.e+]+) us = ([\d.e+]+) us")


def cmd_profile(a):
    graphs = open(a.file, errors="ignore").read().split("Total time:")
    if len(graphs) < 2: sys.exit("no 'Total time:' blocks (GGML_VK_PERF_LOGGER=1?)")
    # one token = the graphs after the previous output projection (a mat-vec with > 100K rows) up to the last one; with
    # experts on the CPU (-ncmoe) a token is many GPU graphs, all GPU it is one
    blocks = [g.split("----------------")[-1] for g in graphs[:-1]]
    def is_end(b):
        return any(int(m.group(3)) > 100000 for m in MM.finditer(b))
    ends = [k for k, b in enumerate(blocks) if is_end(b)]
    if len(ends) >= 2:
        block = "\n".join(blocks[ends[-2] + 1: ends[-1] + 1])
        n_graphs = ends[-1] - ends[-2]
    else:
        block, n_graphs = blocks[-1], 1
    cls = {}   # class -> [dispatches, us, bytes]
    other = {} # op name -> us, for the 'other ops' class
    def add(c, n, us, b):
        x = cls.setdefault(c, [0, 0.0, 0.0]); x[0] += n; x[1] += us; x[2] += b
    for m in map(LINE.match, block.splitlines()):
        if not m: continue
        name, n, us = m.group(1), int(m.group(2)), float(m.group(4))
        mm = MM.search(name); fa = FA.search(name) if "FLASH_ATTN_EXT" in name else None
        if mm and mm.group(2) in BPE:
            op, t, rows, cols, k = mm.group(1), mm.group(2), int(mm.group(3)), int(mm.group(4)), int(mm.group(5))
            b = rows * k * BPE[t] * (cols if op.startswith("MUL_MAT_ID") else 1) * n
            if op.startswith("MUL_MAT_ID"): c = f"weights: experts {t}"
            elif rows > 100000: c = f"weights: output {t}"
            elif t in ("f32", "f16", "bf16") and cols > 1: c = "small f32 products"
            else: c = f"weights: dense {t}"
            add(c, n, us, b)
        elif fa:
            kd, kc, kh, vd, vc, vh = map(int, fa.groups())
            b = (kd * kc * kh + vd * vc * vh) * a.kv_bytes * n
            add(f"attention ({kc} cells)", n, us, b)
        elif name.startswith("LOOP_CTRL"):
            add("loop controller (f32 weights, not sized)", n, us, 0.0)
        else:
            add("other ops", n, us, 0.0)
            other[name.split("(")[0].strip()[:40]] = other.get(name.split("(")[0].strip()[:40], 0.0) + us
    tot_us = sum(x[1] for x in cls.values()); tot_b = sum(x[2] for x in cls.values())
    bws = [float(x) for x in a.bw.split(",")]
    scale = 1.0
    if a.tg:
        real_ms = 1000.0 / a.tg - a.cpu_ms
        scale = real_ms * 1000 / tot_us
    print(f"# {a.file}")
    print(f"# {n_graphs} GPU graph(s) per token; logger GPU time {tot_us/1000:.2f} ms/token; measured {'%.2f tok/s' % a.tg if a.tg else '-'}"
          f"{', CPU part %.2f ms' % a.cpu_ms if a.cpu_ms else ''}; times below scaled x{scale:.3f} to the real token")
    hdr = f"{'class':34s} {'disp':>5s} {'ms':>7s} {'share':>6s} {'MB':>8s} {'GB/s':>6s}" + \
          "".join(f" {'ms@%d' % b:>8s}" for b in bws)
    print(hdr); print("-" * len(hdr))
    def row(label, n, us, b):
        ms = us * scale / 1000
        gbs = f"{b / (ms * 1e6):6.0f}" if b and ms else f"{'-':>6s}"
        print(f"{label:34s} {n:5d} {ms:7.2f} {100*us/tot_us:5.1f}% {b/1e6:8.1f} {gbs}" +
              "".join(f" {b/(bw*1e6):8.2f}" if b else f" {'-':>8s}" for bw in bws))
    for c, (n, us, b) in sorted(cls.items(), key=lambda x: -x[1][1]):
        row(c, n, us, b)
    print("-" * len(hdr))
    w = [v for c, v in cls.items() if c.startswith("weights")]
    row("all weight mat-vecs", sum(v[0] for v in w), sum(v[1] for v in w), sum(v[2] for v in w))
    at = [v for c, v in cls.items() if c.startswith("attention")]
    if at: row("all attention", sum(v[0] for v in at), sum(v[1] for v in at), sum(v[2] for v in at))
    row("GPU total", sum(v[0] for v in cls.values()), tot_us, tot_b)
    if other:
        print("\nlargest 'other ops' (ms, scaled): " +
              ", ".join(f"{k} {v*scale/1000:.2f}" for k, v in sorted(other.items(), key=lambda x: -x[1])[:8]))
    if a.tg:
        real_ms = 1000.0 / a.tg
        print(f"\ntoken {real_ms:.2f} ms measured; GPU bytes {tot_b/1e6:.1f} MB -> "
              + ", ".join(f"{tot_b/(bw*1e6) + a.cpu_ms:.2f} ms ({1000/(tot_b/(bw*1e6) + a.cpu_ms):.1f} tok/s) at {bw:.0f} GB/s"
                          for bw in bws)
              + (f" (incl. CPU {a.cpu_ms:.2f} ms)" if a.cpu_ms else ""))
        for bw in bws:
            ceil = tot_b / (bw * 1e6) + a.cpu_ms
            print(f"  at {bw:.0f} GB/s: measured is {100*ceil/real_ms:.0f}% of the ceiling speed")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    g = sp.add_parser("gguf"); g.add_argument("files", nargs="+"); g.add_argument("--cpu"); g.add_argument("--skip")
    g.add_argument("--loop")
    p = sp.add_parser("profile"); p.add_argument("file"); p.add_argument("--tg", type=float)
    p.add_argument("--kv-bytes", type=float, default=34 / 32); p.add_argument("--bw", default="408,560")
    p.add_argument("--cpu-ms", type=float, default=0.0)
    a = ap.parse_args()
    cmd_gguf(a) if a.cmd == "gguf" else cmd_profile(a)


if __name__ == "__main__":
    main()
