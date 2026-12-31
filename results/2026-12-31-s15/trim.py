#!/usr/bin/env python3
"""Drop the N least used experts of an explicit placement.  trim.py PLACE COUNTS N > OUT     (Inkling: visits 6-41 are three passes through layers 6-17)"""
import sys
place = {int(l.split()[1]): [int(x) for x in l.split()[2:]] for l in open(sys.argv[1]) if l.startswith('place')}; share = {}
for l in open(sys.argv[2]):
    v, *c = map(int, l.split()); il = v if v < 6 else 6 + (v - 6) % 12 if v < 42 else v - 24
    for e, x in enumerate(c): share[il, e] = share.get((il, e), 0) + x/max(1, sum(c))
drop = set(sorted(((il, e) for il in place for e in place[il]), key=lambda k: share.get(k, 0))[:int(sys.argv[3])])
for il in place: print('place', il, *[e for e in place[il] if (il, e) not in drop])
