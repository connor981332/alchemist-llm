"""Overlap from LLAMA_LANES_TRACE records: ubatch split host start allowed compute end (us). One block per decode."""
import sys
def union(v):
    t, last = 0, -1
    for a, b in sorted(v):
        a = max(a, last)
        if b > a: t += b-a; last = b
    return t
def both(x, y):
    return union(x)+union(y)-union(x+y)
block = []
for l in open(sys.argv[1]):
    if not l.startswith('end'):
        block.append(list(map(int, l.split()))); continue
    n = int(l.split()[1])
    if n < 4096: block = []; continue
    t0 = min(r[3] for r in block); t1 = max(r[6] for r in block)
    host = [(r[5], r[6]) for r in block if r[2]]; dev = [(r[5], r[6]) for r in block if not r[2]]
    # time from the start of a split's inputs to its compute: copies, plus waiting for the other lane's host split
    prep_h = sum(r[5]-r[4] for r in block if r[2]); prep_d = sum(r[5]-r[4] for r in block if not r[2])
    wait = sum(r[4]-r[3] for r in block)
    H, D, B = union(host), union(dev), both(host, dev)
    nd = {}
    for r in block:
        if not r[2]: nd.setdefault(r[1], []).append(r[6]-r[5])
    U = max(r[0] for r in block)+1
    print(f'n {n} ubatches {U} splits {max(r[1] for r in block)+1} wall {(t1-t0)/1e3:.0f} ms | host busy {H/1e3:.0f} device busy {D/1e3:.0f} both {B/1e3:.0f} '
          f'neither {(t1-t0-H-D+B)/1e3:.0f} | sum host {sum(b-a for a,b in host)/1e3:.0f} sum device {sum(b-a for a,b in dev)/1e3:.0f} '
          f'| copies to host {prep_h/1e3:.0f} to device {prep_d/1e3:.0f} lane wait {wait/1e3:.0f} | first split per ubatch {sum(nd[min(nd)])/U/1e3:.0f}')
    block = []
