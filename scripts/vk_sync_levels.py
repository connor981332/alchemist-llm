#!/usr/bin/env python3
"""Barrier levels of one Vulkan graph versus its true dependency depth.

Capture (fork build with the debug source print in the sync logger; one decode token is the last graph):
  GGML_VK_SYNC_LOGGER=1 GGML_VK_SYNC_LOGGER_SRCS=1 llama-bench -m MODEL ... -p 0 -n 2 -r 1 > sync.txt 2>&1
Then:
  scripts/vk_sync_levels.py sync.txt [--graph -1] [--show A:B]

The backend inserts a barrier ("sync") before a node that reads what an unsynced node wrote, or writes memory an
unsynced node uses (also when ggml-alloc reused a buffer). This prints the number of barrier groups in the graph and
the length of the longest chain of true dependencies (node -> source, views resolved to their base tensor; nodes
printed together without a sync between them count as one level when one feeds the other). The difference is what
reordering could save; the rest needs fusion. --show prints the groups with their ASAP level.
"""
import argparse, re

NODE = re.compile(r"^(\d+) (\S+) (.*?) @(0x[0-9a-f]+) \[([-\d,]+)\](.*) base=(0x[0-9a-f]+)$")
SRC = re.compile(r" s(\d+)=(0x[0-9a-f]+):(\S*)")


def graphs(lines):
    """Split the log into graphs: node indices restart at a lower value."""
    cur, last = [], -1
    for ln in lines:
        ln = ln.rstrip("\n")
        if ln == "sync":
            if cur:
                cur.append(None)
            continue
        m = NODE.match(ln)
        if not m:
            continue
        idx = int(m.group(1))
        if idx < last and cur:
            yield cur
            cur = []
        last = idx
        srcs = [s[1] for s in SRC.findall(m.group(6))]
        cur.append(dict(idx=idx, op=m.group(2), name=m.group(3), addr=m.group(4), base=m.group(7), srcs=srcs))
    if cur:
        yield cur


def analyse(g):
    groups, grp = [], []
    for n in g:
        if n is None:
            if grp:
                groups.append(grp)
            grp = []
        else:
            grp.append(n)
    if grp:
        groups.append(grp)
    writer = {}   # base address -> (asap level, group)
    asap_max = 0
    for gi, grp in enumerate(groups):
        for n in grp:
            lvl = 0
            for s in n["srcs"]:
                if s in writer:
                    wl, wg = writer[s]
                    lvl = max(lvl, wl if wg == gi else wl + 1)
            n["asap"], n["group"] = lvl, gi
            writer[n["base"]] = (lvl, gi)
            writer[n["addr"]] = (lvl, gi)
            asap_max = max(asap_max, lvl)
    return groups, asap_max + 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--graph", type=int, default=-1, help="which graph (default: the last)")
    ap.add_argument("--show", help="print groups A:B (group indices)")
    a = ap.parse_args()
    gs = list(graphs(open(a.file, errors="ignore")))
    if not gs:
        raise SystemExit("no nodes with sources found: set GGML_VK_SYNC_LOGGER=1 GGML_VK_SYNC_LOGGER_SRCS=1")
    groups, depth = analyse(gs[a.graph])
    n = sum(len(x) for x in groups)
    print(f"graphs: {len(gs)}; this one: {n} nodes, {len(groups)} barrier groups, true dependency depth {depth}")
    if a.show:
        lo, hi = (int(x) if x else None for x in a.show.split(":"))
        for gi, grp in enumerate(groups[lo:hi], lo or 0):
            print(f"--- group {gi}")
            for nd in grp:
                print(f"  {nd['idx']:6d} asap {nd['asap']:4d} {nd['op']:14s} {nd['name'][:60]}")


if __name__ == "__main__":
    main()
